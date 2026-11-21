---
title: Installation
order: 2
---

## Install the app

```bash
bench get-app https://github.com/NihalRoshanCK/Test-Studio
bench --site <site> install-app test_studio
bench build --app test_studio
```

The app downloads its browser (Chromium, plus Firefox or WebKit if a suite uses them) when it is installed and on
every migrate, and saves videos as MP4 with an ffmpeg it brings along. Nothing else to install on most servers.
On a bare server where Chromium will not start (missing system libraries), run once:

```bash
sudo env/bin/python -m playwright install-deps chromium
```


:::tip
**Settings → Browsers and video** shows what is installed and has an *Install browsers* button. An offline server can
turn the download off with `bench --site <site> set-config test_studio_skip_browser_install 1`.
:::

Open **/studio** on your site, or the **Test Studio** tile on the Desk apps screen.

## Give people access

| Role | Can do |
|---|---|
| **Test Studio User** | Write, run and debug tests, snippets, suites and pipelines. |
| **System Manager** | Everything above, plus Data checks, Settings, *Run as* another user, pointing a suite at another site, and turning read-only off. |

Testers do not need to be System Managers. Give them the **Test Studio User** role.

## Background workers and the scheduler

Runs are background jobs on the `long` queue, so a worker must be running (`bench start` in development, supervisor in production). Scheduled suites, nightly data checks and run retention need the site's scheduler:

```bash
bench --site <site> enable-scheduler
```

For production, give test runs a queue of their own so a long test never holds up other long jobs. See [Production setup](../administration/production-setup.md).

## Testing on a copy of production data?

Stop the copy from emailing or texting real people before you run anything:

```bash
bench --site <test-site> set-config test_studio_block_outgoing 1
```

See [Testing on a copy of production](../administration/testing-on-a-copy-of-production.md).

## Try the demo

```bash
bench --site <site> execute test_studio.demo.create
```

This adds a demo suite and pipeline that test the public Playwright TodoMVC page.
