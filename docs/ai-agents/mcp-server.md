---
title: MCP Server
order: 1
---

Test Studio ships an [MCP](https://modelcontextprotocol.io) server, `mcp/test_studio_mcp.py`, so an AI agent can learn the step vocabulary, write tests, run them, read every step and report back.

```
AI client (Claude Code, a workflow engine, …) ──MCP──▶ test_studio_mcp.py ──Frappe REST + API key──▶ your site
```

## A typical session

```mermaid
sequenceDiagram
    participant Agent as AI agent
    participant MCP as test_studio_mcp.py
    participant Site as Your site
    Agent->>MCP: list_actions
    MCP->>Site: read the step vocabulary
    Agent->>MCP: create_test(steps)
    MCP->>Site: save the test
    Agent->>MCP: run_test
    MCP->>Site: start a run
    Agent->>MCP: get_run
    MCP-->>Agent: every step, the error, the video link
    Agent->>MCP: add_comment(verdict)
```

## Tools

| Area | Tools |
|---|---|
| Vocabulary | `list_actions`, `get_fields` |
| Suites | `list_suites`, `create_suite` |
| Tests | `list_tests`, `get_test`, `create_test`, `update_test`, `run_test` |
| Snippets | `list_snippets`, `get_snippet`, `create_snippet`, `run_snippet` |
| Runs | `list_runs`, `get_run` (every step, the error and the video link) |
| Data | `run_report`, `run_data_checks` |
| Feedback | `add_comment` (on any document) |

## Set up

Create a user for the server with the **Test Studio User** role **only** (not System Manager, not Administrator) and generate an API key for it. Then put the connection in `~/.config/test-studio/mcp.env`:

```bash
TEST_STUDIO_URL=https://your-site.example.com
TEST_STUDIO_API_KEY=...
TEST_STUDIO_API_SECRET=...
TEST_STUDIO_MCP_TOKEN=...      # only for HTTP mode
```

## Run it

- **stdio**, for local clients such as Claude Code:
  ```bash
  python mcp/test_studio_mcp.py
  ```
- **HTTP**, for other services:
  ```bash
  python mcp/test_studio_mcp.py --http --port 8765
  ```
  It listens on 127.0.0.1 only, and every request must carry `Authorization: Bearer <TEST_STUDIO_MCP_TOKEN>`. To start it with bench, add a Procfile line:
  ```
  test_studio_mcp: ./env/bin/python apps/test_studio/mcp/test_studio_mcp.py --http --port 8765
  ```

**Settings** shows whether the server answers at its **MCP HTTP Address**.

## How it behaves

- The server has no powers of its own: it acts with its API key user's permissions.
- Test runs it starts go outside the worker queue, so an agent that holds a worker never waits on itself. **Most Runs at Once** limits them.

## Example: a helpdesk agent

A helpdesk automation gives an agent these tools. For each new ticket, the agent creates a suite, writes tests that reproduce the report, investigates and re-tests until the result is clear, and leaves a comment with the verdict, the evidence, the runs and a video link. Test Studio itself knows nothing about tickets.
