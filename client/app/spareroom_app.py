#!/usr/bin/env python3
"""Spareroom client app: a tiny local web UI over restic.

Stdlib only - no pip installs. Run:  python spareroom_app.py
then open http://localhost:8420 in a browser.

It reads the same secrets file the CLI wrapper uses (spareroom.env or
spareroom.env.ps1) and shells out to `restic` - never handles keys itself.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

PORT = 8420
APP_DIR = Path(__file__).resolve().parent
CLIENT_DIR = APP_DIR.parent
STATIC_DIR = APP_DIR / "static"
CONFIG_FILE = APP_DIR / "app-config.json"

DEFAULT_CONFIG = {
    "paths": ["~/Documents"],
    "excludes": [],
    "auto_daily": True,
    "backup_time": "14:00",
    "rooms": [
        {"name": "Jesper's spare room", "member": "jesper", "note": "Jesper - home"},
    ],
}


# ---------------------------------------------------------------- env / restic

def load_env_file():
    """Set RESTIC_* vars from spareroom.env(.ps1) if present."""
    candidates = [
        CLIENT_DIR / "spareroom.env.ps1",
        CLIENT_DIR / "spareroom.env",
    ]
    for f in candidates:
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue  # comments (incl. commented examples) never win
            m = re.search(
                r'(?:export\s+)?(?:\$env:)?RESTIC_[A-Z_]+\s*[=]\s*"([^"]*)"', line)
            if m:
                var = re.search(r"RESTIC_[A-Z_]+", line)
                if var:
                    val = m.group(1)
                    if "$HOME" in val or val.startswith("~"):
                        val = os.path.expanduser(val.replace("$HOME", "~"))
                    os.environ[var.group(0)] = val
        return f.name
    return None


def restic_ready():
    return shutil.which("restic") is not None, bool(os.environ.get("RESTIC_REPOSITORY"))


def run_restic(args, timeout=None):
    proc = subprocess.run(
        ["restic"] + args, capture_output=True, text=True,
        timeout=timeout, encoding="utf-8", errors="replace")
    return proc.returncode, proc.stdout, proc.stderr


def load_config():
    if CONFIG_FILE.exists():
        try:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            DEFAULT_CONFIG.update(cfg)
        except Exception:
            pass
    return DEFAULT_CONFIG


def save_config(cfg):
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def snapshots():
    code, out, err = run_restic(["snapshots", "--json", "--compact"])
    if code != 0:
        return None, err.strip() or "restic failed"
    try:
        snaps = json.loads(out)
    except json.JSONDecodeError:
        return None, "unexpected restic output"
    result = []
    for s in reversed(snaps):  # newest first
        result.append({
            "id": s.get("short_id") or s.get("id")[:8],
            "when": s.get("time", "")[:16].replace("T", " "),
            "paths": s.get("paths", []),
            "tags": s.get("tags", []),
        })
    return result, None



def browse(path=None):
    """List directories for the folder picker. Localhost-only app."""
    home = str(Path.home())
    if not path or not os.path.isdir(path):
        path = home
    dirs = []
    try:
        for name in sorted(os.listdir(path)):
            full = os.path.join(path, name)
            if os.path.isdir(full) and not name.startswith("."):
                has_children = False
                try:
                    for child in os.scandir(full):
                        if not child.name.startswith(".") and child.is_dir():
                            has_children = True
                            break
                except (PermissionError, OSError):
                    pass
                dirs.append({"name": name, "path": full,
                              "has_children": has_children})
    except PermissionError:
        pass
    return {"current": path, "parent": os.path.dirname(path), "dirs": dirs[:200]}

# ---------------------------------------------------------------- SSE backup

class BackupState:
    def __init__(self):
        self.running = False
        self.log = []
        self.percent = 0
        self.files_done = 0
        self.files_total = 0
        self.bytes_done = 0
        self.bytes_total = 0
        self.current = ""
        self.done = False
        self.error = None
        self.summary = None

    def start(self, paths, excludes=None):
        if self.running:
            return False
        self.excludes = excludes or []
        self.running, self.log, self.percent = True, [], 0
        self.files_done = self.files_total = 0
        self.bytes_done = self.bytes_total = 0
        self.current = ""
        self.done, self.error, self.summary = False, None, None
        threading.Thread(target=self._run, args=(paths,), daemon=True).start()
        return True

    def progress_text(self):
        """Human line: '1,234 / 5,678 files · 1.2 GB / 4.5 GB'."""
        def mb(n):
            gib = n / (1 << 30)
            if gib >= 1:
                return f"{gib:.1f} GB"
            return f"{n / (1 << 20):.0f} MB"
        parts = []
        if self.files_total:
            parts.append(f"{self.files_done:,} / {self.files_total:,} files")
        if self.bytes_total:
            parts.append(f"{mb(self.bytes_done)} / {mb(self.bytes_total)}")
        if not parts:
            return f"{self.percent}% - scanning…"
        return " · ".join(parts)

    def _run(self, paths):
        try:
            proc = subprocess.Popen(
                ["restic", "backup", "--json"]
                + [f"--exclude={e}" for e in self.excludes]
                + paths,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace")
            for line in proc.stdout:
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    self.log.append({"text": line.strip()})
                    continue
                t = msg.get("message_type")
                if t == "status":
                    # percent_done is per-file and jumpy; never let the
                    # bar move backwards. The real picture is the
                    # file/byte counters restic also reports.
                    pct = round((msg.get("percent_done") or 0) * 100)
                    if pct > self.percent:
                        self.percent = pct
                    self.files_done = msg.get("files_done", self.files_done)
                    self.files_total = msg.get("files_total", self.files_total)
                    self.bytes_done = msg.get("bytes_done", self.bytes_done)
                    self.bytes_total = msg.get("bytes_total", self.bytes_total)
                    self.current = msg.get("current_item", "") or self.current
                    self.log.append({
                        "text": self.progress_text(),
                    })
                elif t == "summary":
                    self.summary = {
                        "files_new": msg.get("files_new", 0),
                        "files_changed": msg.get("files_changed", 0),
                        "data_added": msg.get("data_added", 0),
                        "total_files": msg.get("total_files_processed", 0),
                    }
                elif t == "error":
                    self.log.append({"text": "ERROR: " + msg.get("error", "")})
            proc.wait()
            self.done = True
            if proc.returncode != 0:
                self.error = f"restic exited with code {proc.returncode}"
        except Exception as e:
            self.error = str(e)
        finally:
            self.running = False
            self.done = True


STATE = BackupState()


# ---------------------------------------------------------------- HTTP server

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass  # keep console quiet

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            body = (STATIC_DIR / "index.html").read_bytes()
            self._send(HTTPStatus.OK, body, "text/html")
        elif path == "/api/status":
            ok, repo = restic_ready()
            cfg = load_config()
            snaps, err = snapshots()
            last = snaps[0] if snaps else None
            self._send(HTTPStatus.OK, {
                "restic": ok, "repository_configured": repo,
                "env_file": ENV_FILE,
                "config": cfg,
                "last_backup": last,
                "backup_running": STATE.running,
            })
        elif path.startswith("/api/browse"):
            qs = parse_qs(urlparse(self.path).query)
            req_path = (qs.get("path") or [""])[0]
            self._send(HTTPStatus.OK, browse(req_path))
        elif path == "/api/snapshots":
            snaps, err = snapshots()
            self._send(HTTPStatus.OK, {"snapshots": snaps or [], "error": err})
        elif path == "/api/backup/events":
            self.sse()
        else:
            self._send(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        if path == "/api/backup":
            cfg = load_config()
            paths = body.get("paths") or cfg["paths"]
            paths = [os.path.expanduser(p) for p in paths]
            started = STATE.start(paths, cfg.get("excludes", []))
            self._send(HTTPStatus.OK, {"started": started})
        elif path == "/api/restore":
            snap = body.get("id", "latest")
            target = os.path.expanduser(body.get("target", "~/Downloads/restore-test"))
            code, out, err = run_restic(["restore", snap, "--target", target])
            self._send(HTTPStatus.OK, {"ok": code == 0, "output": err.strip()})
        elif path == "/api/config":
            cfg = load_config()
            cfg.update(body)
            save_config(cfg)
            self._send(HTTPStatus.OK, {"ok": True})
        else:
            self._send(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def sse(self):
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            while not self.wfile.closed:
                payload = {
                    "running": STATE.running, "percent": STATE.percent,
                    "files_done": STATE.files_done, "files_total": STATE.files_total,
                    "bytes_done": STATE.bytes_done, "bytes_total": STATE.bytes_total,
                    "progress": STATE.progress_text(),
                    "current": STATE.current,
                    "done": STATE.done, "error": STATE.error,
                    "summary": STATE.summary,
                    "log": STATE.log[-8:],
                }
                self.wfile.write(b"data: " + json.dumps(payload).encode() + b"\n\n")
                self.wfile.flush()
                if STATE.done and not STATE.running:
                    break
                time.sleep(0.5)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    global ENV_FILE
    ENV_FILE = load_env_file()
    ok, repo = restic_ready()
    print(f"Spareroom app: http://localhost:{PORT}")
    if not ok:
        print("WARNING: restic not found on PATH - install it first.")
    if not repo:
        print(f"WARNING: no RESTIC_REPOSITORY found "
              f"(checked spareroom.env / spareroom.env.ps1 in {CLIENT_DIR}).")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
