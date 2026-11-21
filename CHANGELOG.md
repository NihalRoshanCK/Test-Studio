# Changelog

All notable changes to Test Studio. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- The app installs its own browsers: Chromium (and Firefox or WebKit when a suite uses them) download on install
  and on every migrate, with no sudo. **Settings → Browsers and video** shows what is installed and has an
  *Install browsers* button. `test_studio_skip_browser_install` in site config turns the download off.
- Videos are MP4 without a system ffmpeg: the app depends on `imageio-ffmpeg`, which brings one (a GPL build).
  A system ffmpeg is still used first.
- Chromium's system libraries are listed in `pyproject.toml` for Frappe Cloud deploys.
- A failed run says what to do next: **Fix step N** opens the editor on the failing step, **Mark as known issue**
  records the failure as expected, and the report says when the test last passed and whether this failure is new.
- The add-step picker has a search box (arrows and Enter to add), a *Most used* row, and opens with `/`.
- A passed run without screenshots shows its slowest steps instead of an empty panel.
- Deleting a step can be undone (the toast's Undo, or Ctrl+Z).

### Changed
- Statuses read at a glance: an Error run is a solid red badge (a crash, not an accepted issue), history bars and dots use
  the same colours as the badges, and Running and Queued are one *In progress* filter.
- Text and status labels meet WCAG AA contrast (4.5:1) in light and dark mode; search boxes and title fields show
  keyboard focus; the run report and the editor header fit a phone screen.
- Migrate only downloads browsers that are missing (with a 10 minute limit), Settings caches the browser check and
  shows why the last *Install browsers* failed, and a system ffmpeg without H.264 falls back to the bundled one.

### Security
- Tests and the live browser open pages on the suite's own site only: no `file://`, other hosts or internal
  addresses. A redirect away fails the step. Only a System Manager can point a suite at another site.
- Upload steps send files from `private/files/test-studio-uploads/` only.
- *Run as* is a System Manager's: only they can set it, start such a run, or change the test or its suite. Each run
  checks before signing in that the test, suite and snippets were last saved by a System Manager, so a scheduled
  run cannot be turned into someone else's session. A queued run's test and user cannot be changed.
- Traces can only be opened by System Managers. Variables named `secret_…` are masked once stored.
- Only a System Manager can turn a suite's read-only mode off or change what it allows.
- A run's sessions expire after two hours if the run is killed before it ends them.
- With outgoing blocking on, queued email is marked *Error* so it is never sent later.
- `get_settings` needs the Test Studio role.
- Runs can use a queue of their own (`test_studio_queue` in site config).
- Server-side permission tests (`tests/test_permissions.py`).

### Added
- **Value steps for reports and forms:** `store_value` (*Remember value*) and `expect_value` (*Value should be*). A
  value is named by column and row (`Valuation Rate[Voucher No=X]`, `Valuation Rate[2]`) or by field
  (`Grand Total`, `items[Item Code=X].rate`) and read from Frappe's data, so a GRN can be compared with the stock
  ledger on another page. Numbers compare as numbers, at the expected number's decimals, with `> < >= <= !=`
  and `± tolerance`. Fields above the user's permission level fail with a clear message instead of reading 0.
- The recorder names a clicked report cell or form field that way: *Check text* records `expect_value`, and the
  new *Remember value* mode records `store_value`. *Pick* fills a value step's name.
- Runs with a video show a *video* tag in the Runs list that opens the player.
- Clicking a step in a run's timeline moves the video to that step (runs recorded from now on).
- Presentation mode shows each step's result in the caption: what a check found (a count, a text, a value), or
  why it failed, in green, amber or red. Every match of a check is outlined, a drawn pointer moves to each
  element the test clicks, hovers or types into, and clicks are marked with a ring,
  so a video makes sense without knowing the test. The caption sits like a subtitle, clear of the player's
  controls, and scales with the page width. The page pans and zooms in on what each step works on (up to 1.8×)
  and eases back out when there is nothing to show; the pointer moves with it.
- Pan and zoom moves smoothly: it no longer snaps sideways when going from one element to the next, and it eases
  in and out like a camera.
- **If… then… else** (`if`): a check (status, text, value, an element on screen…) that does not fail the test; when
  it passes, the *Then* snippet runs, otherwise the *Else* snippet (optional). Both branches show under the step,
  the side not taken as skipped, and the report and video say which way it went ("Yes: run Approve…"). The check
  waits 3 s unless the step has its own timeout. *Usual answer* flags the other answer as a Known Issue, so a
  branch that should be rare does not pass unnoticed. Ifs can sit inside a branch's snippet.
- **Remember a record** (`store_record`): picks a value from the site's data before using it, such as a car that is
  in stock and not reserved: `Bin.item_code[warehouse=Stores - DEMO, actual_qty>0, reserved_stock=0]`. The
  oldest match wins; it reads through the run's own session, so the run's user must be allowed to see it.
- **Clean up after each run** (suite setting, for test copies): the documents a run saved are cancelled and deleted,
  newest first, through the run's session. What the site made on its own, and what still links to it, stays and
  is listed on a last *Clean up* step.
- Recorded videos are saved as MP4 (H.264) when the server has ffmpeg, so they play on phones, in slides and in chat
  apps. Without ffmpeg they stay WebM.
- The video player shows a mark for each step under the video; clicking one jumps there, and the step list follows
  the video as it plays.
- **Check selectors** in the debugger: while a run is paused, count every step's selector on the paused page and
  outline what is found. Each step says *Found on this page (n)*, *Not on this page*, or why its selector is invalid.
- A step's note may use `{{variables}}` and snippet inputs, so one snippet reads right in each test
  ("The {{approver}} approves the {{what}}").
- *Hide caption text* (suite setting) records a presentation or demo video without the caption bar; the pointer,
  outlines and zoom still show each step.
- Demo mode points at Frappe steps too: the field a `set_field` fills, the Save button, the Actions and Create
  menus, and the status a check reads. Header buttons are shown with the page unzoomed (a sticky header stops
  sticking in a scaled page). Bookkeeping steps without a note keep the previous caption.
- Frappe steps are steadier on real forms:
  - `set_field` waits for the form's own requests (an item's name, UOM and rates) before the next step.
  - Status checks and workflow waits read the workflow state pill (Initiated) as well as the document status (Draft).
  - Workflow and Create menus are reopened until the action appears; menus are built a moment after a load or an action.
  - Save leaves the current field first and presses Ctrl+S again if nothing happened.
  - A workflow action that opens a dialog (an approval's amounts) is accepted with its main button.
  - A blue or green notice ("Claim Approved") is closed and the step goes on; only red or orange dialogs fail it.
- **Demo mode** (suite setting, with video): the run plays like a person presenting it. The pointer stays on
  screen across page loads and travels along an eased curve; each new page is shown whole before zooming in;
  checks are circled once the pointer reaches them; typing shows key by key; the caption reads each step's
  note, and a result appears once the view is on what it describes.

### Added
- **Presentation mode** for suites that record video: actions run slower, a caption bar names the test, the step and
  its note, and the element in use is outlined, so a recorded run can be followed by someone watching it. Caption
  text is drawn from data attributes, so a step's text selector can never match the caption itself. Secrets stay
  masked in captions.
- Readable sentences for checks, clicks, typing and waits (`Check "Pending CEO" is on screen`).
- A `viewport` step that changes the screen size during a run, for example to show a page at phone width (`390x844`).
- Held screens in presentation mode show only their message.
- Desk sidebar and workspace for Test Studio, with an icon for each link and a Test Studio header icon.

### Fixed
- A value exactly at the edge of a tolerance (`12,345.68` against `12,345.67 ± 0.01`) passes; float rounding made some fail.
- `expect_value` compares date fields as the site shows them (`09-12-2026`, like `{{today}}`) as well as in their stored form (`2026-12-09`), and never as numbers. `store_value` keeps a date's stored form, so it still works in filters.
- The run report names an If step's condition (*If Status should be Open → Yes: run …*) instead of *not set*.
- A run that lands on the login page fails at once ("Not signed in") instead of waiting out its timeout.
- Presentation mode, like demo mode, keeps the previous caption on bookkeeping steps without a note (remember a
  page, wait, press a key) instead of showing their raw sentence.
- *Run*, suite runs, schedules and pipelines sign in as the test's Run As user (the first, when there are several)
  and *Run again* as the run's own user; they ran signed out before. Running as someone else stays for System Managers.
- `login` steps and *Run as* failed on newer Frappe 16 releases, which store a hash of the session id.

## [0.2.0] - 2026-11-17

### Security
- `login` steps check the password on the server and hand the browser a session: passwords are no longer typed in
  the page, so they no longer end up in Playwright traces or videos. Traces made before this release can contain the
  password typed at login; delete them if they may have been shared.

### Changed
- **Blocking email and SMS is now opt-in per site** (`test_studio_block_outgoing: 1` in site config). Before, installing
  Test Studio stopped all of a site's email and SMS. Test copies that relied on it must set the flag.
- The Desk apps-screen tile shows only to users who can open Test Studio.

### Added
- The **Test Studio User** role: write and run tests without being a System Manager.
- **Most runs at once** (Settings, default 3): runs outside the worker queue are refused beyond the limit. Runs stuck
  as Running for over an hour do not count.

### Fixed
- The MCP status check on the Settings page accepts only http and https addresses.
- `logs/test_studio_live.log` is rotated at 5 MB instead of growing forever.
- Tabs-only indentation where spaces were mixed in.

## [0.1.0] - 2026-11-17

### Added
- **Data-driven tests.** *Test data rows* (CSV) run a test's steps once per row. Each row reports on its own, and a
  failing row skips only its own remaining steps.
- **Keep going** after a failure, for a whole test or a whole suite. A snippet step marked *keep going* now passes
  that on to its own steps.
- **Scheduled suite runs** (hourly, daily at an hour, weekly on a day) and **failure alerts** to chosen users through
  Frappe's notification bell.
- **Settings page** (`/studio/settings`): retention, defaults for new suites, MCP server status.
- **Retention:** keep the last *N* runs per test and delete runs older than *D* days, with their screenshots, traces and
  videos. Runs nightly and with *Clean up now*.
- **Video recording** of whole runs (suite setting), played on the run report.
- **Data checks:** report-based guards with a row limit, nightly and on-demand runs, and a before/after comparison of
  two runs (added, removed, changed rows).
- **Known failure** on a step: an expected failure is recorded as *Known Issue* (amber) and the run goes on. A different
  failure stays red. A fixed one says so.
- **Self-healing selectors** for element actions (never for assertions), with a suggested new selector.
- **Read-only suites:** the browser blocks write calls and the run lists them. *Also allow* takes a suite's own read
  calls.
- **Run as each user:** one test, run once per user, through sessions made on the server. System Manager only.
- **Step timing trends** on the run report, and *slow* warnings for steps that use more than 70 % of their timeout.
- **MCP server:** an HTTP mode (`--http`) with a bearer token, plus the tools `create_suite`, `run_report`,
  `run_data_checks` and `add_comment`. Run results include the video link.
- **Detached runs** (`run_test_case(detached=1)`): a caller that holds a worker no longer waits on its own run. Data
  checks can run inline (`wait=1`) for the same reason.
- A Test Studio icon on the Desk apps screen, and a matching favicon.
- *Suite settings* in a test's ⋯ menu and its breadcrumb.

### Changed
- `engine.run_case` returns `(status, error, trace, video)`.
- Steps that open a page (`goto`, `login`, `logout`, `new_doc`) wait at least 30 s. Other steps keep the suite
  timeout.
- When a suite records video, the trace leaves out its own screen recording (it was most of the trace's size).
- MCP `create_suite` takes `description` and `settings` (any of the suite's own settings) instead of a ticket.
  `ticket_note` is replaced by the general `add_comment(doctype, name, text)`.
- The step vocabulary lives in `test_studio/vocab.py` and is shared by the MCP server and the app.

### Fixed
- A trace or video over the site's file size limit no longer turns a finished run into *Error*. The run keeps its
  result and says which file was not saved.
- Suite settings are reachable from inside a test.
- The phone layout of the Data checks and Settings pages, and the menu button covering page titles on phones.

## [0.0.1] - 2026-11-09

### Added
- Test Suite, Test Case, Test Snippet, Test Pipeline, Test Run and Pipeline Run doctypes.
- The `/studio` UI: test workspace with a live browser, recorder, debugger with breakpoints, run reports and pipelines.
- Frappe-aware actions (`login`, `new_doc`, `set_field`, `save`, `workflow`, `expect_status`, `create_from`) next to
  the Playwright actions.
- Snippets with inputs and defaults, variables and encrypted secrets, the built-in `{{today}}`.
- Export to a Playwright test file.
- MCP server (stdio) for AI agents.
- Email and SMS blocker for test systems.
