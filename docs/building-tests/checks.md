---
title: Checks
order: 3
---

Checks make a test fail when the page is not what you expect. Checks are **never** self-healed: a check that passes on the wrong element would hide a real failure.

## Page checks

| Action | Selector | Value | Passes when |
|---|---|---|---|
| `assert_text` | element | text | the element contains the text |
| `assert_visible` | element | | the element is visible |
| `assert_hidden` | element | | the element is hidden or absent |
| `assert_value` | input | value | the input has the value |
| `assert_count` | elements | N | exactly N elements match |
| `assert_url` | | text | the URL contains the text |
| `assert_title` | | text | the page title contains the text |
| `expect_status` | | status | the document's status or workflow state matches |

## Values in reports and forms: expect_value

`expect_value` reads a value from **Frappe's own data** behind the page, not from the screen, so moved columns, sorting and paging do not break it.

**On a report**, name a column and a row:

| Selector | Reads |
|---|---|
| `Grand Total` | the first row's *Grand Total* |
| `Grand Total[3]` | the third row's |
| `Grand Total[Customer=ACME Ltd]` | the row whose *Customer* is *ACME Ltd* |

**On a form**, name a field or a child row:

| Selector | Reads |
|---|---|
| `Grand Total` | the form's field |
| `items[2].rate` | the second item row's rate |
| `items[Item Code=WIDGET-01].rate` | the rate on the row for that item |

**Value** is what to expect. Numbers compare as numbers at the expected number's decimals, so `$ 12,345.67` equals `12345.67`. You can also write:

| Value | Meaning |
|---|---|
| `> 0` `< 100` `>= 5` `<= 5` `!= 0` | comparisons |
| `100 ± 0.01` | within a tolerance |
| `{{grn_rate}}` | a value remembered earlier |

A field the user is not allowed to see fails the step with a clear message, instead of reading as 0.

In the recorder, **Check text** on a report cell or form field records an `expect_value` step for you.
