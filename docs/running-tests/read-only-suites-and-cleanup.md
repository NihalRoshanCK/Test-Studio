---
title: Read Only Suites and Cleanup
order: 5
---

## Read-only suites

Turn on **Read-only** to look at a site without changing it. The test's browser blocks every save, submit, cancel, delete and email call, and the run lists what it blocked.

**Also Allow** lists method names, one per line, that only read but look like writes (a custom app's own read calls), so they are not blocked. For example `my_app.api.get_dashboard`.

:::caution
Read-only is **best effort**. It stops the browser's own write calls, but cannot see what a server-side hook does in turn. Use it on a live site for looking, not as the only safeguard.
:::

Only a System Manager can turn read-only off or change what it allows.

## Clean up after each run

For test copies of a site. With **Clean Up After Each Run** on, the documents a run saved are cancelled (if submitted) and deleted, newest first, through the run's own session.

What the site made on its own, and what still links to something else, stays. A last *Clean up* step lists what was left, for example *"0 of 1 documents. Left on the site: Sales Order SO-0001: linked with Delivery Note DN-0001"*.
