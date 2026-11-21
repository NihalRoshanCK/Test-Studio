---
title: If, Then, Else
order: 7
---

An **If** step runs a check that does **not** fail the test. When the check passes, the *Then* snippet runs; otherwise the *Else* snippet runs (optional).

| Field | Meaning |
|---|---|
| **Check** | One of `assert_visible`, `assert_hidden`, `assert_text`, `assert_value`, `assert_count`, `assert_url`, `assert_title`, `expect_value`, `expect_status`. |
| **Selector / Value** | As for that check. |
| **Snippet** | *Then*: runs when the check passes. |
| **Else Snippet** | *Else*: runs when it does not. Optional. |
| **Expect** | *Usual answer* (Yes or No), optional. The other answer marks the step as a Known Issue, so a branch that should be rare does not pass unnoticed. |

The check waits up to **3 seconds** unless the step has its own timeout.

```mermaid
flowchart TD
    I{"If check passes?<br/>(waits up to 3 s)"} -->|Yes| T["Run the Then snippet"]
    I -->|No| E["Run the Else snippet<br/>(or nothing)"]
    T --> N["Next step"]
    E --> N
    I -.->|"answer is not the usual one"| K["Step marked Known Issue"]
```

## Example

Approve the order only if it is waiting for approval:

```
if   expect_status   Pending Approval   then: Approve the order   else: (nothing)
```

## In the report

Both branches show under the If step. The side not taken is shown as *Skipped*, and the step's value says which way it went, for example *Yes: run Approve the order* or *No: nothing to run*. Presentation and demo videos say it too.

![An If step in a run report](../images/run-if.png)
*The If step went *Yes*, so its Then snippet *Mark as high priority* ran as steps 6.1 to 6.3.*

If steps can sit inside a branch's snippet, so you can nest decisions.
