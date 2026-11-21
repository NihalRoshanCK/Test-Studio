"""Who may do what, on a real test site; everything is rolled back. From the bench's sites folder:

	TEST_SITE=<test site> ../env/bin/python -m unittest test_studio.tests.test_permissions
"""

import os
import unittest

import frappe

SITE = os.environ.get("TEST_SITE")


@unittest.skipUnless(SITE, "set TEST_SITE to a test site to run these")
class TestPermissions(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		frappe.init(site=SITE, sites_path=".")
		frappe.connect()
		frappe.set_user("Administrator")
		cls.user = "ts-permission-test@example.com"
		frappe.get_doc({"doctype": "User", "email": cls.user, "first_name": "Permission test", "send_welcome_email": 0,
			"roles": [{"role": "Test Studio User"}]}).insert(ignore_permissions=True)
		cls.suite = frappe.get_doc({"doctype": "Test Suite", "title": "ts permission test",
			"base_url": frappe.utils.get_url()}).insert()
		cls.case = frappe.get_doc({"doctype": "Test Case", "title": "ts permission test", "suite": cls.suite.name,
			"steps": [{"action": "goto", "selector": "/"}]}).insert()

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.destroy()

	def tearDown(self):
		frappe.set_user("Administrator")

	def as_user(self):
		frappe.set_user(self.user)

	# C2 / C4: signing in as someone else is a System Manager's to set up
	def test_only_a_manager_sets_run_as(self):
		self.as_user()
		case = frappe.get_doc("Test Case", self.case.name)
		case.run_as = "Administrator"
		with self.assertRaises(frappe.PermissionError):
			case.save()

	def test_a_run_as_test_is_a_managers_to_change(self):
		frappe.db.set_value("Test Case", self.case.name, "run_as", "Administrator")
		self.as_user()
		case = frappe.get_doc("Test Case", self.case.name)
		case.append("steps", {"action": "goto", "selector": "/app/user"})
		with self.assertRaises(frappe.PermissionError):
			case.save()
		frappe.set_user("Administrator")
		frappe.db.set_value("Test Case", self.case.name, "run_as", None)

	def test_create_run_refuses_others(self):
		from test_studio.runner import create_run

		self.as_user()
		with self.assertRaises(frappe.PermissionError):
			create_run(self.case.name, run_as="Administrator")

	# C3: a queued run's user cannot be swapped
	def test_run_user_cannot_change(self):
		from test_studio.runner import create_run

		self.as_user()
		run = create_run(self.case.name)
		run.run_as = "Administrator"
		with self.assertRaises(frappe.PermissionError):
			run.save()

	# the run-time guard, whatever path the run came by
	def test_refusal_when_an_editor_is_not_a_manager(self):
		from test_studio.runner import _run_as_refusal

		run = frappe._dict(run_as="Guest", owner="Administrator")
		self.assertIsNone(_run_as_refusal(run, self.case, self.suite))
		frappe.db.set_value("Test Case", self.case.name, "modified_by", self.user, update_modified=False)
		self.assertIn("last changed by", _run_as_refusal(run, self.case, self.suite))
		frappe.db.set_value("Test Case", self.case.name, "modified_by", "Administrator", update_modified=False)
		self.assertIn("only a System Manager", _run_as_refusal(frappe._dict(run_as="Guest", owner=self.user),
			self.case, self.suite))

	# C1 / C4: a suite's site
	def test_suite_site_rules(self):
		suite = frappe.get_doc("Test Suite", self.suite.name)
		suite.base_url = "file:///etc"
		with self.assertRaises(frappe.ValidationError):
			suite.save()
		self.as_user()
		suite = frappe.get_doc("Test Suite", self.suite.name)
		suite.base_url = "https://elsewhere.example.com"
		with self.assertRaises(frappe.PermissionError):
			suite.save()

	def test_read_only_cannot_be_loosened(self):
		frappe.db.set_value("Test Suite", self.suite.name, "read_only", 1)
		self.as_user()
		suite = frappe.get_doc("Test Suite", self.suite.name)
		suite.read_only = 0
		with self.assertRaises(frappe.PermissionError):
			suite.save()

	# H2: traces are for System Managers
	def test_trace_files_for_managers_only(self):
		from test_studio.install import file_permission

		trace = frappe._dict(attached_to_doctype="Test Run", file_name="RUN-1-trace.zip")
		self.assertFalse(file_permission(trace, "read", self.user))
		self.assertTrue(file_permission(trace, "read", "Administrator"))
		self.assertTrue(file_permission(frappe._dict(attached_to_doctype="Test Run", file_name="RUN-1.mp4"), "read", self.user))

	def test_settings_need_the_role(self):
		from test_studio.studio import get_settings

		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			get_settings()

	# M3: mail made while blocking never goes out
	def test_held_email(self):
		from test_studio.blocker import hold_email

		was = frappe.local.conf.get("test_studio_block_outgoing")
		frappe.local.conf["test_studio_block_outgoing"] = 1
		try:
			doc = frappe._dict(status="Not Sent")
			hold_email(doc)
			self.assertEqual(doc.status, "Error")
		finally:
			frappe.local.conf["test_studio_block_outgoing"] = was


if __name__ == "__main__":
	unittest.main()
