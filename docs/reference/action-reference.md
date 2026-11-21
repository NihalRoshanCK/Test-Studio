---
title: Action Reference
order: 1
---

Every action a step can use. **Selector** and **Value** are the step's *Selector / URL* and *Value* fields. Any [Playwright selector](https://playwright.dev/docs/locators) works where a selector is needed.

## Frappe

| Action | What it does | Inputs |
|---|---|---|
| `login` | Log in as a user | selector = user, value = password (use {{vars}}, e.g. {{user}} / {{password}}) |
| `logout` | Log out | no inputs |
| `new_doc` | Open a new, empty form | value = doctype, e.g. Sales Order |
| `set_field` | Fill a field by its label | selector = field label or fieldname, or items[1].qty for a table row; value = value |
| `save` | Save the form; fails with Frappe's on-screen message | no inputs |
| `workflow` | Run a workflow action from the Actions menu | value = action, e.g. Approve |
| `expect_status` | Check the status/workflow state next to the title | value = expected status |
| `create_from` | Use the Create menu (e.g. Sales Invoice from a Sales Order) | value = target doctype |

## Values and data

| Action | What it does | Inputs |
|---|---|---|
| `store_value` | Remember a value from a report or form | selector = Column (first row), Column[3], Column[Key Column=Key Value]; on a form: Field or items[2].rate or items[Item Code=X].rate; value = variable name |
| `expect_value` | A report or form value must match | selector as store_value; value = expected, e.g. 12,345.67 or {{grn_rate}}; numbers compare as numbers; may start with > < >= <= != and end with ± 0.01 |
| `store_record` | Remember a value from the site's data | selector = Doctype.field[filter, ...], e.g. Bin.item_code[warehouse=Stores, actual_qty>0, item_code like WID%]: the oldest match; value = variable name |
| `store_url` | Remember the current page URL | value = variable name; use later as {{name}} |
| `store_text` | Remember an element's text / input value | selector = element; value = variable name |

## Flow

| Action | What it does | Inputs |
|---|---|---|
| `run_snippet` | Run a snippet (building block) | snippet = snippet name; inputs = {var: value} for this use only |
| `if` | If a check passes run one snippet, otherwise another | check = one of assert_visible, assert_hidden, assert_text, assert_value, assert_count, assert_url, assert_title, expect_value, expect_status; selector and value as that check; snippet = Then; else_snippet = Else (optional); expect = Yes or No (optional: the other answer is flagged); waits 3 s unless timeout_ms |

## Browser

| Action | What it does | Inputs |
|---|---|---|
| `goto` | Open a URL or path | selector = URL or /path |
| `click` | Click an element | selector = Playwright selector |
| `dblclick` | Double-click an element | selector |
| `fill` | Replace an input's text | selector, value |
| `type` | Type text key by key, without clearing the input first | selector, value |
| `press` | Press a key | value = key, optional selector |
| `select` | Choose a dropdown option | selector, value |
| `check` | Tick a checkbox | selector |
| `uncheck` | Untick a checkbox | selector |
| `hover` | Hover an element | selector |
| `upload` | Attach a file to a file input | selector = file input; value = file name in sites/<site>/private/files/test-studio-uploads/ |
| `wait` | Pause | value = milliseconds |
| `wait_for` | Wait until an element appears | selector |
| `viewport` | Change the screen size, e.g. to phone width | value = WIDTHxHEIGHT, e.g. 390x844 |
| `screenshot` | Add a screenshot to the report | no inputs |

## Checks

| Action | What it does | Inputs |
|---|---|---|
| `assert_text` | An element must contain text | selector, value |
| `assert_visible` | An element must be visible | selector |
| `assert_hidden` | An element must be hidden | selector |
| `assert_value` | An input must have a value | selector, value |
| `assert_count` | Exactly N elements must match | selector, value = N |
| `assert_url` | The URL must contain text | value |
| `assert_title` | The page title must contain text | value |
