---
title: Frappe Steps
order: 2
---

These actions understand Frappe's Desk. They find fields by label, wait for the form's own requests, and read Frappe's messages.

## login and logout

| Selector | Value |
|---|---|
| user (email or username) | password |

```
login   {{user}}   {{password}}
```

The password is checked **on the server** and the browser is given a session, so the password is never typed into the page and never appears in a trace or video. Use a [secret variable](../building-tests/variables-and-secrets.md) for it.

## new_doc

Opens a new, empty form. **Value**: the doctype, for example `Sales Order`.

## set_field

Fills a field by its **label** or **fieldname**.

| Selector | Example value |
|---|---|
| `Customer` | `{{customer}}` |
| `delivery_date` | `{{today}}` |
| `items[1].item_code` | `{{item}}` |
| `items[2].qty` | `5` |

`set_field` opens the field's tab or collapsed section, handles Link, Select, Date and Check fields, adds child table rows as needed, and waits for the form's own requests (an item's name, UOM and rates) before the next step.

## save

Saves the form. If Frappe shows a red or orange message, the step fails **with that message**. A blue or green notice is closed and the run goes on. A "Are you sure?" confirmation during save is accepted.

## workflow

Runs a workflow action from the **Actions** menu. **Value**: the action, for example `Approve`. If the action opens a dialog, its main button is pressed.

## expect_status

Checks the status next to the title: the workflow state (for example *Pending Approval*) or the document status (for example *Draft*). **Value**: the expected status.

## create_from

Uses the form's **Create** menu, for example a Sales Invoice from a Sales Order. **Value**: the target doctype.

## Signed out?

If a step lands on the login page, it fails at once with *Not signed in* instead of waiting out its timeout.
