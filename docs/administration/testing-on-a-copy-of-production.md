---
title: Testing on a Copy of Production
order: 3
---

Testing on a copy of production data is the most realistic way to test, and the easiest way to email a real customer by mistake. Turn on the outgoing blocker on the copy:

```bash
bench --site <test-site> set-config test_studio_block_outgoing 1
```

It is **off** unless a site asks for it, so installing Test Studio on a live site changes nothing about its email and SMS.

## What it blocks

| Channel | What happens |
|---|---|
| **Email** | Muted for every web request, background job and scheduled job. Mail is still queued, as **Error**, so you can read it in **Email Queue**, and it is never sent later, not even once blocking is turned off. |
| **SMS through Frappe** (`send_sms`, ERPNext) | Logged instead of sent, with a message on screen. |
| **SMS through the telephony app** (Twilio, including OTP) | Logged instead of sent. |

Blocked SMS are written to `logs/test_studio.blocked_sms.log`.

## What it does not cover

WhatsApp apps, push notifications, webhooks, and integrations that call out directly are **not** blocked. Disable them on the copy.

## Also useful on a copy

- **Clean Up After Each Run** deletes what each run created. See [Read-only suites and cleanup](../running-tests/read-only-suites-and-cleanup.md).
- **Data checks** with *before and after* let you rehearse a data fix. See [Data checks](../data-checks/data-checks.md).
