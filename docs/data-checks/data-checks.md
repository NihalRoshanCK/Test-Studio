---
title: Data Checks
order: 1
---

A **data check** guards your data, not your screens. It is any report, plus filters, plus the most rows the report may return. Data checks are for System Managers, under **/studio → Data checks**.

| Field | Meaning |
|---|---|
| **Report** | Any report on the site. |
| **Filters** | The report's filters. They may use `{{today}}`. |
| **Max Rows** | The most rows allowed. `0` means *this must stay empty*. |
| **What it guards** | A sentence for whoever reads a failure. |

Examples:

- *"Submitted invoices without a tax template"*: a report of them, **Max Rows** `0`.
- *"Stock entries with a negative valuation rate"*: **Max Rows** `0`.

![Data checks](../images/checks.png)
*Data checks: each check with its row limit, and the latest results.*

## Running

Checks run on the server, nightly or on demand. Anything a report writes while running is rolled back. Each run records the row count and the rows, and the check's **Last Status** (Passed, Failed, Error).

## Before and after

Compare two runs of the same checks to see what a change did: rows **added**, **removed** and **changed**. Rows are matched on their text columns, so a changed amount shows as *changed*, not as removed plus added.

```mermaid
flowchart LR
    A["Run the checks"] --> F["Apply the fix<br/>on the test copy"] --> B["Run the checks again"] --> C["Compare:<br/>added, removed, changed rows"]
```

This is how you rehearse a fix on a test copy: run the checks, apply the fix, run them again, and compare.
