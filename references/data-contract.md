# 数据契约（Data Contract）

看板的质量上限由数据契约决定。先定契约，再写图表。

## 1. 数据结构

模板与构建脚本使用一份 JSON 快照（结构定义见 `templates/dashboard.template.html` 与 `examples/sales-overview/data.json`）：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `meta.title` | string | 是 | 页面标题，也用于 `<title>` |
| `meta.subtitle` | string | 否 | 一句话说明看板范围 |
| `meta.theme` | string | 否 | 主题 key，默认 `minimal-light`；命令行 `--theme` 可覆盖 |
| `meta.data_as_of` | string | 是 | 数据实际截止日，`YYYY-MM-DD`，取自数据本身最晚日期 |
| `meta.generated_at` | string | 否 | 构建时间，`YYYY-MM-DD HH:mm` |
| `meta.source_note` | string | 否 | 数据来源与范围，显示在页脚 |
| `meta.metric_note` | string | 否 | 指标口径一句话，显示在页脚 |
| `dimensions` | array | 是 | 维度定义：`{key,label,options[]}`，用于维度筛选与表头 |
| `metrics` | object | 是 | 指标定义，见下表 |
| `rows` | array | 是 | 展示粒度的数据行；每行含日期、维度字段、指标字段 |
| `dashboard` | object | 是 | 页面配置：`date_field`、`kpis`、`trend`、`breakdown`、`mix`、`table` |

### 指标定义（`metrics.<key>`）

| 字段 | 说明 |
|------|------|
| `label` | 中文/业务标签 |
| `format` | `number` / `currency` / `percent` |
| `prefix` | 货币符号，仅 `currency` 用，如 `¥` |
| `decimals` | 展示小数位，默认 0 |
| `unit` | 单位说明，用于口径文档（不自动拼到数值后） |
| `agg` | `sum`（可加指标）或 `ratio`（比率指标） |
| `numerator` / `denominator` | `agg=ratio` 时必填，指向 `rows` 中的分子/分母字段 |

### 行（`rows[i]`）

- `date`（或 `dashboard.date_field` 指定的字段）：`YYYY-MM-DD` 文本
- 各个维度字段：与 `dimensions[].options` 取值一致，缺失写 `null` 或 `"未标注"` 并在口径中说明
- 各个指标字段：数值类型；比率指标存分子分母字段，由前端按 `sum(分子)/sum(分母)` 重算

## 2. 聚合与口径规则

1. **粒度先定**：一行代表什么必须在交付说明写清（如「日期 × 区域 × 产品线」）。页面只放展示粒度，原始明细留在数据源。
2. **比率不能平均**：先分别汇总分子与分母，再相除；禁止对每日/每行比率取算术平均。
3. **单位唯一**：同一指标在整页只使用一种单位（元 / 万元 / 亿，或统一为元）。取数与展示之间只约定一种单位。
4. **只在展示层取整**：页面展示可四舍五入；分项合计校验用原始精度，容差按业务精度（通常金额 0.01 元或 1 元）。
5. **日期口径**：`data_as_of` 取数据最大日期，不用「今天」冒充；混入未来日期行要排除并在口径说明写明；日切/时区按数据源实际口径，不自行 ±8 小时。
6. **空值语义**：缺失是 `null`，页面显示 `—` 并解释原因；不要写 0 冒充，不要出现 `NaN`。
7. **过滤透明**：含/不含取消单、退款单、测试单、内部账号等，必须在 `meta.metric_note` 或交付说明写清；不确定就回问，不自行假设后静默上线。
8. **占比合计**：分桶占比应约为 100%；出现重复分桶（同一行计入多个桶）先归并到互斥桶再加总。
9. **截断禁止**：为减小体积只能聚合到展示粒度，不能截断明细后仍宣称「全量」。
10. **管道时间列**：若某指标的时间列是写入时间而非事件时间，逐日/逐月会错位；先确认归属键（下单日、核销日、结算日）再聚合。

## 3. 三步自检

在写页面前（或构建前）对数据快照跑一遍：

### 3.1 守恒

- 分项合计（按维度分桶后求和）= 总量
- 区域合计 = 全国合计；产品线合计 = 全站合计
- 占比合计 ≈ 100%

### 3.2 范围

- `min(date)`、`max(date)` 与数据源一致，`data_as_of == max(date)`
- 行数 = 天数 × 维度组合数（或与聚合粒度一致）
- 所有维度字段取值都在 `dimensions[].options` 里（或显式归入「其他/未标注」）

### 3.3 重算

随机抽 2–3 个 KPI，用另一条路径（独立脚本/另一条 SQL）重算并与看板数值比对；差异必须能解释。

最小校验脚本示例：

```python
import json, sys
d = json.load(open("data.json", encoding="utf-8"))
rows = d["rows"]
assert d["meta"]["title"].strip()
assert d["meta"]["data_as_of"] == max(r["date"] for r in rows)
for dim in d["dimensions"]:
    opts = set(dim["options"])
    bad = {r[dim["key"]] for r in rows} - opts
    assert not bad, f"维度 {dim['key']} 出现未声明取值: {bad}"
total_rev = sum(r["revenue"] for r in rows)
by_region = sum(
    sum(r["revenue"] for r in rows if r["region"] == reg)
    for reg in d["dimensions"][0]["options"]
)
assert abs(total_rev - by_region) < 0.01, "分项合计 != 总量"
print("data contract OK", len(rows), "rows", round(total_rev, 2))
```

## 4. 常见数据坑

| 现象 | 根因 | 处理 |
|------|------|------|
| 分项合计 ≠ 总量 | 同一记录被计入多个桶、单位混用、明细被截断 | 互斥分桶、统一单位、不截断 |
| 比率随筛选大幅跳变 | 最新一期天数少、分母未同周期 | 改日均或同周期比较，角标注明「日均」 |
| 某维度出现「实体名+数字」假名字 | 指标字典与实体字典下标空间不一致 | 统一字典并断言 `max(index) < len(dict)` |
| 月度错位一个月 | 用了写入时间而非事件时间 | 改用事件/归属时间列 |
| 金额差几千/几毛 | 取整层级不同（行级 vs 汇总级） | 口径统一，容差写到业务精度 |
| 页面大、加载慢 | 塞入全量明细或 8+ 系列 | 聚合到展示粒度，系列只留前 5，其余归「其他」 |
| 维度枚举缺项导致筛选后空图 | 某数据集未覆盖另一数据集出现的维度组合 | 预检枚举覆盖，缺失项归「其他/未标注」 |

## 5. 交付说明必须写清

- 数据来源与获取方式（文档中不可暴露内部表名/内部地址等敏感信息）
- 数据截止日 `data_as_of` 与覆盖范围
- 行粒度、维度取值域、指标定义（分子/分母/单位/过滤条件）
- 已知缺口、不可计算项、口径变更与与旧版的差异
- 验证方式：守恒、范围、重算样本
