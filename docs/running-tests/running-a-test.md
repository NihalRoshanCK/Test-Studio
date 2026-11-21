---
title: Running a Test
order: 1
---

## Ways to run

| How | Where |
|---|---|
| One test | **Run** in the test editor |
| A suite | Run the suite from the Tests page |
| Again, the same way | **Run again** on a run report |
| On a schedule | The suite's **Run Automatically** setting. See [Suites, schedules and pipelines](../running-tests/suites-schedules-and-pipelines.md). |
| In stages | A [pipeline](../running-tests/suites-schedules-and-pipelines.md) |
| From an AI agent | The [MCP server](../ai-agents/mcp-server.md) |

Runs are queued as background jobs and start when a worker is free. Runs started outside the queue (debugging, agents) each start a browser at once, up to **Settings → Most Runs at Once** (3 by default).

![Runs](../images/runs.png)
*The Runs page: results at the top, every run below.*

## The life of a run

```mermaid
stateDiagram-v2
    [*] --> Queued: Run
    Queued --> Running: a worker picks it up
    Running --> Passed: every step passed
    Running --> KnownIssue: only known failures
    Running --> Failed: a step failed
    Running --> Error: could not run
    KnownIssue: Known Issue
    Passed --> [*]
    KnownIssue --> [*]
    Failed --> [*]
    Error --> [*]
```

## The run report

Open any run from **/studio → Runs**. It shows:

- the result (Passed, Known Issue, Failed, Error) and how long it took;
- every step as a sentence, with its result, time and error;
- *"On screen: …"*: the message Frappe showed when a step failed;
- a screenshot on failure, or after every step if the suite asks for it;
- the **video**, with a mark per step under the player. Click a step or a mark to jump there; the step list follows the video as it plays;
- each step's time over the last runs, and a *slow* flag for steps that used more than 70 % of their timeout;
- a **trace** download (System Managers only), to open with `npx playwright show-trace` or at trace.playwright.dev.

When a run failed, the header says when the test last passed or that this is a new failure, and offers the next step:
**Fix step N** opens the editor on the failing step, and **Mark as known issue** copies the error into that step's
**Known Failure** field (see [Known issues](../building-tests/known-issues-keep-going-and-healing.md)). A passed run
without screenshots lists its slowest steps.

![A run report](../images/run-passed.png)
*A run report. Click a step to see its screenshot; *Video* opens the player.*

Runs with a video show a *video* tag in the Runs list.

## Browsers and screen size

Each suite picks **Chromium**, **Firefox** or **WebKit**, headless or not, and a viewport (**Viewport Width** × **Viewport Height**). A `viewport` step changes the size during a run, for example `390x844` to show a page at phone width.
