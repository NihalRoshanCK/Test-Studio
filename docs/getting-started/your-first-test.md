---
title: Your First Test
order: 3
---

This walkthrough builds a test that creates a ToDo and checks it was saved.

## 1. Create a suite

A **suite** groups tests that share a site, a browser and variables.

1. Open **/studio** → **Tests**.
2. Create a suite. Leave **Base URL** as your own site.
3. Under **Variables**, add `user` with your test user's email, and `password` as a **Secret Value** (it is encrypted and masked in every result).

## 2. Create a test and add steps

Create a test in the suite and add these steps:

| # | Action | Selector | Value |
|---|---|---|---|
| 1 | `login` | `{{user}}` | `{{password}}` |
| 2 | `new_doc` | | `ToDo` |
| 3 | `set_field` | `Description` | `Written by Test Studio {{unique}}` |
| 4 | `save` | | |
| 5 | `expect_status` | | `Open` |

Each step reads as a sentence in the step list: *Log in as {{user}}*, *New ToDo*, *Set Description to …*, *Save*, *Status should be Open*.

:::tip
`{{unique}}` is a built-in variable: a 7-digit number that changes on every run, handy for values a site wants unique.
:::

![The test editor](../images/editor.png)
*The test editor: steps on the left read as sentences; the last run is on the right.*

## 3. Run it

Press **Run**. The live browser beside the steps shows the run as it happens. When it finishes, the run report lists each step with its time, plus screenshots, the video and the trace if the suite records them.

![A passed run](../images/run-passed.png)
*A run report: each step with its time, the timeline above, and Video, Trace and Run again.*

## 4. Make it fail on purpose

Change step 5's value to `Closed` and run again. The run is red, step 5 says what it expected and what it found, and the screenshot shows the form at that moment.

## Next steps

- Record steps by clicking in the live browser: [Recording and debugging](../building-tests/recording-and-debugging.md).
- Reuse steps across tests: [Snippets](../building-tests/snippets.md).
- Run the suite every night: [Suites, schedules and pipelines](../running-tests/suites-schedules-and-pipelines.md).
