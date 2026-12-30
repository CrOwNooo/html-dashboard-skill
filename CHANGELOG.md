# Changelog

## v0.1.0

首次开源发布。

- `SKILL.md`：通用 HTML 看板技能主文档与 7 阶段工作流
- `references/`：数据契约、设计系统、交互模式、模板改造、交付刷新、质量清单
- `templates/`：6 套通用主题（`theme-tokens.json`）、4 种布局（`layouts.md`）、单文件看板模板
- `tools/`：
  - `build_dashboard.py`：数据 + 主题 + ECharts 内联成单文件 HTML
  - `preflight.py`：占位符/数据岛/引用完整性/外链/内联脚本语法/新鲜度静态闸门
  - `render_check.py`：headless 浏览器渲染检查（KPI、canvas、表格、脏值、控制台错误）
  - `scan_leaks.py`：密钥、平台标识、邮箱、本机路径、内网地址、电话号码扫描
  - `build_theme_preview.py`：全部主题对比预览页
- `examples/sales-overview/`：确定性合成数据的可运行示例
- `tests/` + GitHub Actions CI
- `assets/vendor/`：Apache ECharts 5.5.1（Apache-2.0，含许可证）

说明：本版本已从内部看板工作流中剥离公司名、项目名、内部平台标识、路径与联系方式，示例和主题均为通用内容。
