# Spareroom app (client web UI)

A tiny local web app that gives normal humans a "Back up now" button over
the same restic commands the CLI wrapper runs. Standard-library Python
only - nothing to pip-install.

## Run

    cd client/app
    python spareroom_app.py

Then open http://localhost:8420 in a browser.

## Requirements

- Python 3.8+ on PATH (`winget install Python.Python.3.12` on Windows)
- `restic` on PATH
- `spareroom.env.ps1` (Windows) or `spareroom.env` (macOS/Linux) in
  `client/`, exactly as the CLI wrapper uses - the app reads the same
  secrets file and never handles keys itself.

## What it does

- **Home**: last backup, "Back up now" with live progress (SSE streamed
  from restic's JSON output), automatic-backup toggle + time, editable
  backup paths.
- **Restore**: snapshot list; one click restores to `Downloads\restore-test`.
- **Spare rooms**: group view (room list lives in `app-config.json` next
  to the script; freshness from node heartbeats is a future step).

## Notes

- Binds to 127.0.0.1 only. Never expose this to the network - it can
  trigger backups and restores.
- "Back up automatically" is stored in `app-config.json`; actually
  scheduling the daily run (Task Scheduler) is the next step.
- Restores always land in `Downloads\restore-test` for safety; advanced
  restore targets can use the CLI.
