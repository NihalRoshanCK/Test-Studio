---
title: Production Setup
order: 4
---

## Workers and a queue of its own

Runs are background jobs. By default they use the `long` queue, so a long test can hold up the site's other long jobs. Give test runs a queue and worker of their own:

1. Tell Test Studio which queue to use:
   ```bash
   bench --site <site> set-config test_studio_queue test_studio
   ```
2. Add the queue to `common_site_config.json`:
   ```json
   "workers": {"test_studio": {"timeout": 3600}}
   ```
3. Run a worker for it, for example with `bench setup supervisor` after the change, or by hand:
   ```bash
   bench worker --queue test_studio
   ```

Each run may take up to an hour.

## The scheduler

Scheduled suites, nightly data checks and retention need the scheduler:

```bash
bench --site <site> enable-scheduler
```

## Browsers and video

Browsers download on install and on every `bench migrate`: Chromium always, Firefox and WebKit when a suite uses
them. **Settings → Browsers and video** shows what is there and can install them again. Videos are converted to MP4
with the server's ffmpeg if it has one, otherwise with the one the app brings (the `imageio-ffmpeg` package).

Chromium needs some system libraries. Most servers that run Frappe have them; if a run fails with *error while
loading shared libraries*, run once:

```bash
sudo env/bin/python -m playwright install-deps chromium
```

On Frappe Cloud these libraries come from the app's `pyproject.toml` and are installed on deploy.

## Disk space

Videos and traces are private files attached to their runs. Set **Keep Last Runs Per Test** and **Delete Runs Older Than** in [Settings](../administration/settings.md), and Frappe's **Max File Size** for the largest file kept.

## Load

Each run is a real browser. Runs outside the queue are limited by **Most Runs at Once**; runs in the queue by the number of workers.
