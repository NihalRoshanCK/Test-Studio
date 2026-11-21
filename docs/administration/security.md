---
title: Security
order: 2
---

Test Studio drives a real browser on your server, so who may tell it what to do matters. These are the rules it enforces.

```mermaid
flowchart LR
    U["Test Studio User"] -->|"steps, snippets"| R["Run"]
    SM["System Manager"] -->|"Run as, other sites,<br/>read-only off"| R
    R --> B["Browser on the server"]
    B -->|allowed| Y["The suite's own site"]
    B -. refused .-> O["file://, other hosts,<br/>internal addresses"]
```

## Pages

A test, and the Studio's live browser, open pages on the **suite's own site only** (same scheme and host). `file://` addresses, other hosts and internal addresses are refused, and a redirect away from the site fails the step. Only a System Manager can point a suite at another site.

## Uploads

An upload step sends files from one folder only:

```
sites/<site>/private/files/test-studio-uploads/
```

Put the file there and give its name in the step.

## Run as

A test that signs in as someone else needs no password, so only a System Manager can set *Run As Users*, start such a run, or change that test or its suite afterwards. Each run checks again, before it signs in, that the test, its suite and its snippets were last saved by a System Manager (or by that user). A queued run's test and user cannot be changed. See [Run as another user](../running-tests/run-as-another-user.md).

## Passwords and secrets

- `login` checks the password on the server and gives the browser a session, so passwords are never typed into the page and never appear in a trace or video.
- Secret variables are encrypted and masked in every result. Remembered values in variables named `secret_…` are masked too.
- Anyone who can edit a suite can use its secrets in its tests: treat suite secrets as readable by the whole Test Studio User role.

## Traces

A trace holds every request the browser made, so **only System Managers** can open traces. Videos and screenshots show what the screen showed.

## Read-only suites

Best effort: they stop the browser's own write calls, but not what a server-side hook does in turn. Only a System Manager can turn read-only off or change what it allows.

## Sessions

The sessions a run makes end with the run, and expire after two hours if the run is killed.

## The MCP server

It listens on 127.0.0.1, needs its token in HTTP mode, and acts with its API key user's permissions. Give it a user with the **Test Studio User** role only.

## Reporting a vulnerability

Please report security problems privately to the maintainer through the [GitHub repository](https://github.com/NihalRoshanCK/Test-Studio) rather than in a public issue.
