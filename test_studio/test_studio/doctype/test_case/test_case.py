# Copyright (c) 2026, Quark Cyber and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from test_studio.install import is_manager


class TestCase(Document):
	def validate(self):
		if is_manager():
			return
		# a test that signs in as someone else (no password needed) is a System Manager's to set up and to change
		old = self.get_doc_before_save()
		others = _people(self.run_as) | _people(old.run_as if old else "")
		others.discard(frappe.session.user)
		if others:
			frappe.throw(_("This test signs in as {0}. Only a System Manager can set that up or change the test.").format(
				", ".join(sorted(others))), frappe.PermissionError)


def _people(text):
	return {u.strip() for u in (text or "").splitlines() if u.strip()}
