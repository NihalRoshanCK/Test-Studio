"""Install and migrate hooks."""

import os
import subprocess
import sys
from urllib.parse import urlparse

import frappe

ROLE = "Test Studio User"


def ensure_role():
	"""before_migrate / after_install: the role that writes and runs tests without being a System Manager.
	It must exist before the doctypes that grant it permissions are synced."""
	if not frappe.db.exists("Role", ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(ignore_permissions=True)


def has_app_permission():
	"""Desk apps screen: show Test Studio to the people who can open it."""
	return bool(frappe.has_permission("Test Case", "read"))


def is_manager(user=None):
	user = user or frappe.session.user
	return user == "Administrator" or "System Manager" in frappe.get_roles(user)


def own_site(url):
	"""Whether url is this site (as configured, or as the browser reached it)."""
	def origin(u):
		p = urlparse(u or "")
		return p.scheme, p.netloc
	mine = {origin(frappe.utils.get_url())}
	if getattr(frappe.local, "request", None):
		mine.add(origin(frappe.request.host_url))
	return origin(url) in mine


def file_permission(doc, ptype=None, user=None, debug=False):
	"""has_permission hook for File: a run's trace holds every request its browser made (values typed from secrets,
	every page's data), so only System Managers may open it. Every other file: no change (a hook can only deny)."""
	if doc.attached_to_doctype == "Test Run" and (doc.file_name or "").endswith("-trace.zip"):
		return is_manager(user)
	return True


BROWSERS = ("chromium", "firefox", "webkit")


def wanted_browsers():
	"""Chromium, plus any other browser a suite on this site uses."""
	try:
		used = set(frappe.get_all("Test Suite", pluck="browser"))
	except Exception:  # before the doctype exists (first install)
		used = set()
	return sorted({"chromium"} | (used & set(BROWSERS)))


STATUS_KEY = "test_studio:browser_status"
INSTALL_KEY = "test_studio:browser_install"


def browser_status(fresh=False):
	"""{browser: downloaded?} by each executable on disk, or None if Playwright cannot say. Starting Playwright's
	driver takes a moment, so the answer is cached for an hour (and dropped after an install)."""
	if not fresh and (hit := frappe.cache.get_value(STATUS_KEY)) is not None:
		return hit
	try:
		from playwright.sync_api import sync_playwright

		with sync_playwright() as pw:
			status = {b: os.path.exists(getattr(pw, b).executable_path) for b in BROWSERS}
	except Exception:
		return None
	frappe.cache.set_value(STATUS_KEY, status, expires_in_sec=3600)
	return status


def install_browsers(browsers=None, timeout=1800):
	"""Download Playwright's browsers into the bench user's cache (no sudo). The outcome is kept for Settings."""
	browsers = [b for b in (browsers or wanted_browsers()) if b in BROWSERS]
	try:
		r = subprocess.run([sys.executable, "-m", "playwright", "install", *browsers], capture_output=True, text=True, timeout=timeout)
		out = (r.stdout + r.stderr).strip()
		if r.returncode:
			raise RuntimeError(out[-1500:] or f"playwright install exited with {r.returncode}")
	except Exception as e:
		frappe.cache.set_value(INSTALL_KEY, {"ok": 0, "at": str(frappe.utils.now_datetime()), "error": str(e)[-500:]})
		raise
	finally:
		frappe.cache.delete_value(STATUS_KEY)
	frappe.cache.set_value(INSTALL_KEY, {"ok": 1, "at": str(frappe.utils.now_datetime())})
	return out


def ensure_browsers():
	"""after_install / after_migrate: fetch missing browsers, but never fail an install or a migrate over it.
	site_config test_studio_skip_browser_install: 1 turns this off (an offline server, or browsers managed by hand)."""
	if frappe.conf.get("test_studio_skip_browser_install"):
		return
	want = wanted_browsers()
	have = browser_status(fresh=True) or {}
	if all(have.get(b) for b in want):  # nothing to fetch: no network call on every migrate
		return
	try:
		install_browsers(want, timeout=600)  # a hook must not hold a migrate for long on an offline server
	except Exception as e:
		print(f"Test Studio could not download its browsers ({str(e).splitlines()[-1] if str(e) else type(e).__name__}).\n"
			"Install them from Test Studio Settings, or run: env/bin/python -m playwright install chromium")
