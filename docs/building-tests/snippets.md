---
title: Snippets
order: 6
---

A **snippet** is a reusable list of steps, like a function: "Log in", "Create an approved order", "Submit and confirm". Build it once under **/studio → Snippets** and use it in any test with a `run_snippet` step.

![Snippets](../images/snippets.png)
*Snippets and the inputs each one takes.*

## Inputs

Inside a snippet, write `{{name}}` for anything that changes between uses. Give defaults in **Input Defaults** as JSON:

```json
{"approver": "approver@example.com", "action": "Approve"}
```

The `run_snippet` step that uses the snippet sets inputs for that use only:

| Field | Example |
|---|---|
| **Snippet** | `Approve the document` |
| **Value** (inputs) | `{"approver": "{{finance_user}}", "action": "Reject"}` |

An input given by the step wins over the default. A snippet's steps can also use the test's own variables.

## Nesting

A snippet can run other snippets. Test Studio refuses a cycle (a snippet that ends up running itself).

## Renaming

Renaming a snippet updates every test that uses it.

## Notes in snippets

A step's note may use inputs, so one snippet reads right in each test: *"The {{approver}} approves the {{what}}"*.

## Keep going

A `run_snippet` step marked *Continue on Failure* passes that on to the snippet's own steps.
