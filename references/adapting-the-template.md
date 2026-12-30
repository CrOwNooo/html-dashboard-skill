# 改造模板（Adapting the Template）

模板 `templates/dashboard.template.html` 是一个可直接运行的最小看板：页头、筛选条、4 个 KPI、两个页签、3 张图、1 张明细表、洞察与页脚。

**永远改模板 + 数据后重新构建，不要手改 `dist/*.html`。**

## 1. 模板里的占位符

| 占位符 | 注入内容 | 备注 |
|--------|----------|------|
| `__TITLE__` | `<title>` 文本（已 HTML 转义） | 来自 `meta.title` |
| `/*__THEME_VARS__*/` | `:root` 里的 CSS 变量 | 根据主题 key 生成 |
| `__DATA_JSON__` | 数据岛屿（`<script id="dashboard-data" type="application/json">`） | 数据里的 `</` 会被转义为 `<\/` |
| `__ECHARTS_JS__` | 内联 ECharts 库 | 默认取 `assets/vendor/echarts*.min.js`，可用 `--echarts` 覆盖 |

构建脚本 `tools/build_dashboard.py` 要求每个占位符在模板中出现且只出现一次。

## 2. 加一张图

1. 在对应页签 `panel-*` 里加卡片：

```html
<article class="card">
  <div class="card-head">
    <div><h2 id="myChartTitle">在看什么</h2><p class="card-sub" id="myChartSubtitle"></p></div>
    <span class="badge">TAG</span>
  </div>
  <div class="chart-wrap" id="myChart" role="img" aria-label="自定义图表"></div>
</article>
```

2. 在脚本里加一个 `buildMyOption(rows, c)`，返回 ECharts option。所有颜色从 `c`（`chartTheme()`）取：`text1/text2/text3/border/grid/tooltipBg/series`。
3. 在对应渲染函数（`renderOverviewCharts` / `renderDetailCharts`）里：

```js
renderChart('myChart', empty ? null : buildMyOption(rows, c), empty);
```

4. 在 `renderDetailCharts` 或 `renderOverviewCharts` 里用 `setText` 更新标题/副标题。
5. 若放在新页签，按第 5 节处理 `tabInited`。
6. 重新构建并跑 `preflight.py` 与 `render_check.py`（必要时加 `--query tab=detail`）。

**空数据分支必须存在**：`renderChart(id, option, empty)` 在 `empty=true` 时会 `clear()` 并显示空状态文字。

## 3. 加指标与 KPI

1. 在数据 `metrics` 里加定义：
   - 可加指标：`{"label":"…","format":"number","decimals":0,"agg":"sum"}`
   - 比率指标：`{"label":"…","format":"percent","decimals":1,"agg":"ratio","numerator":"a","denominator":"b"}`
2. 在 `dashboard.kpis` 里加入 key；KPI 条自动渲染。比率指标的副注会自动显示“分子 ÷ 分母”。
3. 需要自定义 KPI 时，改 `renderKpis` / `kpiSubtext`；保持所有文案用 `textContent`。
4. 若新指标参与表格，把它加入 `dashboard.table.columns`。

## 4. 加维度

- 数据 `dimensions` 里加 `{key,label,options}`；所有维度自动生成 chips、参与过滤、进入表头（若在 `table.group_by` 里）。
- 新维度取值必须全部落在 `options` 里，否则该行在对应 chip 全选/单选逻辑下行为异常（缺失值在渲染时按 `未标注` 处理，建议放入 options 或数据预处理）。
- 维度不多时枚举全组合（每多一个维度组合数翻倍）；超过 3–4 个维度考虑分层或改为页签。

## 5. 加页签

需要同步改 4 处 JS：

1. HTML：新增 `.tab` 按钮（`role="tab"`、`data-tab="xxx"`、`aria-controls="panel-xxx"`）与对应 `<section id="panel-xxx" class="tab-panel" hidden>`。
2. `tabInited`：加入 `xxx: false`。
3. `setActiveTabUI`：循环的页签名数组加入 `'xxx'`。
4. `activateTab`：合法页签名允许 `'xxx'`；以及分派渲染（`renderXxxCharts(getFilteredRows())`）。
5. `boot` 里的 URL 参数解析：允许 `?tab=xxx`。

> 隐藏页签里的图表只能在首次激活时初始化（见 `interaction-patterns.md` §4）；不要一开始就对隐藏容器调用 `echarts.init`。

## 6. 加主题

1. 在 `templates/theme-tokens.json` 的 `themes` 里申请（复制一套最接近的修改）：
   - `tokens` 至少包含 `page_bg/surface/card/card_hover/border/border_soft/text_1/text_2/text_3/brand/brand_2/brand_soft/on_brand/accent/ok/warn/bad/grid/series`
   - 主题级：`radius/radius_sm/shadow/font_sans/font_mono`
   - `series` 建议 8 个色位，普通图表只用前 5
2. 构建时 `--theme <key>` 覆盖 `meta.theme`。
3. 验证：`python3 tools/build_theme_preview.py --out dist/theme-preview.html` 生成全部主题的预览页，用浏览器目视对比。
4. 深色主题必须检查 ECharts 坐标轴/tooltip/legend/饼图描边是否用了 token 颜色；模板已统一从 `chartTheme()` 读取，新增图表必须遵守。
5. 对比度：主文字与页面底 ≥ 4.5:1；品牌底上的文字用 `on_brand`。

## 7. 改数据结构

- 模板默认读取 `rows[i].date`（可通过 `dashboard.date_field` 改名）。
- 如果不用默认结构，直接改脚本里的 `DATA.xxx` 读取处；`preflight.py` 的 D5 会检查 `DATA.<key>` 是否存在于数据岛屿，拓扑变化后要把缺失键补齐或加 null 守卫。
- 永远从 `templates/` 或线上当前版为根模板重建；文本补丁必须幂等（`re.subn(..., count=1)`，连跑两次产物 sha 一致）。
- 连续构建两次比对 sha；任何非确定性（随机排序、时间戳嵌入未固定）都会让每日刷新 diff 噪声。

## 8. 构建确定化

- `generated_at` 凡来自构建时间、会被写入页面的，要么接受每天变化（只影响文件文本，不影响数据），要么使用数据截止日固定串。
- 行排序用稳定键（日期、维度按字典序）；预计算索引的字典（实体名/编码）也先排序再编号；最终整体排序放在编号之后。
- 验收判据：同一批数据连跑两次，两次产物 sha 一致。

## 9. 常见改造错误

| 错误 | 后果 | 正确做法 |
|------|------|----------|
| 直接在 `dist/index.html` 上改 | 下次构建被覆盖 | 改模板或数据后重建 |
| 新增图表没接 `empty` 分支 | 空筛选时残留旧图或报错 | 统一走 `renderChart(id, option, empty)` |
| 新增图表把颜色写死 | 换主题后深色底配深色字 | 从 `chartTheme()` 取色 |
| 新页签没加进 `tabInited` / `setActiveTabUI` | 图表空白或切换后误隐藏 | 同步 4 处 JS |
| 用 `innerHTML +=` 加控件 | 已有控件事件失效 | `createElement` + `appendChild` + 事件委托 |
| 在脚本字符串里写 `</script>` | HTML 提前截断，页面白屏 | 构建时转义，源码中拆分写作 `<\/script` |
