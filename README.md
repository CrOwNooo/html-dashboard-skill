# HTML Dashboard Skill

[![CI](https://github.com/CrOwNooo/html-dashboard-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/CrOwNooo/html-dashboard-skill/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

一个与公司、数据源、部署平台解耦的开源 Agent Skill：把任意数据集做成**自包含、可交互、可验证**的单文件 HTML 看板。

- **输入**：一份结构化数据 + 想回答的业务问题
- **输出**：一个离线可打开的 `.html`（图表库、数据、样式全部内联）
- **自带**：数据契约、主题与布局、构建脚本、交付前质量闸门、可选每日刷新方案

## 快速开始

前置：Python 3.9+、Node.js 18+；可选 Chrome/Chromium 做真实渲染检查。

```sh
git clone https://github.com/CrOwNooo/html-dashboard-skill.git && cd html-dashboard-skill

# 1. 用合成数据构建示例看板（输出到 dist/）
python3 tools/build_dashboard.py \
  --data examples/sales-overview/data.json \
  --out dist/sales-overview.html

# 2. 交付前静态闸门
python3 tools/preflight.py --html dist/sales-overview.html \
  --max-lag-days 7 --allow-stale

# 3. 真实浏览器渲染检查（找不到浏览器时 SKIP；--require 强制）
python3 tools/render_check.py --html dist/sales-overview.html \
  --min-canvas 2 --expect-text "经营总览"

# 4. 敏感信息扫描
python3 tools/scan_leaks.py
```

## 作为 Agent Skill 使用

把本仓库作为 skill 目录挂载，或让 Agent 先读 [SKILL.md](SKILL.md)，按任务需要再读 `references/`。

核心工作流：`澄清问题 → 数据契约 → 选布局与主题 → 构建单文件 → 质量闸门 → 交付 → 可选每日刷新`。

## 目录

| 路径 | 内容 |
|------|------|
| `SKILL.md` | Agent 主指令与完整工作流 |
| `references/` | 数据契约、设计系统、交互、交付刷新、质量清单 |
| `templates/` | 6 套主题 token、4 种布局、可直接改造的看板模板 |
| `tools/` | 构建、静态闸门、渲染检查、敏感信息扫描 |
| `examples/sales-overview/` | 全合成数据的可运行示例 |
| `tests/` + `.github/workflows/` | 自测与 CI |

## 设计原则

1. **问题驱动**：先确定看板回答哪 3–5 个问题，再选图表。
2. **数据先行**：先说清口径、单位、截止日，再做视觉。
3. **单文件交付**：离线可开，无外部脚本、字体、接口依赖。
4. **可验证**：静态闸门 + 浏览器渲染检查 + 目视截图，缺一不算完成。
5. **可刷新**：在线看板必须明确刷新方式、失败告警与停用路径；静态快照要明确标注。

## 示例

[sales-overview/data.json](examples/sales-overview/data.json) 是确定性随机生成的合成数据（区域 × 产品线 × 日），不包含任何真实业务或个人信息。

## License

本项目代码与文档采用 [MIT License](LICENSE)。内嵌的 Apache ECharts 采用 Apache-2.0，见 [assets/vendor/LICENSE.echarts.txt](assets/vendor/LICENSE.echarts.txt)。
