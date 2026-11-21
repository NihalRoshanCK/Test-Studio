"""Framework-free test engine: variable substitution, snippet expansion, step execution, codegen.

Kept free of frappe imports so it can be unit-tested and reused outside the desk.
"""

import json
import os
import re
import shutil
import tempfile
import time
from urllib.parse import parse_qs, urljoin, urlparse

from test_studio import vocab

VAR_RE = re.compile(r"\{\{\s*([\w.-]+)\s*\}\}")
MAX_SNIPPET_DEPTH = 5
# Opening a page depends on the server (a cold start, a busy dev server), not on the test: page loads get at least
# this long, while clicks and checks keep the suite's shorter limit so a wrong assertion still fails fast.
NAV_MIN_MS = 30000
NAV_ACTIONS = {"goto", "login", "logout", "new_doc"}


class StepError(Exception):
	pass


def substitute(text, variables):
	"""Replace {{key}} with variables[key]; unknown keys raise so typos fail loudly."""
	if not text:
		return ""

	def repl(m):
		key = m.group(1)
		if key not in variables:
			raise StepError(f"Unknown variable {{{{{key}}}}}")
		return str(variables[key])

	return VAR_RE.sub(repl, str(text))


def mask(text, secrets):
	for s in secrets:
		if s:
			text = text.replace(s, "••••")
	return text


# ---------- read-only runs ----------
# shortcut: a Frappe call is treated as a read when its name says so (get_*, load*, search*, run...); a whitelisted
# "get_" method that writes would slip through. For a hard guarantee also log in as a user without write permission.
READ_CALL_RE = re.compile(
	r"(^|\.)(get\w*|load\w*|run|search\w*|validate\w*|check\w*|query\w*|ping|login|logout|can_\w+|has_\w+|is_\w+|count\w*"
	r"|fetch\w*|format\w*|\w*_options|\w*boot\w*)$"
)
# blocked like any write, but not reported: desk housekeeping the user did not ask for
QUIET_CALLS = {
	"frappe.desk.doctype.route_history.route_history.deferred_insert",
	"frappe.model.utils.user_settings.save",
	"frappe.desk.listview.set_list_settings",
}


def blocked_call(method, url, allow=()):
	"""None if a browser request may go out in a read-only run, else a name for the write it would make.
	allow: extra method names the suite treats as reads (a custom app's own read calls)."""
	path = urlparse(url).path
	if "/api/" not in path:
		return None
	rest = re.sub(r"^v\d+/", "", path.split("/api/", 1)[1])
	if rest.startswith("method/"):
		name = rest[len("method/"):].strip("/")
		return None if READ_CALL_RE.search(name) or name in allow else name
	return None if method in ("GET", "HEAD", "OPTIONS") else f"{method} /api/{rest}"


# ---------- self-healing selectors ----------
# Only actions that act on an element; an assertion is never healed (that would hide a real failure).
IF_CHECKS = ("assert_visible", "assert_hidden", "assert_text", "assert_value", "assert_count", "assert_url", "assert_title",
	"expect_value", "expect_status")
IF_WAIT_MS = 3000  # how long an If's check waits for its answer, unless the step sets its own timeout
HEAL_ACTIONS = {"click", "dblclick", "fill", "type", "press", "select", "check", "uncheck", "hover", "upload"}

FINGERPRINT_JS = r"""
e => ({
	tag: e.tagName.toLowerCase(), id: e.id || '', name: e.getAttribute('name') || '', type: e.getAttribute('type') || '',
	text: (e.innerText || e.value || '').replace(/\s+/g, ' ').trim().slice(0, 80),
	aria: e.getAttribute('aria-label') || '', placeholder: e.getAttribute('placeholder') || '', title: e.getAttribute('title') || '',
	label: e.getAttribute('data-label') || '', role: e.getAttribute('role') || '',
	fieldname: e.closest('[data-fieldname]')?.getAttribute('data-fieldname') || '',
	cls: [...e.classList].slice(0, 4),
})
"""

# Finds the visible element most like the fingerprint; marks it data-ts-heal and returns a stable selector for it.
HEAL_JS = r"""
fp => {
	document.querySelectorAll('[data-ts-heal]').forEach(e => e.removeAttribute('data-ts-heal'));
	const txt = e => (e.innerText || e.value || '').replace(/\s+/g, ' ').trim().slice(0, 80);
	const score = e => {
		let s = 0;
		const a = (k, v, w) => { if (v && e.getAttribute(k) === v) s += w; };
		if (fp.id && e.id === fp.id) s += 5;
		a('name', fp.name, 3); a('aria-label', fp.aria, 3); a('placeholder', fp.placeholder, 3); a('data-label', fp.label, 3);
		a('title', fp.title, 2); a('role', fp.role, 1); a('type', fp.type, 1);
		if (fp.fieldname && e.closest('[data-fieldname]')?.getAttribute('data-fieldname') === fp.fieldname) s += 3;
		if (fp.text) s += txt(e) === fp.text ? 5 : (txt(e).includes(fp.text) || fp.text.includes(txt(e)) && txt(e)) ? 1 : 0;
		s += fp.cls.filter(c => e.classList.contains(c)).length * 0.5;
		return s;
	};
	const seen = [...document.querySelectorAll(fp.tag)].filter(e => e.getClientRects().length).map(e => [score(e), e]).sort((x, y) => y[0] - x[0]);
	if (!seen.length || seen[0][0] < 5 || (seen[1] && seen[1][0] === seen[0][0])) return null;
	const e = seen[0][1];
	e.setAttribute('data-ts-heal', '1');
	const q = v => JSON.stringify(v);
	const one = s => { try { return document.querySelectorAll(s).length === 1 && s; } catch (x) { return false; } };
	const fn = e.closest('[data-fieldname]')?.getAttribute('data-fieldname');
	return {
		selector: (e.id && one('#' + CSS.escape(e.id))) || (e.name && one(`${fp.tag}[name=${q(e.name)}]`))
			|| (e.getAttribute('aria-label') && one(`${fp.tag}[aria-label=${q(e.getAttribute('aria-label'))}]`))
			|| (fn && one(`[data-fieldname=${q(fn)}] ${fp.tag}`))
			|| (txt(e) && `${fp.tag}:visible:has-text(${q(txt(e))})`) || '',
		score: seen[0][0],
	};
}
"""


def snippet_inputs(step):
	"""A run_snippet step's per-use inputs: its value holds a JSON object like {"discount": "8"}."""
	raw = (step.get("value") or "").strip()
	if not raw:
		return {}
	try:
		data = json.loads(raw)
	except ValueError:
		raise StepError(f"Snippet inputs must be JSON, got {raw[:60]}") from None
	return {str(k): str(v) for k, v in data.items() if str(v) != ""} if isinstance(data, dict) else {}


def expand_steps(steps, load_snippet, _depth=0, _prefix="", _inputs=None, _first=1):
	"""Flatten run_snippet steps into [(step_no, step_dict)]. load_snippet(name) -> list of step dicts.

	Sub-steps carry `_params`: the inputs given where the snippet is used (inner uses win).
	An `if` step is followed by both its branches (Then, then Else, numbered on under it); their steps carry
	`_branches` [(if_step_no, "then" | "else"), ...] and run only when every If they sit under went their way."""
	if _depth > MAX_SNIPPET_DEPTH:
		raise StepError("Snippets nested too deep (possible cycle)")
	out = []
	for i, step in enumerate(steps, _first):
		no = f"{_prefix}{i}"
		if step.get("action") == "if":
			out.append((no, {**step, "_params": _inputs} if _inputs else step))
			n = 0
			for side, name in (("then", step.get("snippet")), ("else", step.get("else_snippet"))):
				if not name:
					continue
				inner = load_snippet(name)
				sub = expand_steps(inner, load_snippet, _depth + 1, f"{no}.", _inputs, n + 1)
				n += len(inner)
				out.extend((m, {**st, "_group": st.get("_group") or name, "_branches": [(no, side), *(st.get("_branches") or [])]})
					for m, st in sub)
		elif step.get("action") == "run_snippet":
			if not step.get("snippet"):
				raise StepError(f"Step {no}: run_snippet needs a snippet")
			inputs = {**(_inputs or {}), **snippet_inputs(step)}
			sub = expand_steps(load_snippet(step["snippet"]), load_snippet, _depth + 1, f"{no}.", inputs)
			keep = {"continue_on_failure": 1} if step.get("continue_on_failure") else {}  # "keep going" covers its steps
			out.extend((n, {**st, "_group": st.get("_group") or step["snippet"], **keep}) for n, st in sub)
		else:
			out.append((no, {**step, "_params": _inputs} if _inputs else step))
	return out


def on_site(base_url, url):
	"""Whether a page may be opened: only on the suite's own site (same scheme and host). Never file:// or other hosts:
	from the server's test browser those could show the server's files or reach internal services."""
	u, b = urlparse(url or ""), urlparse(base_url or "")
	if b.scheme == "file":  # a folder of pages (the engine's own tests): only files inside it
		return u.scheme == "file" and os.path.realpath(u.path).startswith(os.path.realpath(b.path).rstrip("/") + "/")
	if base_url:
		return (u.scheme, u.netloc) == (b.scheme, b.netloc)
	return u.scheme in ("http", "https")


def upload_path(name, folder):
	"""A file to upload, from the site's upload folder only (folder None: anywhere, for tests without a site)."""
	if not folder:
		return name
	path = os.path.realpath(os.path.join(folder, name or ""))
	if not path.startswith(os.path.realpath(folder) + os.sep):
		raise StepError(f"Files to upload come from {folder}: put the file there and give its name")
	return path


def resolve_url(base_url, url):
	if base_url and not re.match(r"^\w+://", url or ""):
		return urljoin(base_url.rstrip("/") + "/", (url or "").lstrip("/"))
	return url


def _var_name(name):
	name = (name or "").strip().strip("{}").strip()
	if not re.fullmatch(r"[\w.-]+", name):
		raise StepError("store_url / store_text need a variable name in Value, e.g. invoice_url")
	return name


def parse_rows(text):
	"""Data rows from CSV text: a header of variable names, then one row per pass. [] when empty."""
	import csv
	import io

	lines = [ln for ln in (text or "").splitlines() if ln.strip()]
	if not lines:
		return []
	reader = csv.reader(io.StringIO("\n".join(lines)))
	header = [h.strip() for h in next(reader)]
	bad = [h for h in header if not re.fullmatch(r"[\w.-]+", h)]
	if bad:
		raise StepError(f"Data rows: column names must be variable names, not {', '.join(map(repr, bad))}")
	rows = []
	for n, values in enumerate(reader, 2):
		if len(values) != len(header):
			raise StepError(f"Data rows, line {n}: {len(values)} values for {len(header)} columns (quote values with commas)")
		rows.append({h: v.strip() for h, v in zip(header, values, strict=True)})
	return rows


def expand_rows(steps, rows):
	"""The flattened steps once per data row: step numbers "<row>:<no>", grouped "Row n", the row's values in scope."""
	out = []
	for i, row in enumerate(rows, 1):
		label = f"Row {i} ({', '.join(f'{k}={v}' for k, v in row.items())})"[:120]
		for no, st in steps:
			out.append((f"{i}:{no}", {**st, "_row": row, "_row_no": i,
				"_group": f"{label} · {st['_group']}" if st.get("_group") else label}))
	return out


def step_scope(step, variables):
	"""Variables a step sees: the run's, with its data row's values and its snippet inputs (themselves {{var}}-able) in front."""
	params, defaults, row = step.get("_params"), step.get("_defaults"), step.get("_row")
	if not (params or defaults or row):
		return variables
	# snippet defaults < test/suite variables < the data row < inputs given where a snippet is used
	base = {**(defaults or {}), **variables, **(row or {})}
	return {**base, **{k: substitute(v, base) for k, v in (params or {}).items()}}


def step_timeout(step, default_timeout):
	timeout = step.get("timeout_ms") or default_timeout
	return max(timeout, NAV_MIN_MS) if step.get("action") in NAV_ACTIONS else timeout


def run_step(page, step, variables, base_url, default_timeout, login=None, upload_dir=None):
	"""Execute one step against a Playwright sync Page. Raises on failure."""
	from playwright.sync_api import expect

	action = step["action"]
	scope = step_scope(step, variables)
	sel = substitute(step.get("selector"), scope)
	val = step.get("value") if action.startswith("store_") else substitute(step.get("value"), scope)
	timeout = step_timeout(step, default_timeout)
	loc = page.locator(sel) if sel else None

	def need_sel():
		if not loc:
			raise StepError(f"{action} needs a selector")
		return loc

	match action:
		case "goto":
			url = resolve_url(base_url, sel or val)
			if not on_site(base_url, url):
				raise StepError(f"Only pages on the suite's site ({base_url or 'http or https'}) can be opened, not {url}")
			page.goto(url, timeout=timeout)
			if not on_site(base_url, page.url):  # a redirect away: show nothing of it, not even in the failure screenshot
				away = page.url
				page.goto("about:blank")
				raise StepError(f"The page went off the suite's site, to {away}")
			_signed_in(page, sel or val)
		case "click":
			need_sel().click(timeout=timeout)
		case "dblclick":
			need_sel().dblclick(timeout=timeout)
		case "fill":
			if step.get("_typed_ms"):  # demo mode: typed the way a person types, so a viewer can read along
				need_sel().fill("", timeout=timeout)
				loc.press_sequentially(val or "", delay=step["_typed_ms"], timeout=timeout)
			else:
				need_sel().fill(val, timeout=timeout)
		case "type":
			need_sel().press_sequentially(val, timeout=timeout)
		case "press":
			if loc:
				loc.press(val, timeout=timeout)
			else:
				page.keyboard.press(val)
		case "select":
			need_sel().select_option(val, timeout=timeout)
		case "check":
			need_sel().check(timeout=timeout)
		case "uncheck":
			need_sel().uncheck(timeout=timeout)
		case "hover":
			need_sel().hover(timeout=timeout)
		case "upload":
			need_sel().set_input_files(upload_path(val, upload_dir), timeout=timeout)
		case "wait":
			page.wait_for_timeout(int(val or 1000))
		case "wait_for":
			need_sel().first.wait_for(timeout=timeout)
		case "assert_visible":
			expect(need_sel().first).to_be_visible(timeout=timeout)
		case "assert_hidden":
			expect(need_sel().first).to_be_hidden(timeout=timeout)
		case "assert_text":
			expect(need_sel().first).to_contain_text(val, timeout=timeout)
		case "assert_value":
			expect(need_sel().first).to_have_value(val, timeout=timeout)
		case "assert_count":
			expect(need_sel()).to_have_count(int(val), timeout=timeout)
		case "assert_url":
			expect(page).to_have_url(re.compile(re.escape(val or sel)), timeout=timeout)
		case "assert_title":
			expect(page).to_have_title(re.compile(re.escape(val or sel)), timeout=timeout)
		case "store_url":
			variables[_var_name(val)] = page.url
		case "store_text":
			el = need_sel().first
			tag = el.evaluate("e => e.tagName")
			variables[_var_name(val)] = (el.input_value(timeout=timeout) if tag in ("INPUT", "TEXTAREA", "SELECT") else el.inner_text(timeout=timeout)).strip()
		case "store_value":
			r = _read_value(page, sel, timeout)  # a date keeps its stored form (2026-12-09): it goes back into filters
			variables[_var_name(val)] = _plain(r.get("raw") or r["value"])
		case "store_record":
			variables[_var_name(val)] = _read_record(page, base_url, sel, timeout)
		case "expect_value":
			_expect_value(page, sel, val, timeout)
		case "screenshot":
			pass  # the caller captures a screenshot for this action
		case "viewport":  # e.g. 390x844 to show a page at phone width
			w, _, h = (val or sel or "").lower().partition("x")
			if not (w.strip().isdigit() and h.strip().isdigit()):
				raise StepError(f"viewport needs WIDTHxHEIGHT, e.g. 390x844, not '{val or sel}'")
			page.set_viewport_size({"width": int(w), "height": int(h)})
		case "login":
			frappe_login(page, base_url, sel, val, timeout, login)
		case "logout":
			page.context.clear_cookies()  # a test-run logout; the UI logout needs a confirm dialog
			page.goto(resolve_url(base_url, "/login"), timeout=timeout)
		case "new_doc":
			page.goto(resolve_url(base_url, f"/desk/{slug(val or sel)}/new"), timeout=timeout)
			_signed_in(page, "")
			_wait_form(page, timeout)
		case "set_field":
			frappe_set_field(page, sel, val, timeout)
		case "save":
			frappe_save(page, timeout)
		case "workflow":
			frappe_workflow(page, val or sel, timeout)
		case "expect_status":
			expect(page.locator(STATUS).filter(has_text=val or sel).first).to_be_visible(timeout=timeout)
		case "create_from":
			frappe_create_from(page, val or sel, timeout)
		case "if":  # the check, answered quietly: True / False picks the branch (see run_case)
			check = step.get("check")
			if check not in IF_CHECKS:
				raise StepError(f"If needs a check, one of: {', '.join(IF_CHECKS)}")
			try:
				run_step(page, {**step, "action": check, "timeout_ms": step.get("timeout_ms") or IF_WAIT_MS},
					variables, base_url, default_timeout, login, upload_dir)
				return True
			except Exception:
				return False
		case _:
			raise StepError(f"Unknown action {action}")


# ---------- Frappe desk helpers ----------
# ---------- values in reports and forms ----------
# A value is named the way a reader names it, and read from Frappe's own data, not scraped from the screen:
#   report: "Valuation Rate" (first row), "Valuation Rate[3]", "Valuation Rate[Serial No=SN…]"
#   form:   "Grand Total", "items[2].rate", "items[Item Code=GWJP657001].rate"  (fieldname or label)
# It returns the raw value (a number stays a number), where it was found, and the cell or field to show.
READ_VALUE_JS = r"""
([spec, expected, reveal]) => {
	const norm = (s) => String(s ?? '').trim().toLowerCase();
	const info = typeof get_number_format_info === 'function'
		? get_number_format_info(frappe.boot.sysdefaults.number_format || '#,###.##') : { decimal_str: '.' };
	// a number as people write it: "12,345.67", "$ 12,345.67", "AED 12,345.67", "-30.75"; not "ABC1234567"
	const num = (v) => {
		if (typeof v === 'number') return v;
		const m = String(v ?? '').trim().match(/^(-?)\s*(?:[A-Z]{3}\s+|[^\w\s-]{1,3}\s*)?(-?\d[\d.,' ]*?)\s*(?:[A-Z]{3}|[^\w\s.,-]{1,3}|%)?$/);
		if (!m) return null;
		const n = typeof flt === 'function' ? flt(m[2]) : parseFloat(m[2].replace(/,/g, ''));
		return m[1] ? -n : n;
	};
	const decimals = (v) => {
		const s = String(v ?? ''), i = s.lastIndexOf(typeof v === 'number' ? '.' : info.decimal_str);
		return i < 0 ? 0 : (s.slice(i + 1).match(/^\d+/) || [''])[0].length;
	};
	const pickRow = (rows, rowSpec, cellOf, colOf, what) => {  // rowSpec: "", "3" or "Key=Value"
		if (!rows.length) return { error: `The ${what} has no rows` };
		if (!rowSpec) return { i: 0 };
		if (/^\d+$/.test(rowSpec)) {
			const i = +rowSpec - 1;
			return i < rows.length ? { i } : { error: `Row ${rowSpec} does not exist: the ${what} has ${rows.length} rows` };
		}
		const eq = rowSpec.indexOf('=');
		if (eq < 0) return { error: `Write the row as a number or Column=Value, not "${rowSpec}"` };
		const key = colOf(rowSpec.slice(0, eq));
		if (key.error) return key;
		const want = rowSpec.slice(eq + 1).trim();
		const i = rows.findIndex((r) => { const v = cellOf(r, key); return norm(v) === norm(want) || (num(v) !== null && num(v) === num(want)); });
		return i < 0 ? { error: `No row where ${key.label} is ${want} (${rows.length} rows)` } : { i };
	};
	// a date field holds 2026-12-09 but shows (and {{today}} gives) the site's format, e.g. 09-12-2026
	const shown = (v, df) => v && df && ['Date', 'Datetime'].includes(df.fieldtype) && frappe.datetime
		? frappe.datetime.str_to_user(v) : v;
	const out = (value, where, cell, df) => ({ ok: true, value: shown(value, df), raw: shown(value, df) !== value ? value : undefined,
		num: df && ['Date', 'Datetime'].includes(df.fieldtype) ? null : num(value), where, cell, expected_num: num(expected), expected_decimals: decimals(expected) });
	const route = (frappe.get_route && frappe.get_route()) || [];
	const dt = (route[0] === 'query-report' && frappe.query_report && frappe.query_report.datatable)
		|| (route[0] === 'List' && window.cur_list && cur_list.datatable);
	if (dt) {
		const dm = dt.datamanager, cols = dm.getColumns().filter((c) => c.id !== '_rowIndex' && c.id !== '_checkbox');
		const colOf = (k) => {
			const c = cols.find((c) => norm(c.content) === norm(k) || norm(c.id) === norm(k));
			return c ? { i: c.colIndex, label: c.content || c.id }
				: { error: `No column "${k.trim()}". Columns: ${cols.map((c) => c.content || c.id).join(', ')}` };
		};
		const m = spec.match(/^(.+?)\s*(?:\[\s*(.*?)\s*\])?$/);
		const col = colOf(m[1]);
		if (col.error) return col;
		const rows = dm.getRows(), r = pickRow(rows, m[2], (row, k) => row[k.i] && row[k.i].content, colOf, 'report');
		if (r.error) return r;
		const rowIndex = rows[r.i][0] ? rows[r.i][0].rowIndex : r.i;
		if (reveal && !document.querySelector(`.dt-cell--${col.i}-${rowIndex}`)) dt.rowmanager.scrollToRow(rowIndex);
		return out(rows[r.i][col.i] && rows[r.i][col.i].content,
			`${col.label}` + (m[2] ? ` [${m[2]}]` : ' [row 1]'), `.page-container:visible .dt-cell--${col.i}-${rowIndex}`);
	}
	const frm = route[0] === 'Form' && window.cur_frm;
	if (!frm) return { error: 'This page has no report table or form to read a value from' };
	const LAYOUT = ['Section Break', 'Column Break', 'Tab Break', 'HTML', 'Button', 'Heading', 'Fold'];
	const fieldOf = (doctype) => (k) => {
		const fields = frappe.get_meta(doctype).fields.filter((f) => !LAYOUT.includes(f.fieldtype));  // an "Items" section is not the Items table
		const f = fields.find((f) => f.fieldname === k.trim()) || fields.find((f) => norm(f.label) === norm(k));
		return f ? { i: f.fieldname, label: f.label || f.fieldname, df: f } : { error: `No field "${k.trim()}" in ${doctype}` };
	};
	// a field above the user's permission level reaches the form as 0 or empty: say so, never compare that
	// (the server applies the same rule: roles with read at that level; Administrator passes every level)
	const unreadable = (f) => f.df.permlevel && frappe.session.user !== 'Administrator' && !(frm.perm && frm.perm[f.df.permlevel] && frm.perm[f.df.permlevel].read)
		? { error: `${frappe.session.user} cannot see ${f.label} (permission level ${f.df.permlevel}); log in as a user who can` } : null;
	const m = spec.match(/^(.+?)\s*\[\s*(.*?)\s*\]\s*\.\s*(.+)$/);
	if (!m) {
		const f = fieldOf(frm.doctype)(spec);
		if (f.error || unreadable(f)) return f.error ? f : unreadable(f);
		return out(frm.doc[f.i], f.label, `.page-container:visible .frappe-control[data-fieldname="${f.i}"]`, f.df);
	}
	const t = fieldOf(frm.doctype)(m[1]);
	if (t.error) return t;
	if (t.df.fieldtype !== 'Table') return { error: `${t.label} is not a table` };
	const rows = frm.doc[t.i] || [], cf = fieldOf(t.df.options), f = cf(m[3]);
	if (f.error || unreadable(f)) return f.error ? f : unreadable(f);
	const r = pickRow(rows, m[2], (row, k) => row[k.i], cf, `${t.label} table`);
	if (r.error) return r;
	const pager = reveal && frm.fields_dict[t.i] && frm.fields_dict[t.i].grid && frm.fields_dict[t.i].grid.grid_pagination;
	if (pager) {  // a long table shows 50 rows a page: turn to the row's page
		const at = Math.ceil((r.i + 1) / pager.page_length);
		if (at !== pager.page_index) pager.go_to_page(at);
	}
	const rowSel = `.page-container:visible [data-fieldname="${t.i}"] .grid-row[data-idx="${r.i + 1}"]`;
	return { ...out(rows[r.i][f.i], `${t.label} row ${r.i + 1}: ${f.label}`, `${rowSel} [data-fieldname="${f.i}"]`, f.df), row: rowSel };
}
"""
VALUE_OP_RE = re.compile(r"\s*(>=|<=|!=|>|<|=)?\s*(.*?)(?:\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?))?\s*", re.S)


def _plain(value):
	"""A read value as a variable: 12345.67 stays 12345.67, 3.0 becomes 3, None becomes ''."""
	if isinstance(value, float) and value.is_integer():
		return str(int(value))
	return "" if value is None else str(value)


def _read_value(page, spec, timeout, expected="", until=None):
	"""Poll READ_VALUE_JS until it finds the value (and until(r) holds), or raise with the last reason."""
	end, r = time.monotonic() + timeout / 1000, {}
	while True:
		try:
			r = page.evaluate(READ_VALUE_JS, [spec or "", expected, False])
		except Exception as e:  # the page is still loading Frappe
			r = {"error": str(e).split("\n")[0]}
		if r.get("ok") and (until is None or until(r)):
			return r
		if time.monotonic() >= end:
			if r.get("ok"):
				return r
			raise StepError(r.get("error") or f"Could not read {spec}")
		page.wait_for_timeout(250)


def value_matches(r, op, expected, tol):
	"""Compare a read value with what a step expects. Numbers compare as numbers, at the expected number's
	decimals (12,345.67 matches 12345.6712) or within ± tol; anything else compares as trimmed text."""
	a, b = r.get("num"), r.get("expected_num")
	if a is not None and b is not None:
		# + 1e-9: in floats 12345.68 - 12345.67 is 0.0100000000002, which must still be within ± 0.01
		eq = abs(a - b) <= float(tol) + 1e-9 if tol else abs(round(a, r.get("expected_decimals") or 0) - b) < 1e-9
		return {None: eq, "=": eq, "!=": not eq, ">": a > b and not eq, "<": a < b and not eq,
			">=": a > b or eq, "<=": a < b or eq}[op]
	if op in (">", "<", ">=", "<="):
		return False
	want = expected.strip().lower()
	eq = any(str(v).strip().lower() == want for v in (r.get("value") if r.get("value") is not None else "", r.get("raw")) if v is not None)
	return not eq if op == "!=" else eq


def _expect_value(page, spec, value, timeout):
	op, expected, tol = VALUE_OP_RE.fullmatch(value or "").groups()
	r = _read_value(page, spec, timeout, expected, lambda r: value_matches(r, op, expected, tol))
	if not value_matches(r, op, expected, tol):
		want = f"{op or ''} {expected}".strip() + (f" ± {tol}" if tol else "")
		raise StepError(f"{r['where']}: expected {want}, found {_plain(r.get('value')) or '(empty)'}")


def value_target(page, spec):
	"""The cell or field a value step read, scrolled into the table's view, and what it holds (presentation)."""
	try:
		r = page.evaluate(READ_VALUE_JS, [spec or "", "", True])
		if r.get("ok"):
			page.wait_for_timeout(150)  # let a scrolled table draw the row
			cell = page.locator(r["cell"])
			if r.get("row") and not cell.count():  # a field that is not a grid column: show its row
				cell = page.locator(r["row"])
			return cell, f"Found {_plain(r.get('value')) or '(empty)'} in {r['where']}"
	except Exception:
		pass
	return None, ""

# Frappe keeps previous pages in the DOM (hidden), so every lookup is scoped to what is visible.
# A form with a workflow shows two pills: the document status (Draft) and the workflow state (Initiated).
STATUS = ".page-head:visible .page-indicator-pill, .page-head:visible .indicator-pill"
ROW_FIELD_RE = re.compile(r"^\s*(.+?)\s*\[\s*(\d+)\s*\]\s*\.\s*(.+?)\s*$")

# Marks the control for `key` (fieldname or label) with data-ts-target, opening its tab / collapsed section.
FIND_FIELD_JS = r"""
([key, scopeSel]) => {
	document.querySelectorAll('[data-ts-target]').forEach(e => e.removeAttribute('data-ts-target'));
	const shown = e => { const pc = e.closest('.page-container'); return !pc || getComputedStyle(pc).display !== 'none'; };
	const scope = scopeSel ? [...document.querySelectorAll(scopeSel)].find(e => e.getClientRects().length) : document;  // fixed-position panels have no offsetParent
	if (!scope) return null;
	const norm = t => (t || '').replace(/\*/g, '').replace(/\s+/g, ' ').trim().toLowerCase();
	const all = [...scope.querySelectorAll('.frappe-control[data-fieldname]')].filter(e => shown(e) && (scopeSel || !e.closest('.form-in-grid, .grid-row')));
	const c = all.find(e => e.dataset.fieldname === key)
		|| all.find(e => norm(e.querySelector('.control-label, label, .grid-heading-row')?.innerText) === norm(key));
	if (!c) return null;
	const pane = c.closest('.tab-pane');
	if (pane && !pane.classList.contains('active')) document.querySelector(`[data-bs-target="#${pane.id}"], [href="#${pane.id}"], [aria-controls="${pane.id}"]`)?.click();
	const head = c.closest('.form-section')?.querySelector('.section-head.collapsed');
	if (head) head.click();
	c.setAttribute('data-ts-target', '1');
	return { fieldname: c.dataset.fieldname, fieldtype: c.dataset.fieldtype, label: (c.querySelector('.control-label, label')?.innerText || '').trim() };
}
"""


def slug(doctype):
	return (doctype or "").strip().lower().replace(" ", "-")


def screen_message(page):
	"""Text of a visible Frappe dialog (validation error, permission error...), if any."""
	try:
		box = page.locator(".modal.show .modal-body:visible").first
		return box.inner_text(timeout=300).strip() if box.count() else ""
	except Exception:
		return ""


def _wait_form(page, timeout):
	page.locator(".page-head:visible").first.wait_for(timeout=timeout)
	page.locator(".frappe-control[data-fieldname]:visible").first.wait_for(timeout=timeout)


def frappe_login(page, base_url, user, password, timeout, login=None):
	"""login(user, password) -> sid, when given, checks the password on the server and returns a session: the
	password never goes through the browser, so it cannot end up in a trace or a video. Without it the login page
	is filled in (outside a Frappe site, e.g. unit tests)."""
	page.context.clear_cookies()
	if login:
		try:
			sid = login(user, password)
		except Exception as e:
			raise StepError(f"Login failed for {user}: {str(e) or type(e).__name__}") from None
		page.context.add_cookies([{"name": "sid", "value": sid, "url": resolve_url(base_url, "/")}])
		page.goto(resolve_url(base_url, "/desk"), timeout=timeout)
		return
	page.goto(resolve_url(base_url, "/login"), timeout=timeout)
	page.locator("#login_email").fill(user, timeout=timeout)
	page.locator("#login_password").fill(password, timeout=timeout)
	page.locator("#login_password").press("Enter")
	try:
		page.wait_for_url(lambda u: "/login" not in u, timeout=timeout)
	except Exception:
		msg = page.locator(".login-content .page-card-body .text-danger, .invalid-login, .indicator.red").all_inner_texts()
		raise StepError(f"Login failed for {user}" + (f": {' '.join(msg).strip()}" if any(msg) else "")) from None


def _find(page, key, scope, timeout):
	end = time.monotonic() + timeout / 1000
	while time.monotonic() < end:
		info = page.evaluate(FIND_FIELD_JS, [key, scope])
		if info:
			page.wait_for_timeout(150)  # let a just-opened section / tab render
			return info, page.locator("[data-ts-target]")
		page.wait_for_timeout(200)
	raise StepError(f"No field '{key}' on this form")


def _set_control(page, ctrl, info, value, timeout):
	ftype, label = info["fieldtype"], info["label"] or info["fieldname"]
	if ftype in ("Link", "Dynamic Link", "Table MultiSelect"):
		inp = ctrl.locator("input").first
		inp.fill(value, timeout=timeout)
		option = ctrl.locator("[role=option], .awesomplete li").filter(has_text=value).first
		try:
			option.click(timeout=timeout)
		except Exception:
			raise StepError(f"'{value}' is not offered for {label}: it doesn't exist, is filtered out, or this user can't see it") from None
	elif ftype == "Select":
		ctrl.locator("select").first.select_option(label=value, timeout=timeout)
	elif ftype == "Check":
		box = ctrl.locator("input[type=checkbox]").first
		box.set_checked(str(value).strip().lower() in ("1", "true", "yes", "on", "y"), timeout=timeout)
	elif ftype in ("Text Editor", "HTML Editor"):
		ed = ctrl.locator(".ql-editor, textarea").first
		ed.click(timeout=timeout)
		ed.fill(value, timeout=timeout)
	elif ftype in ("Small Text", "Text", "Long Text", "Code"):
		ctrl.locator("textarea").first.fill(value, timeout=timeout)
	else:  # Data, Int, Float, Currency, Percent, Date, Datetime, ...
		inp = ctrl.locator("input").first
		inp.fill(value, timeout=timeout)
		inp.press("Escape" if ftype in ("Date", "Datetime", "Time") else "Tab")
	page.wait_for_timeout(300)  # client scripts react to the change


def _settle(page, timeout):
	"""Wait until the form's own requests (a Link's fetched values, an item's rates) have come back."""
	page.wait_for_timeout(250)  # the change event fires its request after the value lands
	try:
		page.wait_for_function("() => !(window.frappe?.request?.ajax_count)", timeout=timeout)
	except Exception:
		pass  # a slow request is the next step's problem, with a clearer message there


def frappe_set_field(page, key, value, timeout):
	"""key: field label or fieldname, or `items[1].discount_percentage` for a child-table row."""
	m = ROW_FIELD_RE.match(key or "")
	if not m:
		info, ctrl = _find(page, key, None, timeout)
		_set_control(page, ctrl, info, value, timeout)
		return _settle(page, timeout)
	table, idx, field = m.group(1), int(m.group(2)), m.group(3)
	_info, grid = _find(page, table, None, timeout)
	rows = grid.locator(".grid-body .grid-row")
	while rows.count() < idx:
		grid.locator(".grid-add-row").first.click(timeout=timeout)
		page.wait_for_timeout(300)
	rows.nth(idx - 1).locator(".btn-open-row").first.click(timeout=timeout)
	page.locator(".form-in-grid:visible").first.wait_for(timeout=timeout)
	info, ctrl = _find(page, field, ".form-in-grid", timeout)
	_set_control(page, ctrl, info, value, timeout)
	_settle(page, timeout)
	page.keyboard.press("Escape")
	page.locator(".form-in-grid:visible").first.wait_for(state="hidden", timeout=timeout)


def _status(page):
	try:
		return " / ".join(t.strip() for t in page.locator(STATUS).all_inner_texts() if t.strip())
	except Exception:
		return ""


def _wait_until(page, done, what, timeout, confirm=False):
	"""Wait for done(); a red dialog fails the step. confirm: answer Yes to a question the action asks on its way
	(a save's "Posting Date will change to today... Are you sure?")."""
	end, said = time.monotonic() + timeout / 1000, None
	while time.monotonic() < end:
		if done():  # success first: a notice shown after it (e.g. "Email sent to ...") is information, not failure
			page.wait_for_timeout(800)
			if screen_message(page):
				page.wait_for_timeout(1500)  # readable in the video
				page.keyboard.press("Escape")
			return
		msg = screen_message(page)
		yes = page.locator('.modal.show button:has-text("Yes")')
		if confirm and msg and yes.count() and yes.first.is_visible():
			page.wait_for_timeout(1200)  # readable in the video
			yes.first.click()
			page.wait_for_timeout(300)
			continue
		if msg and "are you sure" not in msg.lower():
			# Frappe marks errors red (orange: warnings); a blue or green notice ("Claim Approved") is information
			notice = page.locator(".modal.show .modal-header .indicator:is(.blue, .green, .gray)")
			if not (notice.count() and notice.first.is_visible()):
				raise StepError(f"{what} failed: {msg}")
			said = msg  # a server error can come as a blue "Message" too: if nothing finishes, this is why
			page.wait_for_timeout(1500)  # readable in the video
			page.keyboard.press("Escape")
			continue
		page.wait_for_timeout(200)
	raise StepError(f"{what} did not finish in {timeout} ms" + (f". The site said: {said}" if said else ""))


def frappe_save(page, timeout):
	def saved():
		return "/new-" not in page.url and "Not Saved" not in _status(page)
	# a keypress can be lost (a field's dropdown has focus, a form still settling): leave the field and press
	# Ctrl+S, then click the form's Save button, then ask the form itself
	tries = (lambda: page.keyboard.press("Control+s"),
		lambda: page.locator(".page-head:visible .primary-action").first.click(timeout=3000),
		lambda: page.evaluate("() => { window.cur_frm?.save(); }"))  # not awaited: a save held by a dialog never settles
	for attempt in tries:
		page.evaluate("() => document.activeElement?.blur()")
		try:
			attempt()
		except Exception:
			continue
		try:
			return _wait_until(page, saved, "Save", min(timeout, 6000), confirm=True)
		except StepError as e:
			if "did not finish" not in str(e) or "The site said" in str(e):
				raise
	_wait_until(page, saved, "Save", timeout, confirm=True)


def frappe_workflow(page, action_name, timeout):
	before = _status(page)
	item = page.locator(f'role=menuitem[name="{action_name}"]')
	end, offered = time.monotonic() + timeout / 1000, []
	while True:  # after a previous action the menu is rebuilt a moment later: open it again until it is there
		page.locator('.page-head:visible button:has-text("Actions")').first.click(timeout=timeout)
		try:
			item.first.click(timeout=2500)
			break
		except Exception:
			offered = [t.strip() for t in page.locator("[role=menuitem]").all_inner_texts() if t.strip()]
			page.keyboard.press("Escape")
			if time.monotonic() > end:
				raise StepError(f"Workflow action '{action_name}' is not available here. Offered: {', '.join(offered) or 'none'}") from None
			page.wait_for_timeout(700)
	# a confirmation ("Yes") or a dialog with defaults (an approval's amounts): accept it with its main button
	ok = page.locator('.modal.show button:has-text("Yes"), .modal.show .btn-modal-primary')
	page.wait_for_timeout(600)
	if ok.count() and ok.first.is_visible():
		ok.first.click()
	_wait_until(page, lambda: _status(page) not in ("", before), f"Workflow '{action_name}'", timeout)


def frappe_create_from(page, target, timeout):
	page.reload(timeout=timeout)  # the Create menu is built on load, not after a workflow change
	_wait_form(page, timeout)
	item = page.locator(f'role=menuitem[name="{target}"]')
	end = time.monotonic() + timeout / 1000
	while True:  # a click on a menu that is still being built does nothing: try again until the new form opens
		page.locator('.page-head:visible button:has-text("Create")').first.click(timeout=timeout)
		try:
			item.first.click(timeout=2500)
		except Exception:
			offered = [t.strip() for t in page.locator("[role=menuitem]").all_inner_texts() if t.strip()]
			page.keyboard.press("Escape")
			if time.monotonic() > end:
				raise StepError(f"'{target}' is not in the Create menu. Offered: {', '.join(offered) or 'none'}") from None
			page.wait_for_timeout(700)
			continue
		try:
			page.wait_for_url(re.compile(r"/new-"), timeout=6000)
			break
		except Exception:
			msg = screen_message(page)
			if msg:
				raise StepError(f"Create {target} failed: {msg}") from None
			if time.monotonic() > end:
				raise StepError(f"Create {target} did not open a new form") from None
	_wait_form(page, timeout)


def _fingerprint(page, step, variables, timeout):
	"""What the step's element looks like (waits for it like the action would). None: not an element action;
	False: the element never showed up."""
	if step["action"] not in HEAL_ACTIONS or not step.get("selector"):
		return None
	try:
		return page.locator(substitute(step["selector"], step_scope(step, variables))).first.evaluate(FINGERPRINT_JS, timeout=timeout)
	except Exception:
		return False


def _heal(page, step, variables, base_url, default_timeout):
	"""Retry an element action on the element most like the one it last worked on; returns the new selector or None."""
	fp = step.get("fingerprint")
	if step["action"] not in HEAL_ACTIONS or not fp:
		return None
	try:
		found = page.evaluate(HEAL_JS, json.loads(fp) if isinstance(fp, str) else fp)
		if not found:
			return None
		run_step(page, {**step, "selector": "[data-ts-heal]", "timeout_ms": 3000}, variables, base_url, default_timeout)
		return found["selector"] or "[an element with no stable selector]"
	except Exception:
		return None


# Presentation mode: a run someone will watch on video. Slower actions, a caption bar, the element outlined.
# The caption sits like a subtitle, above the bottom edge: a player draws its controls there, and the top holds
# the page title and filters a viewer needs.
PRESENT_SLOW_MO_MS, PRESENT_PAUSE_MS = 400, 2500  # long enough to read a two-line caption
OUTLINED = {"click", "dblclick", "fill", "type", "select", "check", "uncheck", "hover", "upload"}
VALUE_ACTIONS = {"store_value", "expect_value"}  # read from a report or form, see READ_VALUE_JS
ASSERT_OUTLINED = {"assert_visible", "assert_text", "assert_value", "assert_count", "wait_for", "store_text"}
# The caption's words live in data attributes drawn by CSS, so they are not page text: a step's
# text= selector or assertion can never match the caption itself.
CAPTION_JS = r"""
([title, line, note, result, tone, bare]) => {
	let bar = document.getElementById('ts-caption');
	if (!bar) {
		const css = document.createElement('style');
		css.textContent = '#ts-caption{position:fixed;left:24px;right:24px;bottom:12vh;border-radius:8px;z-index:2147483647;pointer-events:none;display:flex;flex-direction:column;'
			+ 'background:rgba(17,24,39,.92);color:#fff;font:clamp(15px,1.3vw,28px)/1.4 system-ui,sans-serif;padding:.6em 1em}'
			+ '#ts-caption::before{content:attr(data-title);display:block;font-weight:700;color:#fbbf24}'
			+ '#ts-caption::after{content:attr(data-line) "\\A" attr(data-note);white-space:pre-line}'
			+ '#ts-result{order:2}#ts-result:not([data-text=""])::before{content:attr(data-text);display:block;margin-top:4px;font-weight:600;white-space:pre-line}'
			+ '#ts-result[data-tone=pass]{color:#4ade80}#ts-result[data-tone=fail]{color:#f87171}#ts-result[data-tone=known]{color:#fbbf24}';
		bar = document.createElement('div');
		bar.id = 'ts-caption';
		bar.setAttribute('aria-hidden', 'true');
		const res = document.createElement('div');
		res.id = 'ts-result';
		bar.append(res);
		document.documentElement.append(css, bar);
	}
	bar.style.display = bare ? 'none' : '';  // "Hide caption text": only the pointer, outlines and zoom tell the story
	if (bar.dataset.line !== line) {  // a new step: the last step's outlines would point at the wrong thing
		document.querySelectorAll('[data-ts-outline]').forEach(e => { e.style.outline = ''; e.removeAttribute('data-ts-outline'); });
		document.getElementById('ts-circle')?.remove();
	}
	Object.assign(bar.dataset, {title, line, note});
	Object.assign(bar.querySelector('#ts-result').dataset, {text: result || '', tone: tone || ''});
}
"""
OUTLINE_JS = "e => { document.documentElement.style.overflow = ''; e.scrollIntoView({block: 'center'}); e.style.outline = '3px solid #f59e0b'; e.style.outlineOffset = '-3px'; e.dataset.tsOutline = 1; }"
# every match of a check, so a count or a value is visible on screen, not only the first one.
# Outlines sit inside the element: a table cell clips anything drawn outside it. OUTLINE_JS also lets the page
# scroll again (see ZOOM_JS) so it can bring the next element into view.
OUTLINE_ALL_JS = "es => { es.slice(0, 50).forEach(e => { e.style.outline = '2px solid #f59e0b'; e.style.outlineOffset = '-2px'; e.dataset.tsOutline = 1; }); }"
# video has no mouse pointer: draw one that glides to the step's element (from where the last step left it,
# also across a page load), and for a click a ring where it lands. Returns the new position.
POINTER_MAKE = """
	let c = document.getElementById('ts-pointer');
	if (!c) {
		c = document.createElement('div');
		c.id = 'ts-pointer';
		c.setAttribute('aria-hidden', 'true');
		c.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2l15 11.5-6.6.9 3.9 7.1-2.9 1.5-3.8-7.2L4 20z" '
			+ 'fill="#111827" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
		Object.assign(c.style, {position: 'fixed', left: '-4px', top: '-2px', zIndex: 2147483647, pointerEvents: 'none',
			transform: `translate(${from[0]}px, ${from[1]}px)`});
		Object.assign(c.dataset, {x: from[0], y: from[1]});
		document.documentElement.append(c);
	}
"""
# The pointer travels like a hand: along a gentle curve, eased, taking longer for longer distances. mode "click"
# adds a ring where it clicks, "circle" rings what a check looked at. Returns [x, y, ms of the movement].
POINTER_JS = """(e, [mode, from]) => {
	const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
""" + POINTER_MAKE + """
	const x0 = +c.dataset.x, y0 = +c.dataset.y, dist = Math.hypot(x - x0, y - y0);
	const ms = dist < 3 ? 0 : Math.round(Math.min(1100, Math.max(350, 300 + dist * 0.6)));
	const bend = Math.min(90, dist * 0.2) * (x >= x0 ? -1 : 1);  // the control point, off to one side
	const qx = (x0 + x) / 2 - (y - y0) / (dist || 1) * bend, qy = (y0 + y) / 2 + (x - x0) / (dist || 1) * bend;
	c.style.transition = 'none';
	c.style.transform = `translate(${x}px, ${y}px)`;
	Object.assign(c.dataset, {x, y});  // where it is, for the zoom to carry it
	if (ms) c.animate([...Array(13).keys()].map((i) => {
		const t = i / 12, u = 1 - t;
		return {transform: `translate(${u * u * x0 + 2 * u * t * qx + t * t * x}px, ${u * u * y0 + 2 * u * t * qy + t * t * y}px)`};
	}), {duration: ms, easing: 'cubic-bezier(.45,.05,.35,1)'});
	if (mode === 'click') setTimeout(() => {
		const d = document.createElement('div');
		d.setAttribute('aria-hidden', 'true');
		Object.assign(d.style, {position: 'fixed', left: (x - 14) + 'px', top: (y - 14) + 'px', width: '28px', height: '28px',
			borderRadius: '50%', border: '3px solid #f59e0b', background: 'rgba(245,158,11,.35)', zIndex: 2147483646,
			pointerEvents: 'none', transition: 'transform .5s .4s, opacity .5s .4s'});
		document.documentElement.append(d);
		requestAnimationFrame(() => requestAnimationFrame(() => { d.style.transform = 'scale(2.2)'; d.style.opacity = '0'; }));
		setTimeout(() => d.remove(), 1400);
	}, ms);
	if (mode === 'circle') setTimeout(() => {  // a ring drawn round what was checked, like a presenter's marker
		const d = document.createElement('div'), pad = 10;
		d.id = 'ts-circle';
		d.setAttribute('aria-hidden', 'true');
		Object.assign(d.style, {position: 'fixed', left: (r.left - pad) + 'px', top: (r.top - pad) + 'px',
			width: (r.width + 2 * pad) + 'px', height: (r.height + 2 * pad) + 'px', borderRadius: '50%',
			border: '3px solid #f59e0b', zIndex: 2147483646, pointerEvents: 'none'});
		document.documentElement.append(d);
		d.animate([{opacity: 0, transform: 'scale(1.4)'}, {opacity: 1, transform: 'scale(1)'}], {duration: 350, easing: 'ease-out'});
	}, ms);
	return [x, y, ms];
}"""
# Demo mode keeps the pointer on screen: after a page load, put it back where it was. Returns where it is.
PARK_JS = """(from) => {
""" + POINTER_MAKE + """
	return [+c.dataset.x, +c.dataset.y];
}"""
# True the first time a step sees this page (a load or a desk route change): demo mode shows it whole first.
FRESH_PAGE_JS = "() => { const u = location.pathname + location.search; const f = window.__tsPage !== u; window.__tsPage = u; return f; }"

# Pan and zoom: the page (body) is scaled up around what the step works on, like a screen recording that follows
# the action, and eased back to 1 for a step with nothing to show. The caption and the pointer live outside the
# body, so they keep their size. Never zooms under an open dialog: a transformed body would move it.
# Body coordinates are kept in data attributes so the next zoom can undo this one when it measures.
ZOOM_JS = """(els, max) => {
	const b = document.body, W = innerWidth, H = innerHeight, d = b.dataset;
	const s0 = +d.tsZoom || 1, cx0 = d.tsZoom ? +d.tsZx : W / 2, cy0 = d.tsZoom ? +d.tsZy : H / 2;
	const un = (x, y) => [cx0 + (x - W / 2) / s0, cy0 + (y - H / 2) / s0];  // where a point is without the zoom
	// one fixed origin: changing transform-origin on a scaled page moves it at once, before the easing starts
	b.style.transformOrigin = '0 0';
	b.style.transition = 'transform .9s cubic-bezier(.65,0,.35,1)';
	// a layer of its own while it moves (smooth frames), dropped at rest so zoomed text is drawn sharp again
	b.style.willChange = 'transform';
	clearTimeout(window.__tsZoomRest); window.__tsZoomRest = setTimeout(() => { b.style.willChange = ''; }, 1000);
	const follow = (to) => {  // the drawn pointer sits outside the body: move it with the page, on the same curve
		const p = document.getElementById('ts-pointer');
		if (!p) return;
		const [x, y] = to(un(+p.dataset.x, +p.dataset.y));
		Object.assign(p.dataset, {x, y});
		p.style.transition = b.style.transition;
		p.style.transform = `translate(${x}px, ${y}px)`;
	};
	const reset = () => {
		document.documentElement.style.overflow = '';
		if (!d.tsZoom) return false;
		b.style.transform = '';
		delete d.tsZoom; delete d.tsZx; delete d.tsZy;
		follow((u) => u);
		return true;
	};
	// a sticky or fixed bar (the form's header with Save / Actions) stops sticking inside a scaled page: show it unzoomed
	const pinned = (e) => { for (; e && e !== b; e = e.parentElement) if (/sticky|fixed/.test(getComputedStyle(e).position)) return true; return false; };
	if (!els.length || document.querySelector('.modal.show') || els.some((e) => e.closest('.modal') || pinned(e))) return reset();
	let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
	for (const e of els.slice(0, 50)) {
		const r = e.getBoundingClientRect();
		if (!r.width && !r.height) continue;
		const [a, c] = un(r.left, r.top), [g, h] = un(r.right, r.bottom);
		x1 = Math.min(x1, a); y1 = Math.min(y1, c); x2 = Math.max(x2, g); y2 = Math.max(y2, h);
	}
	if (x1 === Infinity) return reset();
	const s = Math.min(max, 0.7 * W / Math.max(x2 - x1, 1), 0.55 * H / Math.max(y2 - y1, 1));
	if (s < 1.15) return reset();  // it already fills the screen
	const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);  // never show beyond the page's edges
	const cx = clamp((x1 + x2) / 2, W / (2 * s), W - W / (2 * s)), cy = clamp((y1 + y2) / 2, H / (2 * s), H - H / (2 * s));
	if (d.tsZoom && Math.abs(s - s0) < 0.05 && Math.hypot(cx - cx0, cy - cy0) < 8) {  // already there
		document.documentElement.style.overflow = 'clip';
		return false;
	}
	const br = b.getBoundingClientRect(), [bx, by] = un(br.left, br.top);
	b.style.transform = `translate(${W / 2 - bx - s * (cx - bx)}px, ${H / 2 - by - s * (cy - by)}px) scale(${s})`;
	Object.assign(d, {tsZoom: s, tsZx: cx, tsZy: cy});
	// a scaled page is larger than the window: while it is zoomed on a centred target, nothing may scroll it
	// (Playwright scrolls before a click), or the page would jump away from the drawn pointer
	document.documentElement.style.overflow = 'clip';
	follow((u) => [W / 2 + s * (u[0] - cx), H / 2 + s * (u[1] - cy)]);
	return true;
}"""
ZOOM_MAX, ZOOM_MS = 1.8, 950
DEMO_OVERVIEW_MS, DEMO_TYPE_DELAY_MS = 900, 60  # how long a new page is shown whole; per typed key
POINTED = {"click", "dblclick", "check", "uncheck", "select", "hover", "fill", "type", "upload"}  # the pointer goes there
# Demo mode points at what a Frappe step works on: the field it fills, the button or menu it presses.
FRAPPE_TARGETS = {"save": ".page-head:visible .primary-action", "workflow": '.page-head:visible button:has-text("Actions")',
	"create_from": '.page-head:visible button:has-text("Create")'}


def _frappe_target(page, action, key):
	"""The element a Frappe step acts on, for the pointer and zoom; None when there is nothing to show."""
	if action in FRAPPE_TARGETS:
		return page.locator(FRAPPE_TARGETS[action])
	if action == "set_field":
		m = ROW_FIELD_RE.match(key or "")
		try:  # marks the control (a table row's field: the table) and opens its tab, as the step itself would
			if page.evaluate(FIND_FIELD_JS, [m.group(1) if m else key, None]):
				return page.locator("[data-ts-target]")
		except Exception:
			pass
	return None


BACKSTAGE = {"store_url", "store_text", "store_value", "store_record", "wait", "press", "wait_for"}  # bookkeeping a viewer needn't read
CLICKED = {"click", "dblclick", "check", "uncheck", "select"}


def _present(page, title, line, note, target=None, result="", tone="", every=False, pointer=None, click=False,
		demo=False, circle=False, bare=False):
	"""Draw the caption (again after a navigation), the step's result, and outline the step's element(s), zooming
	in on them (or back out when there is no target). With pointer ([x, y], updated in place) move the drawn
	pointer to the element: a click marks where it lands, in demo mode a check rings what it looked at. Demo mode
	also keeps the pointer on screen and shows a page whole before zooming into it. Never fails the step."""
	try:
		# with something to show, the result comes once the view and the pointer are on it, as a presenter would say it
		page.evaluate(CAPTION_JS, [title, line, note, "" if target is not None else result, tone, bare])
		if target is None:  # nothing to point at: ease back to the whole page
			if page.evaluate(f"(m) => ({ZOOM_JS})([], m)", ZOOM_MAX):
				page.wait_for_timeout(ZOOM_MS)
		else:
			if demo and page.evaluate(FRESH_PAGE_JS):  # a new page: the whole of it first, then what matters
				if page.evaluate(f"(m) => ({ZOOM_JS})([], m)", ZOOM_MAX):
					page.wait_for_timeout(ZOOM_MS)
				page.wait_for_timeout(DEMO_OVERVIEW_MS)
			target.first.evaluate(OUTLINE_JS, timeout=1500)
			if every:
				target.evaluate_all(OUTLINE_ALL_JS)
			moved = target.evaluate_all(ZOOM_JS, ZOOM_MAX) if every else target.first.evaluate(f"(e, m) => ({ZOOM_JS})([e], m)", ZOOM_MAX, timeout=1500)
			if moved:
				page.wait_for_timeout(ZOOM_MS)  # the pointer measures where the element ends up
			if pointer is not None:
				mode = "click" if click else ("circle" if circle else "")
				x, y, ms = target.first.evaluate(POINTER_JS, [mode, pointer], timeout=1500)
				pointer[:] = [x, y]
				page.wait_for_timeout(ms + (450 if click else 200))  # let the viewer see where it goes before it acts
			if result:
				page.evaluate(CAPTION_JS, [title, line, note, result, tone, bare])
	except Exception:
		pass
	if demo:
		try:
			pointer[:] = page.evaluate(PARK_JS, pointer)
		except Exception:
			pass


def _observed(target, action):
	"""What a check saw, in words for the caption: the count, the text or the value. Empty if unreadable."""
	try:
		if action == "assert_count":
			n = target.count()
			return f"Found {n} matching element{'' if n == 1 else 's'}"
		if action == "assert_value":
			return f'Value is "{target.first.input_value(timeout=1500)[:120]}"'
		if action in ("assert_text", "assert_visible", "store_text", "expect_status"):
			text = " ".join(target.first.inner_text(timeout=1500).split())
			return f'Shows "{text[:120]}"' if text else "Shown on screen"
	except Exception:
		pass
	return ""


def _failure_words(msg):
	"""The first line of an error plus its 'Actual value' line: what a viewer needs, without the call log."""
	lines = [x.strip() for x in msg.splitlines() if x.strip()]
	actual = next((x for x in lines if x.lower().startswith(("actual value", "received", "on screen"))), "")
	return " · ".join(dict.fromkeys(x for x in (lines[0] if lines else "", actual) if x))[:300]


RECORD_RE = re.compile(r"^\s*([^.\[\]]+?)\s*\.\s*(\w+)\s*(?:\[(.*)\])?\s*$")
RECORD_FILTER_RE = re.compile(r"^\s*(\w+)\s*(>=|<=|!=|=|>|<|\s(?:not like|like|not in|in)\s)\s*(.*?)\s*$", re.I)


def record_query(sel):
	"""'Bin.item_code[warehouse=Stores, actual_qty>0, item_code like ITEM-0%]' -> doctype, field, filters.
	Filters are split at commas; an `in` list is split at |."""
	m = RECORD_RE.match(sel or "")
	if not m:
		raise StepError(f"store_record needs Doctype.field[filter, ...], e.g. Bin.item_code[actual_qty>0], not '{sel}'")
	filters = []
	for part in filter(str.strip, (m.group(3) or "").split(",")):
		f = RECORD_FILTER_RE.match(part)
		if not f:
			raise StepError(f"Cannot read the filter '{part.strip()}': use field=value, field>0, or field like A%")
		op = f.group(2).strip().lower()
		filters.append([f.group(1), op, f.group(3).split("|") if op.endswith("in") else f.group(3)])
	return m.group(1).strip(), m.group(2), filters


def _read_record(page, base_url, sel, timeout):
	"""One field of the oldest record that matches, read through the run's own session (its user's permissions)."""
	doctype, field, filters = record_query(sel)
	r = page.request.get(resolve_url(base_url, "/api/method/frappe.client.get_list"), timeout=timeout, params={
		"doctype": doctype, "fields": json.dumps([field]), "filters": json.dumps(filters),
		"order_by": "creation asc", "limit_page_length": 1})
	if not r.ok:
		try:
			msg = json.loads(json.loads(r.json().get("_server_messages") or "[]")[0])["message"]
		except Exception:
			msg = r.status_text
		raise StepError(f"Could not read {doctype}: {re.sub('<[^>]+>', '', str(msg))}")
	rows = r.json().get("message") or []
	if not rows:
		raise StepError(f"No {doctype} matches {sel}")
	return _plain(rows[0].get(field))


def _note_created(resp, created):
	"""Remember a document the page saved for the first time (Frappe's savedocs with a new, __islocal doc)."""
	try:
		if "frappe.desk.form.save.savedocs" not in resp.url or not resp.ok:
			return
		raw = resp.request.post_data or ""
		try:
			doc = json.loads(raw)["doc"]
		except ValueError:
			doc = parse_qs(raw).get("doc", ["{}"])[0]
		if not json.loads(doc if isinstance(doc, str) else json.dumps(doc)).get("__islocal"):
			return
		out = resp.json()["docs"][0]
		if [out["doctype"], out["name"]] not in created:
			created.append([out["doctype"], out["name"]])
	except Exception:
		pass  # never let bookkeeping break a step


def _clean_up(page, base_url, created, timeout):
	"""Cancel (when submitted) and delete what the run created, newest first, through the run's own session.
	Returns what is left, each with the site's reason: links from documents the site made itself (ledger
	entries, a warranty) or a user who may not cancel or delete."""
	try:
		token = page.evaluate("() => window.frappe?.csrf_token || window.csrf_token || ''")
	except Exception:
		token = ""
	if not token or token == "None":
		m = re.search(r"csrf_token\s*=\s*['\"]([^'\"]+)", page.request.get(resolve_url(base_url, "/desk"), timeout=timeout).text())
		token = m.group(1) if m else ""
	def api(method):
		return resolve_url(base_url, f"/api/method/{method}")

	def why(r):
		try:
			body = r.json()
			msgs = [json.loads(m).get("message", "") for m in json.loads(body.get("_server_messages") or "[]")]
			return re.sub(r"<[^>]+>", "", " ".join(msgs) or str(body.get("exception") or r.status_text))[:200]
		except Exception:
			return r.status_text

	left = []
	for doctype, name in reversed(created):
		head = {"X-Frappe-CSRF-Token": token}
		r = page.request.get(api("frappe.client.get_value"), timeout=timeout,
			params={"doctype": doctype, "filters": json.dumps({"name": name}), "fieldname": "docstatus"})
		if r.ok and not (r.json().get("message") or {}):
			continue  # already gone (deleted with its parent, or by a later step)
		if r.ok and (r.json().get("message") or {}).get("docstatus") == 1:
			r = page.request.post(api("frappe.client.cancel"), timeout=timeout, headers=head, form={"doctype": doctype, "name": name})
			if not r.ok:
				left.append(f"{doctype} {name}: could not cancel: {why(r)}")
				continue
		r = page.request.post(api("frappe.client.delete"), timeout=timeout, headers=head, form={"doctype": doctype, "name": name})
		if not r.ok:
			left.append(f"{doctype} {name}: {why(r)}")
	return left


def _signed_in(page, target):
	"""A page that sent the browser to the login screen fails the step at once, not after its timeout."""
	if urlparse(page.url).path.rstrip("/") == "/login" and "/login" not in (target or ""):
		raise StepError("Not signed in: the site sent the browser to its login page. Add a login step, "
			"or a Run As user in the test's settings.")


def run_case(steps, variables, secrets, settings, on_step, live=None):
	"""Run flattened steps in a fresh browser context.

	settings keys: browser, headless, base_url, default_timeout_ms, viewport_width,
	viewport_height, record_trace, screenshot_each_step, read_only (block writes from the browser),
	session ({"user", "sid"}: start signed in as that user; login steps are then skipped),
	keep_going (do not stop at a failure), record_video, login_session (fn(user, password) -> sid: log in
	without typing the password in the browser), presentation_mode (slow, captioned, for a watched video;
	caption_title heads the caption).
	on_step(result: dict, screenshot: bytes | None) is called after every step; a passing step on an element
	carries result["fingerprint"], and a healed one result["healed"] (the selector that worked).
	live(event, step_no, page) is called with "before"/"after" around each step and "done" at the end;
	it may block (debugger pause) and may return "stop" to skip the remaining steps.
	Returns (status, error_text, trace_bytes | None, video_bytes | None); video when settings["record_video"].
	"""
	from playwright.sync_api import sync_playwright

	status, error, trace, video = "Passed", "", None, None
	with sync_playwright() as pw:
		demo = bool(settings.get("demo_mode"))  # presentation, played like a person presenting it
		last_caption = None
		bare = bool(settings.get("hide_captions"))
		present = demo or bool(settings.get("presentation_mode"))
		browser = getattr(pw, settings.get("browser") or "chromium").launch(
			headless=bool(settings.get("headless", 1)), slow_mo=PRESENT_SLOW_MO_MS if present else 0)
		total = len(steps)
		size = {"width": settings.get("viewport_width") or 1280, "height": settings.get("viewport_height") or 720}
		video_dir = tempfile.mkdtemp(prefix="ts-video-") if settings.get("record_video") else None
		ctx = browser.new_context(viewport=size, **({"record_video_dir": video_dir, "record_video_size": size} if video_dir else {}))
		tracing = settings.get("record_trace")
		if tracing:
			# with a video, the trace's own screen recording only doubles it (and it is most of a trace's size)
			ctx.tracing.start(screenshots=not video_dir, snapshots=True)
		blocked = []
		if settings.get("read_only"):

			allow = {a.strip() for a in (settings.get("read_only_allow") or "").splitlines() if a.strip()}

			def guard(route):
				name = blocked_call(route.request.method, route.request.url, allow)
				if name is None:
					return route.continue_()
				if name not in QUIET_CALLS:
					blocked.append(name)
				return route.abort("blockedbyclient")

			ctx.route("**/api/**", guard)
		session = settings.get("session")
		if session:
			ctx.add_cookies([{"name": "sid", "value": session["sid"], "url": resolve_url(settings.get("base_url"), "/")}])
		page = ctx.new_page()
		created = []  # [doctype, name] of new documents the run saved, for clean_up
		if settings.get("clean_up") and not settings.get("read_only"):
			page.on("response", lambda r: _note_created(r, created))
		video_t0 = time.monotonic()  # the page's video starts with the page
		pointer = [size["width"] / 2, size["height"] / 2]  # where the drawn pointer is (presentation mode)
		stop, skip_row = False, None  # a failed data row skips the rest of that row only
		taken = {}  # If step_no -> "then" | "else"
		default_timeout = settings.get("default_timeout_ms") or 10000
		try:
			for no, step in steps:
				result = {"step_no": no, "action": step["action"], "group": step.get("_group") or ""}
				try:
					result["target"] = mask(substitute(step.get("selector"), step_scope(step, variables)), secrets)[:140]
				except StepError:
					result["target"] = step.get("selector") or ""
				if step["action"] != "login":  # login's value is the password
					try:
						result["value"] = mask(substitute(step.get("value"), step_scope(step, variables)), secrets)[:140]
					except StepError:
						result["value"] = step.get("value") or ""
				shown_target = result["target"]  # captions build their own sentence; the If's report sentence would repeat
				if step["action"] == "if" and step.get("check"):  # the report shows the condition, not an empty selector
					try:
						scope = step_scope(step, variables)
						result["target"] = mask(vocab.sentence({"action": step["check"], "selector": substitute(step.get("selector"), scope),
							"value": substitute(step.get("value"), scope)}), secrets)[:140]
					except StepError:
						result["target"] = vocab.sentence({"action": step["check"], "selector": step.get("selector"), "value": step.get("value")})[:140]
				if any(taken.get(n) != side for n, side in step.get("_branches") or ()):  # the If went the other way
					on_step({**result, "status": "Skipped", "duration_ms": 0}, None)
					continue
				if not stop and live and live("before", no, page) == "stop":
					stop = True
				if stop or (skip_row is not None and step.get("_row_no") == skip_row):
					on_step({**result, "status": "Skipped", "duration_ms": 0}, None)
					continue
				if session and step["action"] in ("login", "logout"):
					on_step({**result, "status": "Skipped", "duration_ms": 0, "error": f"Running as {session['user']}"}, None)
					continue
				t0, shot = time.monotonic(), None
				if video_dir:
					result["video_at_ms"] = int((t0 - video_t0) * 1000)  # where this step starts in the video
				timeout = step_timeout(step, default_timeout)
				if present:
					try:  # a note may use {{variables}} and snippet inputs: "The {{approver}} approves the {{what}}"
						note = mask(substitute(step.get("note"), step_scope(step, variables)), secrets) if step.get("note") else ""
					except StepError:
						note = step.get("note") or ""
					step = {**step, "note": note}
					shown_step = {**step, "selector": shown_target, "value": result.get("value", "")}
					caption = (settings.get("caption_title") or "", f"Step {no} of {total}: {vocab.sentence(shown_step)}",
						step.get("note") or "")
					if demo and step.get("note"):  # an audience reads the plain words, not the selector
						caption = (caption[0], f"Step {no} of {total}: {step['note']}", "")
					elif step["action"] in BACKSTAGE and not step.get("note") and last_caption:  # nothing to show: keep the story going
						caption = last_caption
					last_caption = caption
					if step["action"] == "wait" and step.get("note"):  # a held screen: the note is the whole message
						caption = (caption[0], step["note"], "")
					shown = page.locator(result["target"]) if step["action"] in OUTLINED else (
						_frappe_target(page, step["action"], result["target"]) if demo else None)
					_present(page, *caption, shown, pointer=pointer if step["action"] in POINTED or shown is not None else None,
						click=step["action"] in CLICKED or step["action"] in FRAPPE_TARGETS, demo=demo, bare=bare)
				try:
					fp = _fingerprint(page, step, variables, timeout)
					if fp is False:  # already waited the full timeout; don't wait again in run_step
						raise StepError(f"Timed out after {timeout / 1000:.0f}s waiting for {result['target']}")
					answer = run_step(page, {**step, "_typed_ms": DEMO_TYPE_DELAY_MS} if demo and step["action"] == "fill" else step,
						variables, settings.get("base_url"), default_timeout, settings.get("login_session"), settings.get("upload_dir"))
					if step["action"].startswith("store_"):
						name = _var_name(substitute(step.get("value"), step_scope(step, variables)))
						if name.startswith("secret_") and variables.get(name):  # read a secret off the page: mask it from here on
							secrets.append(str(variables[name]))
					if step["action"] == "if":
						taken[no] = "then" if answer else "else"
						ran = step.get("snippet") if answer else step.get("else_snippet")
						result["value"] = f"{'Yes' if answer else 'No'}: " + (f"run {ran}" if ran else "nothing to run")
					if present:  # a navigation wipes the caption; draw it again with what the step saw, then let the viewer read it
						checked = page.locator(result["target"]) if step["action"] in ASSERT_OUTLINED else None
						if step["action"] == "expect_status":  # the pill that matched
							checked = page.locator(STATUS).filter(has_text=result.get("value") or result["target"])
						seen = _observed(checked, step["action"]) if checked is not None else ""
						if step["action"] in VALUE_ACTIONS:
							checked, seen = value_target(page, result["target"])
						if step["action"] == "if":
							checked, seen = None, result["value"]
						if step["action"] in CLICKED and checked is None:
							page.wait_for_timeout(600)  # the click ring finishes where it landed before the page zooms out
						_present(page, *caption, checked, "✓ Passed" + (f": {seen}" if seen else ""), "pass", every=True,
							pointer=pointer if demo and step["action"] not in POINTED else None, demo=demo, circle=True, bare=bare)
						page.wait_for_timeout(PRESENT_PAUSE_MS)
					result["status"] = "Passed"
					if fp:
						result["fingerprint"] = fp
					took = time.monotonic() - t0
					if step.get("known_issue"):
						result["error"] = "Known failure no longer happens: clear Known Failure on this step"
					elif step["action"] not in ("wait", "if") and took > 0.7 * timeout / 1000:
						result["error"] = f"Slow: took {took:.1f}s of its {timeout / 1000:.0f}s timeout"
					if step["action"] == "if" and step.get("expect") and not result["value"].startswith(step["expect"]):
						result.update(status="Known Issue", error=f"Expected {step['expect']}: this time the answer was the other one")
						if status == "Passed":
							status = "Known Issue"
					if settings.get("screenshot_each_step") or step["action"] == "screenshot":
						shot = page.screenshot()
				except Exception as e:
					healed = _heal(page, step, variables, settings.get("base_url"), default_timeout)
					msg = str(e).split("Call log:")[0].strip()
					shown = screen_message(page)
					if shown and shown not in msg:
						msg += f"\nOn screen: {shown}"
					msg = mask(msg, secrets)
					known = (step.get("known_issue") or "").strip()
					if present and not healed:  # show the viewer what went wrong, on the screen it went wrong on
						is_known = bool(known and known in msg)
						checked = page.locator(result["target"]) if step["action"] in ASSERT_OUTLINED else None
						if step["action"] == "expect_status":
							checked = page.locator(STATUS)
						seen = _observed(checked, step["action"]) if checked is not None else ""
						if step["action"] in VALUE_ACTIONS:
							checked, seen = value_target(page, result["target"])
						words = ("⚠ Known issue: " if is_known else "✗ Failed: ") + _failure_words(msg)
						_present(page, *caption, checked, words + (f"\n{seen}" if seen and seen not in words else ""),
							"known" if is_known else "fail", every=True, pointer=pointer if demo else None, demo=demo,
							circle=checked is not None, bare=bare)
						page.wait_for_timeout(PRESENT_PAUSE_MS)
					shot = _safe_screenshot(page)
					if healed:
						result.update(status="Passed", healed=healed, error=f"Healed: '{result['target']}' was not found; "
							f"used {healed} instead. Update the step's selector.")
						shot = None
					elif known and known in msg:  # the expected failure: record it, keep going
						result.update(status="Known Issue", error=msg[:1000])
						if status == "Passed":
							status = "Known Issue"
					else:
						result.update(status="Failed", error=msg[:1000])
						status = "Failed"
						error = error or f"Step {no} ({step['action']}): {msg}"
						if not (step.get("continue_on_failure") or settings.get("keep_going")):
							if step.get("_row_no") is not None:
								skip_row = step["_row_no"]
							else:
								stop = True
				result["duration_ms"] = int((time.monotonic() - t0) * 1000)
				if blocked:
					note = "Blocked (read-only run): " + ", ".join(dict.fromkeys(blocked))
					result["error"] = f"{result['error']}\n{note}" if result.get("error") else note
					blocked.clear()
				on_step(result, shot)
				if live:
					live("after", no, page)
			if created:
				t0 = time.monotonic()
				left = _clean_up(page, settings.get("base_url"), created, default_timeout)
				on_step({"step_no": str(total + 1), "action": "clean_up", "group": "", "status": "Passed",
					"target": f"{len(created) - len(left)} of {len(created)} documents",
					"error": ("Left on the site:\n" + "\n".join(left)) if left else None,
					"duration_ms": int((time.monotonic() - t0) * 1000)}, None)
			if live:
				live("done", None, page)
		finally:
			if tracing:
				fd, path = tempfile.mkstemp(suffix=".zip")
				os.close(fd)
				try:
					ctx.tracing.stop(path=path)
					with open(path, "rb") as fh:
						trace = fh.read()
				finally:
					os.unlink(path)
			if video_dir:
				try:
					ctx.close()  # the video file is complete only once its context closes
					clips = sorted((os.path.join(video_dir, f) for f in os.listdir(video_dir) if f.endswith(".webm")),
						key=os.path.getsize, reverse=True)
					if clips:  # one per page; the main page's is the longest
						with open(clips[0], "rb") as fh:
							video = fh.read()
				finally:
					shutil.rmtree(video_dir, ignore_errors=True)
			browser.close()
	return status, error, trace, video


def _safe_screenshot(page):
	try:
		return page.screenshot()
	except Exception:
		return None


# ---------- Export to Playwright TypeScript ----------

_TS = {
	"goto": "await page.goto({u});",
	"click": "await page.locator({s}).click();",
	"dblclick": "await page.locator({s}).dblclick();",
	"fill": "await page.locator({s}).fill({v});",
	"type": "await page.locator({s}).pressSequentially({v});",
	"select": "await page.locator({s}).selectOption({v});",
	"check": "await page.locator({s}).check();",
	"uncheck": "await page.locator({s}).uncheck();",
	"hover": "await page.locator({s}).hover();",
	"upload": "await page.locator({s}).setInputFiles({v});",
	"wait": "await page.waitForTimeout({n});",
	"wait_for": "await page.locator({s}).first().waitFor();",
	"assert_visible": "await expect(page.locator({s}).first()).toBeVisible();",
	"assert_hidden": "await expect(page.locator({s}).first()).toBeHidden();",
	"assert_text": "await expect(page.locator({s}).first()).toContainText({v});",
	"assert_value": "await expect(page.locator({s}).first()).toHaveValue({v});",
	"assert_count": "await expect(page.locator({s})).toHaveCount({n});",
	"assert_url": "await expect(page).toHaveURL(new RegExp(escapeRe({t})));",
	"assert_title": "await expect(page).toHaveTitle(new RegExp(escapeRe({t})));",
	"screenshot": "await page.screenshot({{ path: 'step-{no}.png' }});",
	"store_url": "vars[{vn}] = page.url();",
	"store_text": "vars[{vn}] = ((await page.locator({s}).first().inputValue().catch(() => null)) ?? (await page.locator({s}).first().innerText())).trim();",
}


def _ts_str(text):
	"""JS template literal; {{var}} becomes ${vars["var"]}."""
	esc = str(text or "").replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")
	return "`" + VAR_RE.sub(lambda m: "${vars[" + json.dumps(m.group(1)) + "]}", esc) + "`"


def to_playwright_ts(title, steps, variables, secret_keys, base_url):
	"""steps: flattened [(no, step)]. Secret values are read from process.env, never inlined."""
	var_lines = [f"  {json.dumps(k)}: {json.dumps(v)}," for k, v in variables.items() if k not in secret_keys]
	var_lines += [f"  {json.dumps(k)}: process.env[{json.dumps(k)}] ?? ''," for k in secret_keys]
	lines = ["import { test, expect } from '@playwright/test';", ""]
	if base_url:
		lines += [f"test.use({{ baseURL: {json.dumps(base_url)} }});", ""]
	lines += [
		"const vars: Record<string, string> = {", *var_lines, "};",
		"const escapeRe = (s: string) => s.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&');",
		"",
		f"test({json.dumps(title)}, async ({{ page }}) => {{",
	]
	for no, st in steps:
		a, sel, val = st["action"], st.get("selector"), st.get("value")
		if a == "press":
			line = (
				f"await page.locator({_ts_str(sel)}).press({_ts_str(val)});"
				if sel
				else f"await page.keyboard.press({_ts_str(val)});"
			)
		else:
			url = sel or val or ""
			if base_url and not re.match(r"^\w+://", url):
				url = url.lstrip("/")  # Playwright resolves "/x" to the origin; engine resolves it under base_url
			line = _TS.get(a, f"// unsupported action: {a}").format(
				s=_ts_str(sel), v=_ts_str(val), u=_ts_str(url), t=_ts_str(val or sel),
				n=int(val) if str(val or "").strip().isdigit() else 1000, no=no.replace(".", "_"),
				vn=json.dumps(str(val or "").strip().strip("{}").strip()),
			)
		note = f"  // {st['note']}" if st.get("note") else ""
		lines.append(f"  {line}{note}  // step {no}")
	lines.append("});")
	return "\n".join(lines) + "\n"
