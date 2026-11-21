---
title: Steps and Actions
order: 1
---

A test is a list of **steps**. Each step has:

| Field | Meaning |
|---|---|
| **Action** | What to do, for example `set_field`, `click` or `expect_status`. |
| **Selector / URL** | What to act on: a field label, a Playwright selector, a URL or a path, depending on the action. |
| **Value** | What to type, choose or expect. |
| **Note** | Optional. Shown as the caption in presentation and demo videos. May use `{{variables}}`. |

The step list shows each step as a sentence (*Set Customer to {{customer}}*, *Check "Pending Approval" is on screen*), so a test reads like a description of what a person would do.

![Steps in the editor](../images/editor.png)
*Steps as sentences in the editor. Values in purple come from variables.*

Press <kbd>/</kbd> or **Add step** to pick an action: type to search, or take one from **Most used**. <kbd>↑</kbd> <kbd>↓</kbd>
move between steps, <kbd>Alt</kbd>+<kbd>↑</kbd> <kbd>↓</kbd> reorder them, <kbd>Ctrl</kbd>+<kbd>D</kbd> duplicates one and
<kbd>Del</kbd> deletes it. A deleted step comes back with **Undo** in the message that appears, or <kbd>Ctrl</kbd>+<kbd>Z</kbd>.

## Two kinds of actions

**Frappe actions** know the Desk: forms, fields, workflows and statuses. Prefer them, because they keep working when the layout changes.

- `login`, `logout`, `new_doc`, `set_field`, `save`, `workflow`, `expect_status`, `create_from`
- `store_value`, `expect_value`, `store_record` (values read from Frappe's own data)

**Browser actions** work on any page with a [Playwright selector](https://playwright.dev/docs/locators):

- `goto`, `click`, `fill`, `press`, `select`, `check`, `uncheck`, `hover`, `wait`, `wait_for`, `viewport`, `screenshot`
- Checks: `assert_text`, `assert_visible`, `assert_hidden`, `assert_value`, `assert_count`, `assert_url`, `assert_title`

**Flow** actions: `run_snippet`, `if`, `store_url`, `store_text`.

Every action, with its inputs, is listed in the [Action reference](../reference/action-reference.md).

## Advanced options for a step

| Option | Effect |
|---|---|
| **Timeout (ms)** | This step's own time limit, instead of the suite's. |
| **Continue on Failure** | Keep going after this step fails. See [Known issues, keep going and healing](../building-tests/known-issues-keep-going-and-healing.md). |
| **Known Failure** | The failure text this step is known to fail with. The run turns amber instead of red. |

## Timeouts

Each suite has a **Default Timeout (ms)**. Steps that open a page (`goto`, `login`, `logout`, `new_doc`) always get at least 30 seconds, because a cold or busy server is not a test failure. Clicks and checks keep the suite's shorter limit, so a wrong check still fails fast. A step that uses more than 70 % of its time is flagged as **slow** in the report.
