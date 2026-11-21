---
title: Introduction
order: 1
---

**Test Studio** is a test lab that lives inside your Frappe site. You write browser tests from plain steps such as *set a field*, *run a workflow action* and *the status should be…*, and Test Studio runs them in a real browser (Chromium, Firefox or WebKit) with Playwright.

```
 Log in as {{manager_user}}
 New Sales Invoice
 Set Customer to {{customer}}
 Set items[1].item_code to {{item}}
 Save
 Workflow: Submit for Approval
 Status should be Pending Approval            ✓ passed in 9.4s · video · trace
```

When something breaks you get the failing step in words, Frappe's own error message, a screenshot, a video of the whole run and a Playwright trace. Test Studio also checks your **data**, not only your screens, and it opens itself to **AI agents** through MCP, so an agent can write, run and fix tests too.

![The Tests page](../images/tests.png)
*Every test, its suite, its last ten runs and its result.*

## Why Test Studio

- **Frappe-aware steps.** `set_field` finds a field by its label or fieldname, opens its tab or collapsed section, and handles links, selects, dates and child table rows (`items[2].qty`). `workflow`, `save`, `expect_status` and `create_from` speak Desk, so tests survive layout changes.
- **Failures explain themselves.** The failing step, the dialog Frappe showed ("On screen: …"), a screenshot, an optional video and a trace.
- **It knows what is already broken.** Mark a step with the failure it currently has. The run turns amber (*Known Issue*), not red, and goes red again the moment the failure changes.
- **It heals itself, carefully.** When a click or an input loses its selector after a UI change, Test Studio finds the same element by what it looked like on the last passing run, carries on, and suggests the new selector. Checks are never healed.
- **It tests the data too.** *Data checks* turn any report into a guard ("this must stay empty"), run nightly, and compare two runs row by row.
- **It respects your site.** Read-only suites, cleanup after a run, and an outgoing email and SMS blocker for test copies of production data.

## How it works

```mermaid
flowchart LR
    T["Tester in /studio"] -->|builds steps| S[("Tests, snippets,<br/>suites in your site")]
    A["AI agent"] -->|MCP| S
    S -->|Run| Q["Background job<br/>(worker queue)"]
    Q --> B["Real browser<br/>(Playwright)"]
    B -->|drives| Y["Your Frappe site"]
    B --> E["Result, screenshots,<br/>video, trace"]
    E --> R["Run report"]
```

Test Studio is a Frappe app: tests, runs and results are documents in your site. A run is a background job that drives a real browser against the suite's site and keeps the evidence on the run.

## Requirements

| Needs | Version |
|---|---|
| Frappe | v16 |
| Browser engine | Playwright (Chromium, Firefox, WebKit) on the server |
| License | MIT |

Source code: [github.com/NihalRoshanCK/Test-Studio](https://github.com/NihalRoshanCK/Test-Studio)

## Where to go next

- [Installation](../getting-started/installation.md) to set it up.
- [Your first test](../getting-started/your-first-test.md) for a five-minute walkthrough.
- [Action reference](../reference/action-reference.md) for every step you can use.
