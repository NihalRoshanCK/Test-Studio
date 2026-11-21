---
title: Recording and Debugging
order: 9
---

The test editor has a **live browser** beside the steps. You can drive it, record from it and debug a run in it.

## Recording

Start a live browser from a test, then click and type in it. Test Studio records steps as you go:

- Clicks, typing, key presses and dropdown choices become `click`, `fill`, `press` and `select` steps.
- **Check text** records a check for the element you click. On a report cell or form field it records an `expect_value` step named by column and row, or by field.
- **Remember value** records a `store_value` step for the cell or field you click.
- **Pick** fills the selector of the step you are editing with the element you click.

The live browser only opens pages on the suite's own site.

## Debugging

- **Breakpoints**: mark steps; a debug run pauses before them.
- **Continue** runs on to the next breakpoint; **Step** runs one step; **Stop** ends the run.
- **Check selectors**: while a run is paused, count every step's selector on the paused page and outline what is found. Each step says *Found on this page (n)*, *Not on this page*, or why its selector is invalid.

## Exporting

In a test's **⋯** menu, **Export to Playwright** gives the test as Playwright TypeScript, to run outside the site. Secrets become `process.env[...]`.
