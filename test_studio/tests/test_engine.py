"""Engine tests; no site needed: env/bin/python -m pytest apps/test_studio/test_studio/tests"""

import pathlib
import tempfile
import unittest

from test_studio import engine

PAGE = """<html><head><title>Demo Shop</title></head><body>
<input id="user"><input id="pw" type="password">
<button onclick="document.getElementById('msg').textContent='Welcome '+document.getElementById('user').value">Login</button>
<p id="msg"></p><ul><li>a</li><li>b</li></ul></body></html>"""


class TestPure(unittest.TestCase):
	def test_if_expands_both_branches(self):
		snips = {"A": [{"action": "click", "selector": "#a"}, {"action": "click", "selector": "#b"}],
			"B": [{"action": "if", "check": "assert_visible", "selector": "#x", "snippet": "A"}]}
		flat = engine.expand_steps([{"action": "goto", "selector": "/"},
			{"action": "if", "check": "assert_visible", "selector": "#ok", "snippet": "A", "else_snippet": "B"}], snips.get)
		self.assertEqual([n for n, _ in flat], ["1", "2", "2.1", "2.2", "2.3", "2.3.1", "2.3.2"])
		branches = {n: st.get("_branches") for n, st in flat}
		self.assertEqual(branches["2.1"], [("2", "then")])
		self.assertEqual(branches["2.3"], [("2", "else")])
		self.assertEqual(branches["2.3.1"], [("2", "else"), ("2.3", "then")])

	def test_pages_only_on_the_suite_site(self):
		base = "https://erp.example.com"
		self.assertTrue(engine.on_site(base, engine.resolve_url(base, "/desk/item")))
		for url in ("file:///etc/passwd", "http://erp.example.com/", "https://169.254.169.254/latest", "https://erp.example.com.evil.io/"):
			self.assertFalse(engine.on_site(base, url), url)
		self.assertFalse(engine.on_site(None, "file:///etc/passwd"))

	def test_uploads_only_from_the_folder(self):
		with tempfile.TemporaryDirectory() as d:
			self.assertTrue(engine.upload_path("invoice.pdf", d).endswith("/invoice.pdf"))
			for name in ("../../site_config.json", "/etc/passwd"):
				with self.assertRaises(engine.StepError):
					engine.upload_path(name, d)

	def test_record_query(self):
		self.assertEqual(engine.record_query("Bin.item_code[warehouse=Stores - DEMO, actual_qty>0, item_code like ITEM-0%]"),
			("Bin", "item_code", [["warehouse", "=", "Stores - DEMO"], ["actual_qty", ">", "0"], ["item_code", "like", "ITEM-0%"]]))
		self.assertEqual(engine.record_query("Sales Order.name[status in Draft|To Deliver]"),
			("Sales Order", "name", [["status", "in", ["Draft", "To Deliver"]]]))
		self.assertEqual(engine.record_query("Item.name"), ("Item", "name", []))
		with self.assertRaises(engine.StepError):
			engine.record_query("no field here")

	def test_substitute(self):
		self.assertEqual(engine.substitute("hi {{ name }}!", {"name": "Bo"}), "hi Bo!")
		with self.assertRaises(engine.StepError):
			engine.substitute("{{typo}}", {})

	def test_expand_snippets_and_cycle(self):
		snippets = {"login": [{"action": "fill"}, {"action": "click"}], "loop": [{"action": "run_snippet", "snippet": "loop"}]}
		flat = engine.expand_steps([{"action": "goto"}, {"action": "run_snippet", "snippet": "login"}], snippets.get)
		self.assertEqual([n for n, _ in flat], ["1", "2.1", "2.2"])
		with self.assertRaises(engine.StepError):
			engine.expand_steps([{"action": "run_snippet", "snippet": "loop"}], snippets.get)

	def test_frappe_helpers(self):
		m = engine.ROW_FIELD_RE.match("items[2].discount_percentage")
		self.assertEqual(m.groups(), ("items", "2", "discount_percentage"))
		self.assertEqual(engine.ROW_FIELD_RE.match(" Items [1] . Qty ").groups(), ("Items", "1", "Qty"))
		self.assertIsNone(engine.ROW_FIELD_RE.match("Customer"))
		self.assertEqual(engine.slug("Sales Invoice"), "sales-invoice")
		flat = engine.expand_steps([{"action": "run_snippet", "snippet": "Login"}], {"Login": [{"action": "login"}]}.get)
		self.assertEqual(flat[0][1]["_group"], "Login")

	def test_keep_going_covers_snippet_steps(self):
		def load(name):
			return [{"action": "click", "selector": "#a"}, {"action": "click", "selector": "#b"}]

		steps = engine.expand_steps([{"action": "run_snippet", "snippet": "S", "continue_on_failure": 1},
			{"action": "run_snippet", "snippet": "S"}], load)
		self.assertEqual([bool(st.get("continue_on_failure")) for _n, st in steps], [True, True, False, False])

	def test_data_rows(self):
		rows = engine.parse_rows('vin,value\nA1,"21,450.75"\n\nB2,7\n')
		self.assertEqual(rows, [{"vin": "A1", "value": "21,450.75"}, {"vin": "B2", "value": "7"}])
		self.assertEqual(engine.parse_rows("  \n"), [])
		with self.assertRaises(engine.StepError):
			engine.parse_rows("vin value\nA1")  # header is not a variable name
		with self.assertRaises(engine.StepError):
			engine.parse_rows("a,b\n1")  # wrong number of values
		steps = engine.expand_rows([("1", {"action": "goto", "selector": "/x/{{vin}}"})], rows)
		self.assertEqual([n for n, _s in steps], ["1:1", "2:1"])
		self.assertEqual(engine.substitute(steps[1][1]["selector"], engine.step_scope(steps[1][1], {"vin": "suite"})), "/x/B2")
		self.assertTrue(steps[0][1]["_group"].startswith("Row 1 (vin=A1"))

	def test_snippet_inputs(self):
		snippets = {
			"Order": [{"action": "fill", "selector": "#d", "value": "{{discount}}"}, {"action": "run_snippet", "snippet": "Inner"}],
			"Inner": [{"action": "fill", "selector": "#c", "value": "{{customer}}"}],
		}
		flat = engine.expand_steps([{"action": "run_snippet", "snippet": "Order", "value": '{"discount": "8", "customer": "{{vip}}"}'}], snippets.get)
		g = {"discount": "5", "vip": "C-1", "customer": "C-0"}
		self.assertEqual(engine.substitute(flat[0][1]["value"], engine.step_scope(flat[0][1], g)), "8")
		self.assertEqual(engine.substitute(flat[1][1]["value"], engine.step_scope(flat[1][1], g)), "C-1")  # inherited by the nested snippet
		self.assertEqual(engine.step_scope({"action": "fill"}, g), g)  # no inputs: run variables
		with self.assertRaises(engine.StepError):
			engine.expand_steps([{"action": "run_snippet", "snippet": "Inner", "value": "discount=8"}], snippets.get)

	def test_snippet_defaults(self):
		step = {"action": "fill", "value": "{{d}}", "_defaults": {"d": "1", "only": "x"}}
		self.assertEqual(engine.step_scope(step, {})["d"], "1")                               # default
		self.assertEqual(engine.step_scope(step, {"d": "5"})["d"], "5")                       # test/suite wins
		self.assertEqual(engine.step_scope({**step, "_params": {"d": "8"}}, {"d": "5"})["d"], "8")  # given at use wins

	def test_resolve_url(self):
		self.assertEqual(engine.resolve_url("https://x.io/app", "/login"), "https://x.io/app/login")
		self.assertEqual(engine.resolve_url("https://x.io", "https://y.io/a"), "https://y.io/a")

	def test_export_hides_secrets(self):
		ts = engine.to_playwright_ts("t", [("1", {"action": "fill", "selector": "#pw", "value": "{{pw}}"})],
			{"pw": "hunter2", "u": "bo"}, {"pw"}, "https://x.io")
		self.assertNotIn("hunter2", ts)
		self.assertIn('process.env["pw"]', ts)
		self.assertIn('vars["pw"]', ts)


class TestBrowser(unittest.TestCase):
	def run_steps(self, steps, variables, settings=None):
		with tempfile.TemporaryDirectory() as d:
			page = pathlib.Path(d, "index.html")
			page.write_text(PAGE)
			results = []
			status, error, trace, video = engine.run_case(
				[(str(i), s) for i, s in enumerate(steps, 1)], variables, [variables.get("pw", "")],
				{"base_url": page.parent.as_uri(), "default_timeout_ms": 2000, "record_trace": 1, **(settings or {})},
				lambda r, shot: results.append(r),
			)
		self.video = video
		return status, error, trace, results

	def test_stored_secret_is_masked(self):
		status, _e, _t, results = self.run_steps([
			{"action": "goto", "selector": "index.html"},
			{"action": "fill", "selector": "#user", "value": "tok-12345"},
			{"action": "store_text", "selector": "#user", "value": "secret_key"},
			{"action": "fill", "selector": "#user", "value": "{{secret_key}}"}], {})
		self.assertEqual(status, "Passed")
		self.assertNotIn("tok-12345", results[-1]["value"])

	def test_goto_off_site_fails(self):
		status, error, _t, _r = self.run_steps([{"action": "goto", "selector": "file:///etc/passwd"}], {})
		self.assertEqual(status, "Failed")
		self.assertIn("Only pages on the suite's site", error)

	def test_if_runs_one_branch(self):
		snips = {"Log in": [{"action": "fill", "selector": "#user", "value": "bo"}, {"action": "click", "selector": "text=Login"}],
			"Never": [{"action": "assert_text", "selector": "#msg", "value": "never"}]}
		with tempfile.TemporaryDirectory() as d:
			pathlib.Path(d, "index.html").write_text(PAGE)
			results = []
			status, error, *_ = engine.run_case(engine.expand_steps([
				{"action": "goto", "selector": "index.html"},
				{"action": "if", "check": "assert_title", "value": "Demo", "snippet": "Log in", "else_snippet": "Never"},
				{"action": "if", "check": "assert_visible", "selector": "#missing", "snippet": "Never", "expect": "Yes"},
				{"action": "assert_text", "selector": "#msg", "value": "Welcome bo"},
			], snips.get), {}, [], {"base_url": pathlib.Path(d).as_uri() + "/", "default_timeout_ms": 2000}, lambda r, shot: results.append(r))
		by = {r["step_no"]: r for r in results}
		self.assertEqual(status, "Known Issue", error)  # step 3's usual answer did not come
		self.assertEqual(by["2"]["value"], "Yes: run Log in")
		self.assertEqual(by["3"]["target"], "Check #missing is on screen")  # the condition in words, for the report
		self.assertEqual([by[n]["status"] for n in ("2.1", "2.2", "2.3", "3", "3.1", "4")],
			["Passed", "Passed", "Skipped", "Known Issue", "Skipped", "Passed"])

	def test_pass(self):
		status, error, trace, results = self.run_steps([
			{"action": "goto", "selector": "index.html"},
			{"action": "assert_title", "value": "Demo"},
			{"action": "fill", "selector": "#user", "value": "{{user}}"},
			{"action": "fill", "selector": "#pw", "value": "{{pw}}"},
			{"action": "click", "selector": "text=Login"},
			{"action": "assert_text", "selector": "#msg", "value": "Welcome bo"},
			{"action": "assert_count", "selector": "li", "value": "2"},
		], {"user": "bo", "pw": "s3cret"})
		self.assertEqual(status, "Passed", error)
		self.assertTrue(trace and trace[:2] == b"PK")
		self.assertTrue(all(r["status"] == "Passed" for r in results))

	def test_viewport(self):
		status, error, _t, _r = self.run_steps([
			{"action": "goto", "selector": "index.html"},
			{"action": "viewport", "value": "390x844"},
			{"action": "assert_count", "selector": "li", "value": "2"},
		], {})
		self.assertEqual(status, "Passed", error)
		status, error, _t, _r = self.run_steps([{"action": "viewport", "value": "phone"}], {})
		self.assertEqual(status, "Failed")
		self.assertIn("WIDTHxHEIGHT", error)

	def test_presentation_mode_captions_each_step(self):
		seen = []

		def live(event, no, page):
			if event == "after":
				seen.append(page.locator("#ts-caption").evaluate("e => Object.values(e.dataset).join(' | ')"))

		with tempfile.TemporaryDirectory() as d:
			pathlib.Path(d, "index.html").write_text(PAGE)
			status, error, _t, _v = engine.run_case(
				[("1", {"action": "goto", "selector": "index.html"}), ("2", {"action": "fill", "selector": "#pw", "value": "{{pw}}"}),
					("3", {"action": "click", "selector": "text=Login", "note": "Signs in"})],
				{"pw": "s3cret"}, ["s3cret"],
				{"base_url": pathlib.Path(d).as_uri(), "default_timeout_ms": 2000, "presentation_mode": 1, "caption_title": "FR-99 Demo"},
				lambda r, shot: None, live)
		self.assertEqual(status, "Passed", error)
		self.assertEqual(len(seen), 3)
		self.assertIn("FR-99 Demo", seen[0])
		self.assertIn("Step 3 of 3", seen[2])
		self.assertIn("Signs in", seen[2])
		self.assertNotIn("s3cret", "".join(seen))  # secrets stay masked on screen, so never in a video

	def test_presentation_caption_names_an_if_condition_once(self):
		seen = []

		def live(event, no, page):
			if event == "after" and no == "2":
				seen.append(page.locator("#ts-caption").evaluate("e => Object.values(e.dataset).join(' | ')"))

		with tempfile.TemporaryDirectory() as d:
			pathlib.Path(d, "index.html").write_text(PAGE)
			engine.run_case(engine.expand_steps([{"action": "goto", "selector": "index.html"},
				{"action": "if", "check": "assert_visible", "selector": "#missing", "else_snippet": "Never"}],
				{"Never": [{"action": "assert_title", "value": "Demo"}]}.get), {}, [],
				{"base_url": pathlib.Path(d).as_uri() + "/", "default_timeout_ms": 2000, "presentation_mode": 1},
				lambda r, shot: None, live)
		self.assertEqual(len(seen), 1, seen)
		self.assertEqual(seen[0].count("is on screen"), 1, seen[0])  # not "If Check #missing is on screen is on screen"

	def test_store_and_reuse(self):
		variables = {"user": "bo"}
		status, error, _t, _r = self.run_steps([
			{"action": "goto", "selector": "index.html"},
			{"action": "store_url", "value": "page_url"},
			{"action": "fill", "selector": "#user", "value": "{{user}}"},
			{"action": "click", "selector": "text=Login"},
			{"action": "store_text", "selector": "#msg", "value": "greeting"},
			{"action": "store_text", "selector": "#user", "value": "{{typed}}"},
			{"action": "goto", "selector": "{{page_url}}"},
			{"action": "assert_title", "value": "Demo"},
		], variables)
		self.assertEqual(status, "Passed", error)
		self.assertEqual(variables["greeting"], "Welcome bo")
		self.assertEqual(variables["typed"], "bo")
		self.assertTrue(variables["page_url"].endswith("index.html"))

	def test_fail_stops_and_masks(self):
		status, error, _t, results = self.run_steps([
			{"action": "goto", "selector": "index.html"},
			{"action": "assert_text", "selector": "#msg", "value": "{{pw}}"},
			{"action": "click", "selector": "text=Login"},
		], {"pw": "s3cret"})
		self.assertEqual(status, "Failed")
		self.assertEqual([r["status"] for r in results], ["Passed", "Failed", "Skipped"])
		self.assertNotIn("s3cret", error + results[1]["error"])

	def test_video(self):
		self.run_steps([{"action": "goto", "selector": "index.html"}, {"action": "click", "selector": "text=Login"}], {},
			{"record_video": 1})
		self.assertTrue(self.video and self.video[:4] == b"\x1aE\xdf\xa3", "a WebM file")  # EBML header
		self.run_steps([{"action": "goto", "selector": "index.html"}], {})
		self.assertIsNone(self.video)

	def test_heal_click(self):
		# a passing run remembers what the button looked like...
		_s, _e, _t, results = self.run_steps([
			{"action": "goto", "selector": "index.html"}, {"action": "click", "selector": "text=Login"},
		], {})
		fp = results[1]["fingerprint"]
		self.assertEqual((fp["tag"], fp["text"]), ("button", "Login"))
		# ...so when its selector breaks, the step still clicks it and suggests the fix
		status, error, _t, results = self.run_steps([
			{"action": "goto", "selector": "index.html"},
			{"action": "fill", "selector": "#user", "value": "bo"},
			{"action": "click", "selector": "#login-btn", "fingerprint": fp, "timeout_ms": 500},
			{"action": "assert_text", "selector": "#msg", "value": "Welcome bo"},
		], {})
		self.assertEqual(status, "Passed", error)
		self.assertEqual(results[2]["healed"], 'button:visible:has-text("Login")')
		# assertions are never healed
		status, _e, _t, results = self.run_steps([
			{"action": "goto", "selector": "index.html"},
			{"action": "assert_visible", "selector": "#login-btn", "fingerprint": fp, "timeout_ms": 500},
		], {})
		self.assertEqual(status, "Failed")

	def test_blocked_call(self):
		b = engine.blocked_call
		self.assertIsNone(b("POST", "http://x/api/method/frappe.desk.form.load.getdoc"))
		self.assertIsNone(b("POST", "http://x/api/method/frappe.desk.query_report.run"))
		self.assertIsNone(b("POST", "http://x/api/method/login"))
		self.assertIsNone(b("GET", "http://x/api/resource/Item/A"))
		self.assertIsNone(b("POST", "http://x/assets/frappe/x.js"))
		self.assertEqual(b("POST", "http://x/api/method/frappe.desk.form.save.savedocs"), "frappe.desk.form.save.savedocs")
		self.assertEqual(b("POST", "http://x/api/method/frappe.client.set_value"), "frappe.client.set_value")
		self.assertEqual(b("POST", "http://x/api/v2/method/run_doc_method"), "run_doc_method")
		self.assertEqual(b("DELETE", "http://x/api/resource/Item/A"), "DELETE /api/resource/Item/A")
		self.assertIsNone(b("POST", "http://x/api/method/frappe.client.validate_link_and_fetch"))
		self.assertIsNone(b("GET", "http://x/api/method/helpdesk.api.doc.sort_options"))
		self.assertEqual(b("POST", "http://x/api/method/my_app.api.lookup"), "my_app.api.lookup")
		self.assertIsNone(b("POST", "http://x/api/method/my_app.api.lookup", {"my_app.api.lookup"}))

	def test_failed_row_skips_only_that_row(self):
		rows = engine.parse_rows("name\nnobody\nbo")
		base = [("1", {"action": "goto", "selector": "index.html"}), ("2", {"action": "fill", "selector": "#user", "value": "{{name}}"}),
			("3", {"action": "click", "selector": "text=Login"}),
			("4", {"action": "assert_text", "selector": "#msg", "value": "Welcome bo", "timeout_ms": 500}),
			("5", {"action": "assert_title", "value": "Demo"})]
		with tempfile.TemporaryDirectory() as d:
			pathlib.Path(d, "index.html").write_text(PAGE)
			results = []
			status, _e, _t, _v = engine.run_case(engine.expand_rows(base, rows), {}, [], {"base_url": pathlib.Path(d).as_uri(),
				"default_timeout_ms": 2000}, lambda r, shot: results.append(r))
		self.assertEqual(status, "Failed")
		self.assertEqual([(r["step_no"], r["status"]) for r in results if r["step_no"].endswith((":4", ":5"))],
			[("1:4", "Failed"), ("1:5", "Skipped"), ("2:4", "Passed"), ("2:5", "Passed")])

	def test_keep_going(self):
		steps = [{"action": "goto", "selector": "index.html"}, {"action": "assert_title", "value": "Nope", "timeout_ms": 300},
			{"action": "assert_title", "value": "Demo"}]
		status, _e, _t, results = self.run_steps(steps, {}, {"keep_going": 1})
		self.assertEqual((status, [r["status"] for r in results]), ("Failed", ["Passed", "Failed", "Passed"]))

	def test_login_checks_password_on_the_server(self):
		seen = []

		def login(user, password):
			seen.append((user, password))
			raise ValueError("Incorrect password")

		status, _e, _t, results = self.run_steps([{"action": "login", "selector": "bo", "value": "{{pw}}"}], {"pw": "s3cret"},
			{"login_session": login})
		self.assertEqual(seen, [("bo", "s3cret")])  # the password went to the server check, never into the page
		self.assertEqual(status, "Failed")
		self.assertIn("Login failed for bo: Incorrect password", results[0]["error"])

	def test_known_issue(self):
		known = {"action": "assert_count", "selector": "li", "value": "0", "known_issue": "Actual value: 2"}
		# the expected failure is recorded and the run carries on
		status, error, _t, results = self.run_steps([
			{"action": "goto", "selector": "index.html"}, known, {"action": "assert_title", "value": "Demo"},
		], {})
		self.assertEqual((status, error), ("Known Issue", ""))
		self.assertEqual([r["status"] for r in results], ["Passed", "Known Issue", "Passed"])
		# a different failure is a real failure
		status, _e, _t, results = self.run_steps([
			{"action": "goto", "selector": "index.html"}, {**known, "known_issue": "Actual value: 9"},
		], {})
		self.assertEqual((status, results[1]["status"]), ("Failed", "Failed"))
		# once fixed the step passes and says so
		status, _e, _t, results = self.run_steps([
			{"action": "goto", "selector": "index.html"}, {**known, "value": "2"},
		], {})
		self.assertEqual((status, results[1]["status"]), ("Passed", "Passed"))
		self.assertIn("no longer happens", results[1]["error"])


# A stand-in for Frappe's desk: a query report (DataTable) and a form with an items table, enough for value steps.
FRAPPE_STUB = """<html><body><div class="page-container"><div id="out"></div></div><script>
const page = () => location.hash.slice(1);  // a hash change keeps the document, as a desk route change does
const cols = [{colIndex: 0, id: '_rowIndex', content: ''}, {colIndex: 1, id: 'serial_no', content: 'Serial No'},
	{colIndex: 2, id: 'valuation_rate', content: 'Valuation Rate'}];
const data = [['S1', 18748.41], ['S2', 12345.6712]];
const rows = data.map((r, i) => [{rowIndex: i, content: i + 1}, {rowIndex: i, content: r[0]}, {rowIndex: i, content: r[1]}]);
window.frappe = {boot: {sysdefaults: {number_format: '#,###.##'}},
	get_route: () => page() === 'report' ? ['query-report', 'Ledger'] : ['Form', 'Purchase Receipt', 'GRN-1'],
	query_report: {datatable: {datamanager: {getColumns: () => cols, getRows: () => rows}, rowmanager: {scrollToRow() {}}}},
	get_meta: (dt) => ({fields: dt === 'Purchase Receipt'
		? [{fieldname: 'items_section', label: 'Items', fieldtype: 'Section Break'}, {fieldname: 'items', label: 'Items', fieldtype: 'Table', options: 'Purchase Receipt Item'}, {fieldname: 'grand_total', label: 'Grand Total'}]
		: [{fieldname: 'item_code', label: 'Item Code'}, {fieldname: 'rate', label: 'Rate'}, {fieldname: 'valuation_rate', label: 'Valuation Rate', permlevel: 1}]}),
	session: {user: 'tester@example.com'}};
window.cur_frm = {doctype: 'Purchase Receipt', perm: [{read: 1}], doc: {grand_total: 37272.76, items: [{item_code: 'A', rate: 18748.41}, {item_code: 'B', rate: 12345.67}]}};
document.getElementById('out').innerHTML = rows.map((r) => `<div class="dt-cell dt-cell--2-${r[0].rowIndex}">${r[2].content}</div>`).join('');
</script></body></html>"""


class TestValues(unittest.TestCase):
	def test_value_matches(self):
		m = lambda num, exp_num, dec, op, exp, tol=None, value=None: engine.value_matches(
			{"num": num, "expected_num": exp_num, "expected_decimals": dec, "value": value}, op, exp, tol)
		self.assertTrue(m(12345.6712, 12345.67, 2, None, "12,345.67"))  # compared at the expected decimals
		self.assertFalse(m(12345.6712, 12345.6713, 4, None, "12345.6713"))
		self.assertTrue(m(12345.68, 12345.67, 2, None, "12345.67", "0.01"))
		self.assertTrue(m(5, 0, 0, ">", "0"))
		self.assertFalse(m(0, 0, 0, ">", "0"))
		self.assertTrue(m(0, 0, 0, ">=", "0"))
		self.assertTrue(m(None, None, 0, None, "active", value="Active"))
		self.assertTrue(m(None, None, 0, "!=", "Closed", value="Active"))
		self.assertFalse(m(None, None, 0, ">", "x", value="y"))  # text has no order
		date = lambda exp: engine.value_matches({"num": None, "expected_num": None, "value": "09-12-2026", "raw": "2026-12-09"}, None, exp, None)
		self.assertTrue(date("09-12-2026"))  # as the form shows it, and as {{today}} gives it
		self.assertTrue(date("2026-12-09"))  # as Frappe stores it
		self.assertFalse(date("10-12-2026"))

	def run_pages(self, steps):
		with tempfile.TemporaryDirectory() as d:
			pathlib.Path(d, "index.html").write_text(FRAPPE_STUB)
			results = []
			status, error, _t, _v = engine.run_case(
				[(str(i), s) for i, s in enumerate(steps, 1)], {}, [],
				{"base_url": pathlib.Path(d).as_uri(), "default_timeout_ms": 1500}, lambda r, shot: results.append(r))
		return status, error, results

	def test_compare_a_form_value_with_a_report(self):
		status, error, _r = self.run_pages([
			{"action": "goto", "selector": "index.html#form"},
			{"action": "store_value", "selector": "Items[Item Code=B].rate", "value": "grn_rate"},  # the table, not its section
			{"action": "expect_value", "selector": "Grand Total", "value": "37,272.76"},
			{"action": "goto", "selector": "index.html#report"},
			{"action": "expect_value", "selector": "Valuation Rate[Serial No=S2]", "value": "{{grn_rate}}"},
			{"action": "expect_value", "selector": "Valuation Rate[1]", "value": "> {{grn_rate}}"},
			{"action": "expect_value", "selector": "valuation_rate", "value": "$ 18,748.41"},
		])
		self.assertEqual((status, error), ("Passed", ""))

	def test_value_failures_say_what_and_where(self):
		_s, _e, results = self.run_pages([
			{"action": "goto", "selector": "index.html#report"},
			{"action": "expect_value", "selector": "Valuation Rate[Serial No=S1]", "value": "12,345.67", "continue_on_failure": 1},
			{"action": "expect_value", "selector": "Rate[1]", "value": "1", "continue_on_failure": 1},
			{"action": "expect_value", "selector": "Valuation Rate[Serial No=S9]", "value": "1", "continue_on_failure": 1},
		])
		errors = [r.get("error", "") for r in results[1:]]
		self.assertIn("Valuation Rate [Serial No=S1]: expected 12,345.67, found 18748.41", errors[0])
		self.assertIn('No column "Rate". Columns: Serial No, Valuation Rate', errors[1])
		self.assertIn("No row where Serial No is S9 (2 rows)", errors[2])

	def test_a_field_the_user_cannot_see_is_an_error_not_zero(self):
		_s, error, _r = self.run_pages([
			{"action": "goto", "selector": "index.html#form"},
			{"action": "store_value", "selector": "items[1].valuation_rate", "value": "v"},
		])
		self.assertIn("tester@example.com cannot see Valuation Rate (permission level 1)", error)


class TestVideoTools(unittest.TestCase):
	def test_ffmpeg_falls_back_to_the_bundled_one(self):
		from unittest import mock

		from test_studio import runner

		if not runner._bundled_ffmpeg():
			self.skipTest("this imageio-ffmpeg has no binary for the platform")
		with mock.patch("shutil.which", return_value=None):
			exe, source = runner.ffmpeg()
		self.assertEqual(source, "bundled")
		self.assertTrue(pathlib.Path(exe).exists())
		with mock.patch("shutil.which", return_value="/usr/bin/ffmpeg"):
			self.assertEqual(runner.ffmpeg(), ("/usr/bin/ffmpeg", "system"))


	def test_mp4_falls_back_when_the_system_ffmpeg_fails(self):
		from unittest import mock

		from test_studio import runner

		calls = []

		def encode(exe, src, out):
			calls.append(exe)
			if exe == "/usr/bin/ffmpeg":
				raise RuntimeError("Unknown encoder 'libx264'")
			pathlib.Path(out).write_bytes(b"mp4")

		with mock.patch.object(runner, "ffmpeg", return_value=("/usr/bin/ffmpeg", "system")), \
			mock.patch.object(runner, "_bundled_ffmpeg", return_value="/b/ffmpeg"), mock.patch.object(runner, "_encode", encode):
			self.assertEqual(runner._as_mp4(b"webm"), (b"mp4", "mp4"))
		self.assertEqual(calls, ["/usr/bin/ffmpeg", "/b/ffmpeg"])

	def test_migrate_skips_the_download_when_browsers_are_there(self):
		from unittest import mock

		from test_studio import install

		with mock.patch.object(install, "wanted_browsers", return_value=["chromium"]), \
			mock.patch.object(install, "browser_status", return_value={"chromium": True, "firefox": False}), \
			mock.patch.object(install, "install_browsers") as fetch, mock.patch.object(install.frappe, "conf", {}):
			install.ensure_browsers()
		fetch.assert_not_called()
		with mock.patch.object(install, "wanted_browsers", return_value=["chromium", "firefox"]), \
			mock.patch.object(install, "browser_status", return_value={"chromium": True, "firefox": False}), \
			mock.patch.object(install, "install_browsers") as fetch, mock.patch.object(install.frappe, "conf", {}):
			install.ensure_browsers()
		fetch.assert_called_once_with(["chromium", "firefox"], timeout=600)


if __name__ == "__main__":
	unittest.main()
