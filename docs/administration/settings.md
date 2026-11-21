---
title: Settings
order: 1
---

**/studio → Settings** is for System Managers.

| Setting | Effect |
|---|---|
| **Keep Last Runs Per Test** | Older runs of each test are deleted, with their screenshots, traces and videos. |
| **Delete Runs Older Than (days)** | Runs older than this are deleted. `0`: no age limit. |
| **Most Runs at Once** | Runs outside the worker queue (debugging, agents) beyond this number are refused. Default 3. Runs stuck as Running for over an hour do not count. |
| **Default Timeout (ms)**, **Record Trace**, **Record Video**, **Screenshot After Every Step** | Defaults for new suites. |
| **MCP HTTP Address** | Where the [MCP server](../ai-agents/mcp-server.md) listens; the page shows whether it answers. |
| **Browsers and video** | Which browsers are downloaded and whether videos are saved as MP4. **Install browsers** downloads them again in the background. See [Production setup](production-setup.md). |

Retention runs every night, and at once with **Clean up now**.

![Settings](../images/settings.png)
*The Settings page.*

## Where everything is configured

| What | Where |
|---|---|
| Site, browser, timeout, viewport, trace, video, screenshots, read-only, keep going, schedule, alerts, variables | **Suite settings** (a suite's ⚙, or a test's ⋯ menu) |
| Retention, most runs at once, defaults for new suites, MCP status | **Settings** |
| Known failure, timeout, keep going for one step | The step's advanced options |
| Block email and SMS on a test copy | `bench --site <site> set-config test_studio_block_outgoing 1` |
| A queue of its own for runs | `bench --site <site> set-config test_studio_queue test_studio` |
| MCP server address, API key, HTTP token | `~/.config/test-studio/mcp.env` |
| Largest trace or video kept | Frappe **System Settings → Max File Size** |
