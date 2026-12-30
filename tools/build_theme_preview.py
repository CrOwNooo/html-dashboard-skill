#!/usr/bin/env python3
"""Render all themes from templates/theme-tokens.json into one preview HTML."""
from __future__ import annotations

import argparse
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_THEMES = os.path.join(ROOT, "templates", "theme-tokens.json")
DEFAULT_OUT = os.path.join(ROOT, "dist", "theme-preview.html")

KPIS = [("收入", "¥1,284,300", "示例区间 · 日均 ¥14,270"),
        ("订单数", "4,812", "示例区间 · 日均 53"),
        ("毛利率", "46.2%", "毛利 ÷ 收入"),
        ("客单价", "¥266.9", "收入 ÷ 订单数")]
BARS = [("华东", 84, "34%"), ("华北", 62, "25%"), ("华南", 55, "22%"), ("西部", 46, "19%")]


def css_vars(theme: dict, dark: bool) -> str:
    tokens = theme["tokens"]
    lines = []
    for key, value in tokens.items():
        if isinstance(value, list):
            for i, color in enumerate(value, 1):
                lines.append(f"      --series-{i}: {color};")
        else:
            lines.append(f"      --{key.replace('_', '-')}: {value};")
    for key in ("radius", "radius_sm", "shadow", "font_sans", "font_mono"):
        lines.append(f"      --{key.replace('_', '-')}: {theme.get(key, '')};")
    lines.append(f"      --color-scheme: {'dark' if dark else 'light'};")
    return "\n".join(lines)


def card_block(key: str, theme: dict) -> str:
    tokens = theme["tokens"]
    dark = key.endswith("-dark")
    kpis = "".join(
        f'<div class="kpi"><div class="kl">{html.escape(a)}</div>'
        f'<div class="kv">{html.escape(b)}</div><div class="ks">{html.escape(c)}</div></div>'
        for a, b, c in KPIS
    )
    bars = "".join(
        f'<div class="row"><span class="rn">{html.escape(n)}</span>'
        f'<span class="rb"><i style="width:{w}%"></i></span><span class="rp">{p}</span></div>'
        for n, w, p in BARS
    )
    swatches = "".join(
        f'<i class="sw" style="background:{html.escape(c)}" title="{html.escape(c)}"></i>'
        for c in tokens.get("series", [])
    )
    style = f"#{key} .stage {{\n{css_vars(theme, dark)}\n    }}"
    return f"""<style>{style}</style>
<section class="wrap" id="{key}">
  <div class="whead">
    <div>
      <h2>{html.escape(theme['name'])} <code>{key}</code></h2>
      <p class="tag">{html.escape(theme.get('tagline', ''))}</p>
      <p class="src">适用：{html.escape(' / '.join(theme.get('scene', [])))}</p>
    </div>
    <div class="sws">{swatches}</div>
  </div>
  <div class="stage">
    <div class="bh"><b>示例看板</b><span>数据截止 2026-12-29</span></div>
    <div class="kpis">{kpis}</div>
    <div class="tabs"><span class="on">① 经营总览</span><span>② 结构与明细</span></div>
    <div class="cards">
      <div class="card">
        <div class="ch"><b>每日收入趋势</b><small>示例趋势说明</small></div>
        <div class="chart"><i style="height:38%"></i><i style="height:52%"></i><i style="height:44%"></i><i style="height:66%"></i><i style="height:58%"></i><i style="height:74%"></i><i style="height:81%"></i><i style="height:70%"></i></div>
      </div>
      <div class="card">
        <div class="ch"><b>区域收入对比</b><small>按区域汇总</small></div>
        <div class="rows">{bars}</div>
      </div>
    </div>
    <div class="bfoot">数据来源：合成示例数据｜口径：示例口径｜{ '深色主题' if dark else '浅色主题' }</div>
  </div>
</section>"""


PAGE_CSS = """* { margin:0; padding:0; box-sizing:border-box; }
body { background:#EEF1F5; color:#1A1A2E; font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif; padding:32px 28px 56px; }
.page-h { max-width:1180px; margin:0 auto 26px; }
.page-h h1 { font-size:24px; margin-bottom:8px; }
.page-h p { font-size:13px; color:#5A6478; line-height:1.7; }
.wrap { max-width:1180px; margin:0 auto 30px; background:#fff; border:1px solid #DFE5EE; border-radius:10px; padding:18px 20px 20px; }
.whead { display:flex; justify-content:space-between; align-items:flex-start; gap:16px; margin-bottom:12px; }
.whead h2 { font-size:17px; }
.whead h2 code { font-size:12px; background:#F0F3F8; color:#4A5568; padding:2px 6px; border-radius:4px; font-weight:400; margin-left:6px; }
.tag { font-size:13px; color:#2A3142; margin-top:5px; }
.src { font-size:12px; color:#7B8699; margin-top:4px; }
.sws { display:flex; gap:4px; flex-wrap:wrap; max-width:260px; justify-content:flex-end; }
.sw { width:16px; height:16px; border-radius:3px; display:block; border:1px solid rgba(0,0,0,.08); }
.stage { border-radius:8px; padding:14px; background:var(--page-bg); color:var(--text-1); font-family:var(--font-sans); }
.bh { display:flex; justify-content:space-between; align-items:baseline; margin-bottom:12px; }
.bh b { font-size:15px; margin-right:10px; }
.bh span { font-size:11px; color:var(--text-3); }
.kpis { display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-bottom:12px; }
.kpi { background:var(--card); border:1px solid var(--border); border-radius:var(--radius); padding:12px 14px; box-shadow:var(--shadow); }
.kl { font-size:11px; color:var(--text-2); margin-bottom:6px; }
.kv { font-size:20px; font-weight:700; color:var(--text-1); font-variant-numeric:tabular-nums; font-family:var(--font-mono); }
.ks { font-size:10px; color:var(--text-3); margin-top:5px; }
.tabs { display:flex; gap:4px; background:var(--surface); border:1px solid var(--border); border-radius:var(--radius-sm); padding:4px; margin-bottom:12px; }
.tabs span { flex:1; text-align:center; font-size:12px; color:var(--text-2); padding:6px 0; border-radius:calc(var(--radius-sm) - 1px); }
.tabs span.on { background:var(--brand-soft); color:var(--brand-2); font-weight:600; }
.cards { display:grid; grid-template-columns:1.15fr 1fr; gap:12px; }
.card { background:var(--card); border:1px solid var(--border); border-radius:var(--radius); padding:12px 14px; box-shadow:var(--shadow); }
.ch { margin-bottom:10px; }
.ch b { font-size:13px; color:var(--text-1); }
.ch small { display:block; font-size:11px; color:var(--text-3); margin-top:3px; }
.chart { display:flex; align-items:flex-end; gap:7px; height:96px; border-bottom:1px solid var(--grid); padding-bottom:2px; }
.chart i { flex:1; background:var(--series-1); opacity:.85; border-radius:2px 2px 0 0; }
.chart i:nth-child(2n) { background:var(--series-2); opacity:.7; }
.rows { display:flex; flex-direction:column; gap:9px; }
.row { display:grid; grid-template-columns:74px 1fr 34px; align-items:center; gap:8px; font-size:11px; color:var(--text-2); }
.rb { height:7px; background:var(--border-soft); border-radius:4px; overflow:hidden; display:block; }
.rb i { display:block; height:100%; background:var(--series-1); border-radius:4px; }
.rp { text-align:right; color:var(--text-3); font-variant-numeric:tabular-nums; }
.bfoot { margin-top:12px; font-size:10px; color:var(--text-3); }
@media (max-width:860px) { .kpis { grid-template-columns:repeat(2,1fr); } .cards { grid-template-columns:1fr; } }
"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Build theme preview HTML")
    ap.add_argument("--themes", default=DEFAULT_THEMES)
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()
    with open(args.themes, encoding="utf-8") as f:
        config = json.load(f)
    themes = config.get("themes") or {}
    if not themes:
        raise SystemExit("ERROR: no themes found")
    blocks = "\n".join(card_block(key, theme) for key, theme in themes.items())
    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>主题预览</title>
<style>
{PAGE_CSS}
</style></head>
<body>
<div class="page-h">
  <h1>主题预览</h1>
  <p>共 {len(themes)} 套主题：{html.escape(' / '.join(themes.keys()))}。选定主题后构建时传 <code>--theme &lt;key&gt;</code>，或写入数据 <code>meta.theme</code>。</p>
</div>
{blocks}
</body></html>
"""
    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print(f"OK {args.out} themes={len(themes)} bytes={len(page.encode('utf-8'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
