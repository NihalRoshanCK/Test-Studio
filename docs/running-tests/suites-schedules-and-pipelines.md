---
title: Suites, Schedules and Pipelines
order: 2
---

## Suite settings

Open a suite's ⚙, or **Suite settings** in a test's ⋯ menu.

| Setting | Effect |
|---|---|
| **Base URL** | The site the tests run against. Only a System Manager can point it at another site. |
| **Browser**, **Headless**, **Viewport Width/Height** | How the browser runs. |
| **Default Timeout (ms)** | Each step's time limit, unless the step has its own. |
| **Record Playwright Trace**, **Record Video**, **Screenshot Every Step** | The [evidence](../running-tests/videos-and-evidence.md) each run keeps. |
| **Presentation Mode**, **Demo Mode**, **Hide Caption Text** | How a recorded video looks. See [Videos and evidence](../running-tests/videos-and-evidence.md). |
| **Keep Going After a Failure** | Run every step even after one fails. |
| **Clean Up After Each Run** | Delete what each run created. See [Read-only suites and cleanup](../running-tests/read-only-suites-and-cleanup.md). |
| **Read-only**, **Also Allow** | Block every write from the browser. |
| **Variables** | Values and secrets shared by every test. |
| **Run Automatically**, **At Hour**, **On** | A schedule. |
| **Tell These Users When a Run Fails** | Failure alerts. |

## Tests: tags and priority

Each test has a **Priority** (High, Medium, Low), **Tags**, and can be switched off with **Enabled**. Pipelines can run only the tests with a tag.

## Schedules

Set **Run Automatically** to *Hourly*, *Daily* (at an hour, 0–23) or *Weekly* (on a day). The site's scheduler must be on. Scheduled runs sign in as each test's *Run As* user, if it has one.

## Failure alerts

Name users under **Tell These Users When a Run Fails**. They get a notification in Frappe's bell whenever one of the suite's runs ends as Failed or Error, with the error and a link to the run.

## Pipelines

A **pipeline** runs suites in stages, for example *smoke*, then *regression*. Create one under **/studio → Pipelines**.

```mermaid
flowchart LR
    S1["Stage 1: Smoke<br/>tag: smoke"] -->|passed| S2["Stage 2: Regression<br/>tag: regression"]
    S2 --> S3["Stage 3: Public demo"]
    S1 -->|"failed + Stop Pipeline on Failure"| X["Later stages skipped"]
```

![Pipelines](../images/pipelines.png)
*Pipelines and their stages.*

![A pipeline run](../images/pipeline-run.png)
*A pipeline run: each stage's result, then every test run in it.*

Each stage has:

| Field | Meaning |
|---|---|
| **Stage** | A name. |
| **Suite** | The suite to run. |
| **Only Tag** | Optional: run only the suite's tests with this tag. |
| **Stop Pipeline on Failure** | When a test in this stage fails, skip the later stages. |
