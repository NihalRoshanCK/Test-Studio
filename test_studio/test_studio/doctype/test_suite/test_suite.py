# Copyright (c) 2026, Quark Cyber and contributors
# For license information, please see license.txt

from urllib.parse import urlparse

import frappe
from frappe import _
from frappe.model.document import Document

from test_studio.install import is_manager, own_site


class TestSuite(Document):
	def validate(self):
		if self.base_url and urlparse(self.base_url).scheme not in ("http", "https"):
			frappe.throw(_("The site URL must start with http:// or https://"))
		if is_manager():
			return
		# a suite's site gets its runs' sessions and secrets: only a System Manager may send them somewhere else
		old = self.get_doc_before_save() or self.flags.copied_from
		if self.base_url and self.base_url != (old.base_url if old else None) and not own_site(self.base_url):
			frappe.throw(_("Only a System Manager can point a suite at another site ({0}).").format(self.base_url),
				frappe.PermissionError)
		if old:
			loosened = (old.read_only and not self.read_only) or (old.read_only_allow or "") != (self.read_only_allow or "")
		else:
			loosened = bool(self.read_only_allow)
		if loosened:
			frappe.throw(_("Only a System Manager can turn off read-only or change what it allows."), frappe.PermissionError)
