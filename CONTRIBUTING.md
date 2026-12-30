# Contributing

感谢愿意改进这个技能。请保持它**与公司、数据源、部署平台无关**。

## Clean slate

- 不引入任何真实业务数据、客户名称、内部表名/字段名、内网地址、账号、密钥、Token、真实人名、手机号、邮箱或本机绝对路径。
- 示例数据必须是合成数据（固定随机种子，可确定性重建）。
- 提交前必须通过敏感模式扫描：

```sh
python3 tools/scan_leaks.py
```

如确有需要在文档中展示某模式示例，在该行加注释 `scan-leaks: allow`（仅限文档；不要用于真实密钥）。

## 本地验证

```sh
python3 -m unittest discover -s tests -v
```

测试会覆盖：示例数据可重建且与仓库一致、构建确定性、静态闸门通过、闸门能拦住坏脚本/外链/占位符、敏感扫描、主题预览生成。

可选的真实渲染检查（有 Chrome/Chromium 时）：

```sh
python3 tools/build_dashboard.py --data examples/sales-overview/data.json --out dist/sales-overview.html
python3 tools/render_check.py --html dist/sales-overview.html --min-kpi 4 --min-canvas 2 --min-table-rows 5
```

## 修改规则

- 改模板后必须重新构建示例并跑完整测试；`tools/preflight.py` 的规则变化要在 `references/quality-checklist.md` 同步。
- 新增主题：加到 `templates/theme-tokens.json`，同时更新 `templates/layouts.md` 的选型表与 `SKILL.md` 的主题列表。
- 新增参考文档：在 `SKILL.md` 的“参考文件”表中登记（何时读它）。
- 保持 Python 标准库依赖；如确需第三方库，请先在 Issue 讨论。
- 文本与注释使用中文或中英双语；面向 Agent 的指令用中文短句。

## 提交 PR

1. Fork 并建分支
2. 跑 `python3 tools/scan_leaks.py` 与 `python3 -m unittest discover -s tests -v`
3. 在 PR 描述中说明改动目的、验证结果、是否涉及口径/模板变更
