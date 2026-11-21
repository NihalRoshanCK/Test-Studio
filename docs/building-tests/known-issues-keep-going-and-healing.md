---
title: Known Issues, Keep Going and Healing
order: 10
---

## Known issues

Some bugs are known and not fixed yet. Put the failure text a step currently fails with in its **Known Failure** field,
or click **Mark as known issue** under the failed step in the run report, which fills it in for you.

- When the step fails with that text, the step and the run are **Known Issue** (amber), not Failed, and the run goes on.
- When it fails with a **different** message, it is red again.
- When it **passes**, the step tells you to remove the mark: the bug is fixed.

```mermaid
flowchart TD
    F["Step with a Known Failure ran"] --> P{"Passed?"}
    P -->|Yes| X["Passes, and says: remove the mark, the bug is fixed"]
    P -->|No| M{"Failed with the<br/>known text?"}
    M -->|Yes| A["Known Issue (amber), the run goes on"]
    M -->|No| R["Failed (red): something new broke"]
```

![A known issue](../images/run-known.png)
*A known issue: the step is amber, the run goes on, and the screenshot shows what was found.*

## Keep going

By default a run stops at the first failure. *Keep going* runs the remaining steps, so one failure does not hide the rest. Set it:

- per step: **Continue on Failure**;
- per test or per suite: **Keep Going After a Failure**.

## Self-healing selectors

When a `click`, `fill` or similar action can no longer find its element after a UI change, Test Studio looks for the same element by what it looked like on the **last passing run**. If it finds it, the step passes and the report suggests the new selector, so you can update the test.

Checks (`assert_*`, `expect_*`) are never healed.
