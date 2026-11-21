# Copyright (c) 2026, Quark Cyber and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from test_studio.install import is_manager


class TestRun(Document):
	def validate(self):
		if is_manager():
			return
		old = self.get_doc_before_save()
		if old and (old.run_as != self.run_as or old.test_case != self.test_case):
			frappe.throw(_("A run's test and user cannot be changed."), frappe.PermissionError)
		if not old and self.run_as and self.run_as != frappe.session.user:
			frappe.throw(_("Only a System Manager can run a test as another user."), frappe.PermissionError)
