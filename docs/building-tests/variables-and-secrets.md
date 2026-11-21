---
title: Variables and Secrets
order: 4
---

Write `{{name}}` in any selector, value or note, and it is replaced when the step runs.

## Where variables come from

Later sources override earlier ones, from left to right:

1. **Built-ins**
   - `{{today}}`: today's date in the site's date format, as date fields show it.
   - `{{unique}}`: a 7-digit number that changes on every run, for values a site wants unique (a phone number, a reference).
2. **Suite variables**: shared by every test in the suite.
3. **Test variables**: override the suite's for one test.
4. **Snippet inputs**: given by the `run_snippet` step that uses the snippet.
5. **Data row columns**: in a [data-driven test](../building-tests/data-driven-tests.md).
6. **Remembered values**: set during the run by `store_url`, `store_text`, `store_value` and `store_record`.

```mermaid
flowchart LR
    B["Built-ins<br/>today, unique"] --> S["Suite variables"] --> T["Test variables"] --> I["Snippet inputs"] --> D["Data row columns"] --> R["Remembered values"]
```

## Secrets

Give a variable a **Secret Value** instead of a Value to store it encrypted. A secret is:

- masked as `••••` in every step, error, caption and report;
- never returned to the browser by Test Studio;
- exported as `process.env[...]` when a test is exported as Playwright code.

Use `login` for passwords: it signs in on the server, so the password never reaches the page. A `fill` step that types a secret into another field is recorded in the trace like any other input.

A value you remember during a run is masked too if its variable name starts with `secret_`, for example `store_text #api-key secret_key`.

:::caution
Anyone who can edit a suite can use its secrets in its tests. Treat suite secrets as readable by everyone with the Test Studio User role.
:::
