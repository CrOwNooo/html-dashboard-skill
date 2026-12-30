#!/usr/bin/env python3
"""Build a self-contained HTML dashboard from a JSON data snapshot.

Inlines CSS theme variables, data and ECharts into a single HTML file that can
be opened offline. Standard library only (Python 3.9+).
"""
from __future__ import annotations

import argparse
import glob
import html
import json
import os
import re
import sys
import tempfile
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_TEMPLATE = os.path.join(ROOT, "templates", "dashboard.template.html")
DEFAULT_THEMES = os.path.join(ROOT, "templates", "theme-tokens.json")
DEFAULT_ECHARTS_GLOB = os.path.join(ROOT, "assets", "vendor", "echarts*.min.js")

TOKEN_ORDER = [
    "page_bg", "surface", "card", "card_hover", "border", "border_soft",
    "text_1", "text_2", "text_3", "brand", "brand_2", "brand_soft",
    "on_brand", "accent", "tooltip_bg", "ok", "warn", "bad", "grid",
]


def die(message: str) -> "NoReturn":
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def find_echarts(explicit: str | None) -> str:
    if explicit:
        if not os.path.isfile(explicit):
            die(f"ECharts bundle not found: {explicit}")
        return explicit
    matches = sorted(glob.glob(DEFAULT_ECHARTS_GLOB))
    if not matches:
        die(
            "ECharts bundle missing. Put echarts.min.js under assets/vendor/ "
            "or pass --echarts /path/to/echarts.min.js"
        )
    return matches[0]


def theme_to_css(key: str, theme: dict[str, Any]) -> str:
    tokens = theme.get("tokens")
    if not isinstance(tokens, dict) or not tokens:
        die(f"Theme {key!r} has no tokens")
    lines: list[str] = []
    for name in TOKEN_ORDER:
        if name not in tokens:
            continue
        value = tokens[name]
        if value is None or value == "":
            continue
        lines.append(f"  --{name.replace('_', '-')}: {value};")
    series = tokens.get("series")
    if isinstance(series, list):
        for i, color in enumerate(series, 1):
            lines.append(f"  --series-{i}: {color};")
    # Any extra tokens not in TOKEN_ORDER are passed through as custom properties.
    for name, value in tokens.items():
        if name in TOKEN_ORDER or name == "series":
            continue
        if isinstance(value, (str, int, float)) and value != "":
            lines.append(f"  --{name.replace('_', '-')}: {value};")
    for name in ("radius", "radius_sm", "shadow", "font_sans", "font_mono"):
        value = theme.get(name)
        if value is not None and value != "":
            lines.append(f"  --{name.replace('_', '-')}: {value};")
    tooltip_bg = tokens.get("tooltip_bg") or tokens.get("card")
    if tooltip_bg:
        lines.append(f"  --tooltip-bg: {tooltip_bg};")
    scheme = theme.get("scheme") or ("dark" if key.endswith("-dark") else "light")
    lines.append(f"  --color-scheme: {scheme};")
    return "\n".join(lines)


def replace_once(template: str, marker: str, replacement: str) -> str:
    count = template.count(marker)
    if count != 1:
        die(f"Template must contain {marker!r} exactly once, found {count}")
    return template.replace(marker, replacement)


def build(data_path: str, out_path: str, template_path: str, themes_path: str,
          echarts_path: str | None, theme_key: str | None) -> tuple[str, int, int]:
    try:
        with open(data_path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        die(f"Cannot read data JSON: {exc}")
    if not isinstance(data, dict):
        die("Data JSON must be an object")
    meta = data.get("meta")
    if not isinstance(meta, dict) or not str(meta.get("title", "")).strip():
        die("Data JSON must include a non-empty meta.title")

    try:
        with open(themes_path, encoding="utf-8") as f:
            themes = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        die(f"Cannot read theme file: {exc}")
    theme_map = themes.get("themes") if isinstance(themes, dict) else None
    if not isinstance(theme_map, dict) or not theme_map:
        die("Theme file has no themes")
    selected_key = theme_key or meta.get("theme") or "minimal-light"
    if selected_key not in theme_map:
        die(f"Unknown theme {selected_key!r}; available: {', '.join(sorted(theme_map))}")
    theme_css = theme_to_css(selected_key, theme_map[selected_key])

    try:
        with open(template_path, encoding="utf-8") as f:
            template = f.read()
    except OSError as exc:
        die(f"Cannot read template: {exc}")

    echarts_file = find_echarts(echarts_path)
    try:
        with open(echarts_file, encoding="utf-8") as f:
            echarts_js = f.read()
    except OSError as exc:
        die(f"Cannot read ECharts bundle: {exc}")
    if not echarts_js.strip():
        die("ECharts bundle is empty")
    echarts_js = re.sub(r"</script", r"<\\/script", echarts_js, flags=re.IGNORECASE)

    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    data_json = data_json.replace("</", "<\\/")

    output = template
    output = replace_once(output, "__TITLE__", html.escape(str(meta["title"]), quote=True))
    output = replace_once(output, "/*__THEME_VARS__*/", theme_css)
    output = replace_once(output, "__DATA_JSON__", data_json)
    output = replace_once(output, "__ECHARTS_JS__", echarts_js)

    out_dir = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(out_dir, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".dashboard-", suffix=".tmp", dir=out_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(output)
        os.replace(tmp_path, out_path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise

    rows = data.get("rows") if isinstance(data.get("rows"), list) else []
    return selected_key, len(output.encode("utf-8")), len(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description="Build a single-file HTML dashboard")
    ap.add_argument("--data", required=True, help="Path to data JSON")
    ap.add_argument("--out", required=True, help="Output HTML path")
    ap.add_argument("--template", default=DEFAULT_TEMPLATE, help="Template HTML")
    ap.add_argument("--themes", default=DEFAULT_THEMES, help="Theme token JSON")
    ap.add_argument("--echarts", default=None, help="ECharts minified JS")
    ap.add_argument("--theme", default=None, help="Theme key (default: meta.theme)")
    args = ap.parse_args()
    theme_key, size, rows = build(
        args.data, args.out, args.template, args.themes, args.echarts, args.theme
    )
    print(f"OK {args.out} theme={theme_key} rows={rows} bytes={size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
