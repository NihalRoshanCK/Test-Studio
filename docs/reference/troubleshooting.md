---
title: Troubleshooting
order: 2
---

## A run stays Queued

No worker is listening on the queue runs use (`long`, or the queue in `test_studio_queue`). Start one: `bench start` in development, or check supervisor in production.

## "Not signed in"

A step landed on the login page. Add a `login` step at the start, set *Run As Users* (System Manager), or check that the user's password and roles are right.

## "Only pages on the suite's site can be opened"

The step opens a page on another host, a `file://` address, or the site redirected elsewhere. Tests only open pages on the suite's **Base URL**.

## "Files to upload come from …"

Put the file in `sites/<site>/private/files/test-studio-uploads/` and give only its name in the upload step.

## "Not run: … was last changed by …"

A test with *Run As Users*, its suite or one of its snippets was last saved by someone who is not a System Manager. A System Manager should check it and save it again.

## A save fails with "The site said: …"

Frappe refused the save; the message is Frappe's own (a missing mandatory field, a duplicate value). Fix the data the test enters. For values that must be unique, use `{{unique}}`.

## A step is flagged slow

It used more than 70 % of its timeout. Give the step its own **Timeout (ms)**, or look for what makes the page slow.

## Videos do not play on a phone

The run was saved as WebM because no ffmpeg was found. Check **Settings → Browsers and video**: *MP4* should be on. If it is off, run `bench setup requirements` so the `imageio-ffmpeg` package is installed, then restart the workers.

## I cannot see the trace

Only System Managers can open traces.
