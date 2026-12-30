# 设计系统（Design System）

本文件回答“怎么画”：图表选择、数字格式、配色、字体、控件、响应式与可访问性。

## 1. 图表选择

| 数据形态 | 图表类型 | ECharts type | 备注 |
|----------|----------|--------------|------|
| 日期 × 指标 | 折线图 | `line` | 时序 X 轴必须显示日期刻度 |
| 分类 × 数值 | 柱状图 | `bar` | 固定排序（降序或业务顺序） |
| 部分 × 整体 | 饼图/环图 | `pie` | 类别 ≤ 6；超过则合并小类为「其他」 |
| 来源 → 目标 × 流量 | 桑基图 | `sankey` | 必须无环（DAG）；需要完整构建含 sankey 模块 |
| 多指标时序 | 多轴折线图 | `line` + `yAxisIndex` | 不同量纲才用双轴，并在单位中标注 |
| 排名（项数多） | 横向柱状图 | `bar`（x/y 互换） | Top N，余下合并或省略并注明 |
| 转化步骤 | 漏斗图 | `funnel` | 第 N 环为逐级交集人数，后环不得大于前环 |
| 矩阵/热力/状态表 | 纯 HTML 表格 | — | 不依赖图表库，`<td>` 背景色 + `title` |

判断顺序：先看数据是「随时间」「比大小」「看占比」「看流转」还是「看矩阵」。不要把所有数据画成柱状图。

### 每张图的视觉标准

- 标题说明**在看什么**（“每日收入趋势”），不写表名（“dwd_xxx 数据”）。
- 时序图 X 轴保留日期刻度；分类轴顺序固定，不随数据插入顺序漂移。
- hover 显示精确值；tooltip 内含单位与口径提示。
- 空数据时显示明确空状态（“当前筛选无数据” / “数据未就绪（截止 xx）”），不能留白图或报错。
- 系列色 ≤ 5 种；更多系列先合并小类为「其他」。
- 颜色不能是唯一区分通道：同时给图例、标签、线型或形状。
- 深色主题下同步设置 `axisLine` / `axisLabel` / `splitLine` / `tooltip` / `legend` 颜色；只改页面背景等于没做完。

### 桑基图注意事项

- 页面流转数据天然可能有环，ECharts 遇到环会抛错并中断后续渲染；需先用拓扑排序删除最小流量边。
- 节点名必须唯一；同实体多行先按实体聚合。
- 每个图的 `setOption` 单独包 `try/catch`，一张图失败不拖垮其余。

## 2. 数字格式

- 单位、精度、千位分隔符选定后，**指标卡、坐标轴、tooltip、表格全页一致**。
- 百分比在 tooltip 或页脚注明分母口径。
- 所有数字加 `font-variant-numeric: tabular-nums;`，避免刷新后数字宽度跳动。
- 空值显示 `—`，不显示 `NaN`、`undefined`、`0`。
- 排行榜/表格按指标降序；并列时用第二排序键保证顺序稳定。

## 3. 字体与间距

- 最多 2 种字族（正文 + 等宽数字），3–4 种字重，3–6 种字号。
- 字族必须含系统兜底（`system-ui`, `-apple-system`, `'PingFang SC'`, `'Microsoft YaHei'`, `sans-serif`），不依赖本机安装的特定字体。
- 行高 1.4–1.7；间距走 8pt 网格：8 / 16 / 24 / 32 / 48 / 64 px。
- 卡片圆角、阴影从主题 token 取，不逐页写死。

## 4. 配色

- 只用一套主题（`templates/theme-tokens.json`），同一批看板不混用深浅。
- 主文字与背景对比度 ≥ 4.5:1；次要文字 ≥ 3:1（大字号可用 3:1）。
- 语义色：`ok` 正向、`warn` 警示、`bad` 负向；默认“正绿负红”，若受众要求“红涨绿跌”必须在设计说明中写明。
- 红绿色盲校验：仅靠颜色区分的图表，同时用标签、形状或排序辅助。
- 系列色按 `series` 顺序取用，仅取前 5 个用于普通图表；更多分类先合并。
- 主题切换时：CSS 变量 + ECharts 配置（坐标轴、网格、tooltip、legend、饼图描边）要一起换。

## 5. 表单控件

严禁裸原生控件直接出现在看板上：

1. `<select>` 重置原生外观：`-webkit-appearance:none; appearance:none;`，背景自绘 SVG 箭头（data URI），不要依赖系统箭头。
2. 选择器写 `.sel select` 而不是 `td.sel select` / `th.sel select`；控件可能被放在 `th`、`td`、`div` 任意位置。
3. `select` / `input` 的 `font-family` 必须 `inherit`；`input` 显式写 `font-size`。
4. 宽度 `auto` / `min-width`，不要 `width:100%` 拉满整列；绑定 `title` 显示全文，`text-overflow:ellipsis` 防溢出。
5. 选项文案不要带字段名前缀；字段名放上方 `.sel-lb` 小标签。
6. hover / focus / active 必须有可见反馈；`focus-visible` 使用品牌色描边或焦点环。
7. 日历控件（`input[type=date]`）值必须是 `YYYY-MM-DD`，否则浏览器判为非法值导致筛选为空。

```css
.sel select{
  -webkit-appearance:none; -moz-appearance:none; appearance:none;
  font-family:inherit; font-size:12px; color:var(--text-2);
  background-color:var(--card);
  background-image:url("data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%2364748B' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E");
  background-repeat:no-repeat; background-position:right 9px center;
  border:1px solid var(--border); border-radius:var(--radius-sm);
  padding:5px 26px 5px 10px; cursor:pointer;
}
```

## 6. 布局与响应式

- 五个断点：480 / 768 / 1024 / 1440 / 1920；任何断点下不横向溢出、不重叠。
- KPI 条：桌面 4 列；≤760px 变 2 列；≤420px 可 1 列。
- 双栏卡片：≤1024px 变单栏。
- 图表容器固定高度（大 320–360px / 小 240–280px），不靠内容撑高。
- sticky 筛选条仅桌面启用；移动端改为静态，避免占用半屏。
- 打印时隐藏筛选条与页签、展开全部面板（`@media print`）。

## 7. 可访问性

- 每个图表容器：`role="img"` + `aria-label` 说明主题；或提供同数据表格作为替代。
- 页签：`role="tablist"` / `role="tab"` / `role="tabpanel"`、`aria-selected`、`aria-controls`；支持左右方向键、Home/End 切换。
- 可交互控件有 `aria-label`、`aria-pressed`（chips）；焦点可见。
- 不用颜色作为唯一信息载体；状态除颜色外还有文字/图标。
- 字号不随视口缩放小于 11px（辅助信息最小 10.5px）；正文 ≥ 13px。
- 动效克制，保留 ECharts 默认 `animationDuration: 300` 即可；如需可加 `prefers-reduced-motion` 关闭动画。
