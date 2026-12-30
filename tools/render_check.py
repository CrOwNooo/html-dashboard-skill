#!/usr/bin/env python3
"""Render an HTML dashboard in headless Chrome/Chromium and assert basics.

Checks: KPI cards rendered, canvas count, table rows, forbidden text in rendered
text (NaN / undefined / [object Object]), expected visible copy and console
errors reported by Chrome. If no browser is found the check is skipped (exit 0)
unless --require is passed.
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

FORBIDDEN = ("NaN", "undefined", "[object Object]")
ERROR_RE = re.compile(r"(?:ERROR:CONSOLE|Uncaught \(in promise\)|Uncaught )")


def prepare_url(html_path: Path, browser: str) -> tuple[str, Path | None]:
    """Build a file URL the browser can open; copy the file for Windows Chrome under WSL."""
    if not browser.lower().endswith(".exe"):
        return html_path.as_uri(), None
    m = re.match(r"^/mnt/([a-zA-Z])/(.*)$", str(html_path))
    if m:
        win = f"{m.group(1).upper()}:/{m.group(2)}"
        return "file:///" + quote(win, safe="/:"), None
    if os.path.isdir("/mnt/c"):
        work = Path("/mnt/c/tmp") / f"dashboard-render-check-{os.getpid()}"
        work.mkdir(parents=True, exist_ok=True)
        target = work / html_path.name
        shutil.copyfile(html_path, target)
        win = f"C:/tmp/{work.name}/{target.name}"
        return "file:///" + quote(win, safe="/:"), work
    return html_path.as_uri(), None


def find_browser(explicit: str | None) -> str | None:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    if os.environ.get("CHROME_PATH"):
        candidates.append(os.environ["CHROME_PATH"])
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                 "chrome", "msedge", "microsoft-edge"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    candidates += [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
    ]
    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def visible_text(dom: str) -> str:
    body = re.search(r"<body\b[^>]*>(.*)</body\s*>", dom, re.S | re.I)
    raw = body.group(1) if body else dom
    raw = re.sub(r"<script\b[^>]*>.*?</script\s*>", " ", raw, flags=re.S | re.I)
    raw = re.sub(r"<style\b[^>]*>.*?</style\s*>", " ", raw, flags=re.S | re.I)
    raw = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", htmllib.unescape(raw)).strip()


def main() -> int:
    ap = argparse.ArgumentParser(description="Headless render check for a dashboard HTML")
    ap.add_argument("--html", required=True)
    ap.add_argument("--browser", default=None, help="Path to Chrome/Chromium")
    ap.add_argument("--require", action="store_true", help="Fail when no browser is found")
    ap.add_argument("--window-size", default="1440,1100")
    ap.add_argument("--query", default="", help="Extra query string appended to the file URL, e.g. tab=detail")
    ap.add_argument("--budget", type=int, default=6000, help="Virtual time budget in ms")
    ap.add_argument("--min-kpi", type=int, default=1)
    ap.add_argument("--min-canvas", type=int, default=1)
    ap.add_argument("--min-table-rows", type=int, default=1)
    ap.add_argument("--expect-text", action="append", default=[])
    ap.add_argument("--forbid-text", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    html_path = Path(args.html).resolve()
    if not html_path.is_file():
        print(f"ERROR: file not found: {html_path}", file=sys.stderr)
        return 1

    browser = find_browser(args.browser)
    if not browser:
        msg = "SKIP  browser not found (set CHROME_PATH or pass --browser); render check not executed"
        if args.json:
            print(json.dumps({"pass": not args.require, "skipped": True, "message": msg}, ensure_ascii=False))
        else:
            print(msg)
        return 1 if args.require else 0

    url, work_dir = prepare_url(html_path, browser)
    if args.query:
        url += ("&" if "?" in url else "?") + args.query.lstrip("?")
    profile_dir = tempfile.mkdtemp(prefix="dash-chrome-")
    cmd = [
        browser, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--hide-scrollbars", "--disable-extensions", "--disable-dev-shm-usage",
        "--user-data-dir=" + profile_dir,
        f"--window-size={args.window_size}", f"--virtual-time-budget={args.budget}",
        "--dump-dom", "--enable-logging=stderr", "--log-level=0",
        url,
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120,
                              encoding="utf-8", errors="replace")
    finally:
        shutil.rmtree(profile_dir, ignore_errors=True)
        if work_dir:
            shutil.rmtree(work_dir, ignore_errors=True)
    dom = proc.stdout or ""
    stderr = proc.stderr or ""

    checks: list[tuple[str, bool, str]] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append((name, passed, detail))

    add("dom", bool(dom.strip()), f"{len(dom)} chars of DOM")
    kpi_cards = len(re.findall(r'class="[^"]*\bkpi-card\b', dom))
    add("kpi", kpi_cards >= args.min_kpi, f"{kpi_cards} KPI cards (need >= {args.min_kpi})")
    canvases = len(re.findall(r"<canvas\b", dom, re.I))
    add("canvas", canvases >= args.min_canvas, f"{canvases} canvas elements (need >= {args.min_canvas})")
    rows = len(re.findall(r"<tr\b", dom, re.I)) - len(re.findall(r"<thead\b", dom, re.I))
    add("table", rows >= args.min_table_rows, f"{max(rows, 0)} table rows (need >= {args.min_table_rows})")

    text = visible_text(dom)
    found_bad = [token for token in FORBIDDEN if token in text]
    for token in args.forbid_text:
        if token in text:
            found_bad.append(token)
    add("rendered-text", not found_bad, "clean" if not found_bad else "forbidden: " + ", ".join(found_bad))

    missing = [t for t in args.expect_text if t not in text]
    add("expect-text", not missing, "all present" if not missing else "missing: " + ", ".join(missing))

    console_errors = [line.strip() for line in stderr.splitlines() if ERROR_RE.search(line)]
    add("console", not console_errors, "no errors" if not console_errors else console_errors[0][:300])

    failed = [c for c in checks if not c[1]]
    if args.json:
        print(json.dumps({
            "pass": not failed, "skipped": False, "browser": browser,
            "checks": [{"name": n, "pass": p, "detail": d} for n, p, d in checks],
        }, ensure_ascii=False, indent=2))
    else:
        for name, passed, detail in checks:
            print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")
        print(f"{'PASS' if not failed else 'FAIL'}  {len(failed)} 项不合格 ({html_path.name}, browser={Path(browser).name})")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
