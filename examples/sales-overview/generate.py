#!/usr/bin/env python3
"""Generate deterministic synthetic data for the sales-overview example.

All figures are fabricated with a fixed seed. No real business data is used.
Run from anywhere: python3 examples/sales-overview/generate.py
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data.json")
SEED = 20261230
START = dt.date(2026, 10, 1)
DAYS = 90
REGIONS = ["华东", "华北", "华南", "西部"]
PRODUCTS = ["基础版", "专业版", "企业版"]
BASE_ORDERS = {("华东", "基础版"): 38, ("华东", "专业版"): 22, ("华东", "企业版"): 9,
               ("华北", "基础版"): 30, ("华北", "专业版"): 18, ("华北", "企业版"): 8,
               ("华南", "基础版"): 34, ("华南", "专业版"): 21, ("华南", "企业版"): 7,
               ("西部", "基础版"): 16, ("西部", "专业版"): 9, ("西部", "企业版"): 3}
UNIT_PRICE = {"基础版": 129.0, "专业版": 399.0, "企业版": 1299.0}
BASE_MARGIN = {"基础版": 0.42, "专业版": 0.48, "企业版": 0.55}
REGION_FACTOR = {"华东": 1.06, "华北": 1.0, "华南": 1.02, "西部": 0.94}


def main() -> None:
    rng = random.Random(SEED)
    rows = []
    for i in range(DAYS):
        day = START + dt.timedelta(days=i)
        date_str = day.isoformat()
        weekend = 1.16 if day.weekday() >= 5 else 1.0
        trend = 1.0 + 0.12 * i / DAYS
        for region in REGIONS:
            for product in PRODUCTS:
                base = BASE_ORDERS[(region, product)]
                season = 1.0 + 0.04 * math.sin(i / 7.0 * math.pi)
                orders = max(1, round(base * weekend * trend * season * rng.uniform(0.88, 1.12)))
                price = UNIT_PRICE[product] * rng.uniform(0.97, 1.03)
                revenue = round(orders * price, 2)
                margin = BASE_MARGIN[product] * REGION_FACTOR[region] * rng.uniform(0.94, 1.04)
                gross_profit = round(revenue * margin, 2)
                rows.append({
                    "date": date_str,
                    "region": region,
                    "product": product,
                    "revenue": revenue,
                    "orders": orders,
                    "gross_profit": gross_profit,
                })
    data = {
        "meta": {
            "title": "经营总览 · 示例看板",
            "subtitle": "按区域与产品线查看收入、订单与毛利表现（合成示例数据）",
            "theme": "minimal-light",
            "data_as_of": max(r["date"] for r in rows),
            "generated_at": "2026-12-30 08:00",
            "source_note": "合成数据（examples/sales-overview/generate.py，固定随机种子）",
            "metric_note": "收入=订单数×成交单价；毛利率=毛利÷收入；客单价=收入÷订单数；末行合计为加权口径。",
        },
        "dimensions": [
            {"key": "region", "label": "区域", "options": REGIONS},
            {"key": "product", "label": "产品线", "options": PRODUCTS},
        ],
        "metrics": {
            "revenue": {"label": "收入", "format": "currency", "prefix": "¥", "decimals": 0, "agg": "sum", "unit": "元"},
            "orders": {"label": "订单数", "format": "number", "decimals": 0, "agg": "sum", "unit": "单"},
            "gross_profit": {"label": "毛利", "format": "currency", "prefix": "¥", "decimals": 0, "agg": "sum", "unit": "元"},
            "unit_price": {"label": "客单价", "format": "currency", "prefix": "¥", "decimals": 1, "agg": "ratio", "numerator": "revenue", "denominator": "orders", "unit": "元/单"},
            "gross_margin": {"label": "毛利率", "format": "percent", "decimals": 1, "agg": "ratio", "numerator": "gross_profit", "denominator": "revenue"},
        },
        "rows": rows,
        "dashboard": {
            "date_field": "date",
            "kpis": ["revenue", "orders", "gross_margin", "unit_price"],
            "trend": {"title": "每日收入趋势", "subtitle": "全区域 × 全产品线，按日汇总", "metric": "revenue"},
            "breakdown": {"title": "区域收入对比", "subtitle": "按区域汇总当前筛选区间收入", "dimension": "region", "metric": "revenue"},
            "mix": {"title": "产品线收入结构", "subtitle": "各产品线收入占比", "dimension": "product", "metric": "revenue"},
            "table": {"title": "区域 × 产品线明细", "subtitle": "按收入降序，末行为合计", "group_by": ["region", "product"], "columns": ["revenue", "orders", "gross_profit", "gross_margin", "unit_price"]},
        },
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(dump(data))
    print(f"OK {OUT} rows={len(rows)}")


def dump(data: dict) -> str:
    parts = ["{"]
    keys = list(data.keys())
    for i, key in enumerate(keys):
        comma = "," if i < len(keys) - 1 else ""
        value = data[key]
        if key == "rows":
            parts.append('  "rows": [')
            for j, row in enumerate(value):
                rcomma = "," if j < len(value) - 1 else ""
                parts.append("    " + json.dumps(row, ensure_ascii=False, separators=(",", ":")) + rcomma)
            parts.append("  ]" + comma)
        else:
            text = json.dumps(value, ensure_ascii=False, indent=2)
            lines = text.splitlines()
            parts.append(f'  "{key}": ' + lines[0])
            for line in lines[1:]:
                parts.append("  " + line)
            parts[-1] += comma
    parts.append("}")
    return "\n".join(parts) + "\n"


if __name__ == "__main__":
    main()
