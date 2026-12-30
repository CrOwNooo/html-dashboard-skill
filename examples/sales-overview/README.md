# 示例：经营总览看板

这是本技能的参考实现，全部数据由 `generate.py` 用固定随机种子合成，不包含任何真实业务或个人信息。

## 组成

| 文件 | 说明 |
|------|------|
| `generate.py` | 确定性合成数据生成器（Python 标准库） |
| `data.json` | 生成好的数据快照（日期 × 区域 × 产品线，90 天 × 4 × 3 = 1080 行） |

## 字段与口径

- 维度：`region`（华东 / 华北 / 华南 / 西部）、`product`（基础版 / 专业版 / 企业版）
- `orders`：订单数（单）
- `revenue`：收入（元）= 订单数 × 成交单价
- `gross_profit`：毛利（元）= 收入 × 毛利率
- 比率指标（前端按筛选后行重算，**不是**行比率均值）：
  - `gross_margin` = `gross_profit` ÷ `revenue`
  - `unit_price` = `revenue` ÷ `orders`
- `meta.data_as_of`：2026-12-29（数据最晚日期）

## 重新生成与构建

```sh
python3 examples/sales-overview/generate.py
python3 tools/build_dashboard.py \
  --data examples/sales-overview/data.json \
  --out dist/sales-overview.html
python3 tools/preflight.py --html dist/sales-overview.html \
  --today 2026-12-30 --max-lag-days 7 --min-rows rows=1000
python3 tools/render_check.py --html dist/sales-overview.html \
  --min-kpi 4 --min-canvas 2 --min-table-rows 5
```

连续运行 `generate.py` 两次会得到逐字节相同的数据；连续构建两次也会得到逐字节相同的 HTML（构建确定化）。

## 演示了哪些能力

- 日期范围（近 7 / 30 / 90 天 / 全部）+ 自定义起止日期
- 维度筛选 chips（区域、产品线）
- 4 个 KPI（含比率指标加权重算）
- 两个页签（`?tab=detail` 深链）与 3 张 ECharts 图表（折线、柱状、环图）
- 区域 × 产品线明细表 + 合计行
- 动态洞察、空状态、响应式与打印样式
- 单文件离线交付（ECharts、数据、样式全部内联）

## 改造为真实数据看板

1. 按 `references/data-contract.md` 写你自己的取数脚本，输出同结构的 JSON。
2. 修改 `dashboard` 配置（标题、KPI 列表、图表维度/指标、表格分组）。
3. 运行构建与两道闸门；按 `references/quality-checklist.md` 逐项验收。
