#!/usr/bin/env python3
"""Scan a repository for credentials, local paths, private hosts and unknown URLs.

This is a hygiene gate, not a replacement for review. Rules are intentionally
company-agnostic. Exit 0 = no findings.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from urllib.parse import urlparse

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", "dist", "build", "assets/vendor"}
SKIP_FILES = {"tools/scan_leaks.py"}
TEXT_EXT = {
    ".md", ".txt", ".html", ".htm", ".css", ".js", ".mjs", ".cjs", ".json",
    ".py", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".sh", ".bat", ".ps1",
    ".csv", ".tsv", ".xml", ".svg", ".gitignore", "", ".gitattributes",
}
ALLOWED_HOSTS = {
    "github.com", "www.github.com", "img.shields.io", "opensource.org",
    "www.opensource.org", "www.apache.org", "echarts.apache.org",
    "www.w3.org", "example.com", "www.example.com", "example.org",
    "localhost", "127.0.0.1",
}


@dataclass
class Rule:
    code: str
    pattern: re.Pattern[str]
    message: str


RULES = [
    Rule("SECRET_KEY", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key block"),
    Rule("SECRET_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "cloud access key id"),
    Rule("SECRET_KEY", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "GitHub token"),
    Rule("SECRET_KEY", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "GitHub fine-grained token"),
    Rule("SECRET_KEY", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "API secret key"),
    Rule("SECRET_KEY", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "chat workspace token"),
    Rule("SECRET_KEY", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "API key"),
    Rule("PLATFORM_ID", re.compile(r"\b(?:ou|oc|om|cli|app|tbl|base)_[A-Za-z0-9]{10,}\b"),
         "platform-style identifier"),
    Rule("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "email address"),
    Rule("LOCAL_PATH", re.compile(r"/home/[A-Za-z0-9._-]+/"), "local absolute path"),
    Rule("LOCAL_PATH", re.compile(r"/Users/[A-Za-z0-9._-]+/"), "local absolute path"),
    Rule("LOCAL_PATH", re.compile(r"/mnt/[a-z]/[A-Za-z0-9._-]+/"), "mounted local path"),
    Rule("LOCAL_PATH", re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+\\"), "Windows user path"),
    Rule("PRIVATE_IP", re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"),
         "private network address"),
    Rule("PHONE", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "possible mobile phone number"),
]
URL_RE = re.compile(r"https?://[^\s\"'<>)\]]+")


def is_text_path(rel: str) -> bool:
    name = os.path.basename(rel)
    if name.startswith(".gitignore") or name in (".gitignore", ".gitattributes"):
        return True
    ext = os.path.splitext(name)[1].lower()
    return ext in TEXT_EXT


def iter_files(root: str):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            full = os.path.join(base, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if rel in SKIP_FILES:
                continue
            if rel.startswith("assets/vendor/"):
                continue
            if not is_text_path(rel):
                continue
            yield full, rel


def scan(root: str) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    for full, rel in iter_files(root):
        try:
            with open(full, encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:
            continue
        for lineno, line in enumerate(lines, 1):
            if "scan-leaks: allow" in line:
                continue
            for rule in RULES:
                for m in rule.pattern.finditer(line):
                    findings.append({
                        "rule": rule.code, "path": rel, "line": lineno,
                        "column": m.start() + 1, "match": m.group(0),
                        "message": rule.message,
                    })
            for m in URL_RE.finditer(line):
                url = m.group(0).rstrip(".,;")
                host = (urlparse(url).hostname or "").lower()
                if host not in ALLOWED_HOSTS:
                    findings.append({
                        "rule": "URL_HOST", "path": rel, "line": lineno,
                        "column": m.start() + 1, "match": url,
                        "message": f"non-whitelisted host: {host or 'unknown'}",
                    })
    return findings


def main() -> int:
    ap = argparse.ArgumentParser(description="Scan repository for sensitive patterns")
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    findings = scan(os.path.abspath(args.root))
    if args.json:
        print(json.dumps({"findings": findings, "count": len(findings)}, ensure_ascii=False, indent=2))
    else:
        for f in findings:
            print(f"[FAIL] {f['rule']} {f['path']}:{f['line']}:{f['column']} "
                  f"{f['message']} -> {f['match']}")
        print(f"{'FAIL' if findings else 'PASS'}  {len(findings)} 项敏感模式命中")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
