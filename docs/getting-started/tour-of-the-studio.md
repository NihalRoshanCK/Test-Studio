---
title: Tour of the Studio
order: 4
---

Everything lives under **/studio**.

| Page | What you do there |
|---|---|
| **Tests** | Build tests step by step, with a live browser beside you. Record clicks, set breakpoints, debug. |
| **Snippets** | Reusable blocks ("Log in", "Create an approved order") with inputs, used like functions. |
| **Runs** | Every run, with a step timeline, screenshots, a video player, a trace download, and each step's time over the last runs. |
| **Pipelines** | Suites in stages (smoke, then regression). A failing stage can stop the rest. |
| **Data checks** | Report-based guards, nightly runs, and a before/after comparison. System Manager only. |
| **Settings** | Retention of old runs, defaults for new suites, browsers and video, MCP server status. System Manager only. |

![Tests](../images/tests.png)
***Tests**: every test with its suite, recent runs and result.*

![Snippets](../images/snippets.png)
***Snippets**: reusable blocks and their inputs.*

![Runs](../images/runs.png)
***Runs**: every run, newest first, with a video tag when one was recorded.*

## The words Test Studio uses

| Term | Meaning |
|---|---|
| **Suite** | A group of tests with one site, browser, timeout, viewport, evidence settings and variables. |
| **Test** | A list of steps, with its own variables, tags, priority and optional data rows. |
| **Step** | One action: an action name, a selector and a value, plus optional advanced settings. |
| **Snippet** | A reusable list of steps with inputs, run by a `run_snippet` step. |
| **Run** | One execution of a test, with its result, step timeline and files. |
| **Pipeline** | Suites run in order, stage by stage. |
| **Data check** | A report that must return at most N rows. |

## Run results

| Result | Colour | Meaning |
|---|---|---|
| **Passed** | Green | Every step passed. |
| **Known Issue** | Amber | Only steps marked with a known failure failed, with that same failure. |
| **Failed** | Red | A step failed. |
| **Error** | Red | The run could not run (for example, a permission or setup problem). |
