---
title: Run As Another User
order: 3
---

A test can sign in as a particular user without knowing their password. Test Studio makes the session on the server and gives it to the test's browser.

## Run As Users

List one user per line in a test's **Run As Users**.

- **Run**, suite runs, schedules and pipelines sign in as the **first** user listed.
- **Run as each user** runs the test once per user, so you can see who can do what.
- **Run again** uses the run's own user.

## Who may do it

Signing in as someone else needs no password, so it is guarded closely:

- Only a **System Manager** can set *Run As Users*, start such a run, or change that test or its suite afterwards.
- Before a run signs in, it checks again that the test, its suite and every snippet it uses were last saved by a System Manager (or by that user). If not, it ends with *Error: Not run* and says which document to check and save again.
- A queued run's test and user cannot be changed.

```mermaid
flowchart TD
    R["A run that signs in as another user"] --> A{"Queued by a<br/>System Manager?"}
    A -->|No| N["Error: Not run"]
    A -->|Yes| B{"Test, suite and every snippet<br/>last saved by a System Manager<br/>(or by that user)?"}
    B -->|No| N
    B -->|Yes| C["Session made on the server"] --> D["Test runs signed in"] --> E["Session ends with the run"]
```

## Sessions

The sessions a run makes end with the run, and expire after two hours if the run is killed.
