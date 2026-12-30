#!/usr/bin/env python3
"""Static quality gate for a self-contained HTML dashboard.

Checks placeholders, embedded data island, key references, offline integrity,
inline JavaScript syntax and optional data freshness. Exit 0 = pass.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.S | re.I)
ATTR_RE = re.compile(r"([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))")
PLACEHOLDERS = [
    "__DATA_JSON__", "__ECHARTS_JS__", "__TITLE__", "/*__THEME_VARS__*/",
]
DOLLAR_RE = re.compile(r"\bDATA\.([A-Za-z_$][\w$]*)")


def parse_attrs(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in ATTR_RE.finditer(text or ""):
        out[m.group(1).lower()] = m.group(2) or m.group(3) or m.group(4) or ""
    return out


def script_blocks(html: str) -> list[tuple[dict[str, str], str]]:
    return [(parse_attrs(attrs), body) for attrs, body in SCRIPT_RE.findall(html)]


def find_data_islands(blocks: list[tuple[dict[str, str], str]]) -> list[str]:
    islands = []
    for attrs, body in blocks:
        if attrs.get("id") == "dashboard-data" and attrs.get("type", "").lower() == "application/json":
            islands.append(body.strip())
    return islands


def check_meta(meta: object) -> list[str]:
    problems = []
    if not isinstance(meta, dict):
        return ["meta 不是对象"]
    if not str(meta.get("title", "")).strip():
        problems.append("meta.title 为空")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(meta.get("data_as_of", "")).strip()):
        problems.append("meta.data_as_of 缺失或不是 YYYY-MM-DD")
    return problems


def refs_in_scripts(blocks: list[tuple[dict[str, str], str]]) -> tuple[str, list[tuple[str, bool]]]:
    chosen = "DATA"
    refs: dict[str, bool] = {}
    for attrs, body in blocks:
        if attrs.get("src"):
            continue
        if attrs.get("type") and not re.search(r"(java|ecma)script|module", attrs["type"], re.I):
            continue
        if len(body) > 300000:
            # Third-party bundles are syntax-checked but not treated as app code.
            continue
        for m in DOLLAR_RE.finditer(body):
            name = m.group(1)
            tail = body[m.end():m.end() + 24]
            head = body[max(0, m.start() - 24):m.start()]
            optional = bool(
                re.match(r"\s*(?:\|\||&&|\?|!==|===|!=|==)", tail)
                or re.search(r"typeof\s+$", head)
            )
            refs[name] = refs.get(name, False) or (not optional)
    return chosen, sorted(refs.items())


def run_node_check(body: str, is_module: bool) -> tuple[bool, str]:
    node = shutil.which("node")
    if not node:
        return False, "未找到 node，可安装 Node.js 18+ 或传 --skip-js-check"
    suffix = ".mjs" if is_module else ".js"
    fd, path = tempfile.mkstemp(suffix=suffix, prefix="dash-check-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(body)
        proc = subprocess.run([node, "--check", path], capture_output=True, text=True, timeout=60)
        if proc.returncode == 0:
            return True, ""
        err = (proc.stderr or proc.stdout or "node --check failed").strip()
        return False, err.splitlines()[0] if err else "node --check failed"
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description="Preflight a single-file HTML dashboard")
    ap.add_argument("--html", required=True)
    ap.add_argument("--max-lag-days", type=int, default=None,
                    help="Enable freshness check against meta.data_as_of")
    ap.add_argument("--allow-stale", action="store_true", help="Freshness lag only warns")
    ap.add_argument("--today", default=None, help="Override today's date for deterministic checks")
    ap.add_argument("--allow-empty", action="append", default=[])
    ap.add_argument("--min-rows", action="append", default=[], help="key=N")
    ap.add_argument("--data-var", default=None, help="Reserved for custom templates")
    ap.add_argument("--skip-meta-check", action="store_true")
    ap.add_argument("--skip-js-check", action="store_true")
    ap.add_argument("--allow-external", action="store_true",
                    help="Allow external script/style/image dependencies")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    results: list[tuple[str, str, str]] = []

    def ok(code: str, msg: str) -> None:
        results.append(("PASS", code, msg))

    def warn(code: str, msg: str) -> None:
        results.append(("WARN", code, msg))

    def fail(code: str, msg: str) -> None:
        results.append(("FAIL", code, msg))

    try:
        html = open(args.html, encoding="utf-8", errors="replace").read()
    except OSError as exc:
        print(f"ERROR: cannot read {args.html}: {exc}", file=sys.stderr)
        return 1

    size_mb = len(html.encode("utf-8")) / 1024 / 1024
    if not html.strip():
        fail("H1", "HTML 文件为空")
    else:
        if not re.match(r"\s*<!doctype html>", html, re.I):
            warn("H1", "缺少 <!DOCTYPE html>")
        if not re.search(r"<meta[^>]+name=[\"']viewport[\"']", html, re.I):
            warn("H1", "缺少 viewport meta，移动端可能缩放异常")
        if not re.search(r"<html[^>]+lang=", html, re.I):
            warn("H1", "<html> 缺少 lang 属性")
        ok("H1", f"HTML {size_mb:.2f} MB")
    if size_mb > 5:
        warn("H2", f"单文件 {size_mb:.2f} MB，超过 5 MB；考虑先聚合数据或减少内联体积")

    residue = [p for p in PLACEHOLDERS if p in html]
    if residue:
        fail("P1", "占位符残留: " + ", ".join(residue))
    else:
        ok("P1", "无占位符残留")

    blocks = script_blocks(html)
    user_blocks: list[tuple[dict[str, str], str]] = []
    for attrs, body in blocks:
        if attrs.get("src"):
            continue
        stype = attrs.get("type", "").lower()
        if stype and not re.search(r"(java|ecma)script|module", stype):
            continue
        if not body.strip():
            continue
        user_blocks.append((attrs, body))

    islands = find_data_islands(blocks)
    data = None
    if len(islands) == 0:
        fail("D1", "未找到 <script id=\"dashboard-data\" type=\"application/json\"> 数据岛")
    elif len(islands) > 1:
        fail("D1", f"数据岛数量为 {len(islands)}，应唯一")
    else:
        try:
            data = json.loads(islands[0])
            if not isinstance(data, dict):
                fail("D1", "数据岛必须是 JSON 对象")
                data = None
            else:
                ok("D1", f"数据岛解析成功，{len(data)} 个顶层键")
        except json.JSONDecodeError as exc:
            fail("D1", f"数据岛 JSON 解析失败: {exc}")

    if isinstance(data, dict):
        if not args.skip_meta_check:
            meta_problems = check_meta(data.get("meta"))
            if meta_problems:
                fail("D2", "；".join(meta_problems))
            else:
                ok("D2", "meta.title 与 meta.data_as_of 存在")

        allow_empty = set(args.allow_empty)
        empty_keys = []
        for key, value in data.items():
            if key in allow_empty:
                continue
            if isinstance(value, (list, dict)) and len(value) == 0:
                if key == "dimensions":
                    warn("D3", "dimensions 为空：将渲染为无维度筛选的看板")
                else:
                    empty_keys.append(key)
        if empty_keys:
            fail("D3", "顶层空数据键: " + ", ".join(sorted(empty_keys)))
        else:
            ok("D3", "顶层数据键均非空")

        for spec in args.min_rows:
            key, _, raw = spec.partition("=")
            value = data.get(key)
            count = len(value) if isinstance(value, (list, dict)) else 0
            try:
                need = int(raw)
            except ValueError:
                fail("D4", f"--min-rows 参数非法: {spec}")
                continue
            if count < need:
                fail("D4", f"{key} 仅 {count} 行，要求 >= {need}")
            else:
                ok("D4", f"{key} {count} 行")

        _var, refs = refs_in_scripts(blocks)
        if refs:
            missing = [k for k, required in refs if required and k not in data]
            optional_missing = [k for k, required in refs if not required and k not in data]
            if missing:
                fail("D5", "页面硬引用但数据岛缺失: " + ", ".join(missing))
            elif optional_missing:
                warn("D5", "软引用缺失（有 null 守卫）: " + ", ".join(optional_missing))
            else:
                ok("D5", f"{len(refs)} 个 DATA.<key> 引用全部存在")
        else:
            warn("D5", "未检测到 DATA.<key> 引用")
    else:
        if not islands:
            fail("D2", "缺少数据岛，跳过 meta 检查")

    if not args.allow_external:
        external = []
        for attrs, _body in blocks:
            if attrs.get("src") and not attrs["src"].startswith("data:"):
                external.append(f"<script src={attrs['src']!r}>")
        # Third-party bundles are inlined JS, not markup: blank script bodies
        # before scanning tags/URLs so string literals in libraries are ignored.
        markup = re.sub(r"<script\b[^>]*>.*?</script\s*>", "<script></script>", html, flags=re.S | re.I)
        for m in re.finditer(r"<(?:img|iframe|audio|video|source)\b([^>]*)>", markup, re.I):
            attrs = parse_attrs(m.group(1))
            src = attrs.get("src")
            if src and not src.startswith("data:"):
                external.append(f"<{m.group(0).split()[0][1:].lower()} src={src!r}>")
        for m in re.finditer(r"<link\b([^>]*)>", markup, re.I):
            attrs = parse_attrs(m.group(1))
            href = attrs.get("href")
            if href and not href.startswith(("data:", "#")):
                external.append(f"<link href={href!r}>")
        if re.search(r"url\(\s*[\"']?https?://", markup, re.I):
            external.append("CSS url(http...)")
        if external:
            fail("O1", "存在外部依赖（单文件应离线可用）: " + "; ".join(external[:6]))
        else:
            ok("O1", "无外部脚本/样式/图片依赖")
        app_code = " ".join(body for attrs, body in blocks
                            if not attrs.get("src") and len(body) <= 300000)
        if re.search(r"\b(?:fetch|XMLHttpRequest|EventSource|WebSocket)\s*\(", app_code):
            warn("O2", "页面包含运行时网络请求；确认离线打开时不会依赖接口")
    else:
        warn("O1", "已允许外部依赖（--allow-external）")

    if args.skip_js_check:
        warn("J1", "已跳过内联脚本语法检查")
    else:
        bad = []
        for idx, (attrs, body) in enumerate(user_blocks):
            is_module = "module" in attrs.get("type", "").lower()
            passed, err = run_node_check(body, is_module)
            if not passed:
                bad.append(f"#{idx}: {err}")
        if bad:
            fail("J1", "内联脚本语法失败: " + " | ".join(bad[:6]))
        else:
            ok("J1", f"{len(user_blocks)} 段内联脚本通过 node --check")

    if args.max_lag_days is not None:
        as_of = None
        if isinstance(data, dict) and isinstance(data.get("meta"), dict):
            raw = str(data["meta"].get("data_as_of", "")).strip()
            try:
                as_of = dt.date.fromisoformat(raw)
            except ValueError:
                pass
        if as_of is None:
            fail("F1", "无法检查新鲜度：meta.data_as_of 缺失或非法")
        else:
            today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
            lag = (today - as_of).days
            if lag < 0:
                warn("F1", f"meta.data_as_of={as_of} 在未来（today={today}）")
            elif lag > args.max_lag_days:
                msg = f"meta.data_as_of={as_of} 滞后 {lag} 天（阈值 {args.max_lag_days}）"
                (warn if args.allow_stale else fail)("F1", msg)
            else:
                ok("F1", f"meta.data_as_of={as_of}，滞后 {lag} 天")

    fails = sum(1 for level, _, _ in results if level == "FAIL")
    warns = sum(1 for level, _, _ in results if level == "WARN")
    if args.json:
        print(json.dumps({
            "file": args.html,
            "pass": fails == 0,
            "fails": fails,
            "warns": warns,
            "results": [{"level": l, "code": c, "msg": m} for l, c, m in results],
        }, ensure_ascii=False, indent=2))
    else:
        for level, code, msg in results:
            print(f"[{level}] {code} {msg}")
        print(f"{'PASS' if fails == 0 else 'FAIL'}  {fails} 项不合格 / {warns} 项提醒")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
