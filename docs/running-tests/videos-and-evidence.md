---
title: Videos and Evidence
order: 4
---

Each suite decides what evidence its runs keep.

| Evidence | Setting | Notes |
|---|---|---|
| Screenshot on failure | always | Shows the page at the moment the step failed. |
| Screenshot after every step | **Screenshot Every Step** | |
| Video of the whole run | **Record Video** | MP4 (H.264). WebM only if no ffmpeg can be found. |
| Playwright trace | **Record Playwright Trace** | Every request, the DOM and console. **Only System Managers can open traces.** |

A file larger than Frappe's **System Settings → Max File Size** is not kept, and never turns a finished run into an error.

## Presentation mode

For videos that someone else will watch. With **Presentation Mode** on:

- actions run slower;
- a caption, like a subtitle, names the test, the step and its note, and then the step's result: what a check found, or why it failed, in green, amber or red;
- the element in use is outlined, a drawn pointer moves to each element the test clicks, hovers or types into, and clicks are marked with a ring;
- the page pans and zooms in on what each step works on (up to 1.8×) and eases back out.

Secrets stay masked in captions. Steps that only do bookkeeping (remembering a value, waiting, pressing a key) keep the previous caption, unless they have a note.

![A presentation video frame](../images/frame-22.png)
*A frame from a presentation video: the caption names the test, the step and its result.*

![A check in a presentation video](../images/frame-36.png)
*A check in a presentation video: the field it reads is outlined, and the caption shows the step's note.*

## Demo mode

**Demo Mode** makes the run play like a person presenting it: the pointer stays on screen across page loads and travels along a curve, each new page is shown whole before zooming in, checks are circled once the pointer reaches them, typing shows key by key, and the caption reads each step's **note**.

Write notes like *"The {{approver}} approves the order"*: notes may use variables and snippet inputs.

## Hide caption text

**Hide Caption Text** records presentation and demo videos without the caption bar. The pointer, outlines and zoom still show each step.
