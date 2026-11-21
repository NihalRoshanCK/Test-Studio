"""Install and migrate hooks."""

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
