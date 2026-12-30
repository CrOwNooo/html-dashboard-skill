# 交付、发布与每日刷新（Delivery & Refresh）

本文件面向“在线看板 + 定时更新”场景。静态快照（一次性 HTML 文件）可跳过第 2–6 节，但必须在交付说明中明确写“静态快照，不自动刷新”。

本技能不绑定具体平台：发布、调度、通知都通过你所在环境的适配层实现。下面给出通用流程与伪代码接口。

## 1. 交付物

- `dashboard.html`：单文件，离线可打开
- 数据快照：`data.json` + 生成脚本/命令
- 构建与检查记录：`preflight.py`、`render_check.py` 输出，人工目视结论
- 口径说明：来源、截止日、粒度、指标定义、单位、已知缺口
- 刷新说明（如适用）：调度方式、脚本路径、失败告警去向、停用/恢复方式

## 2. 刷新流水线（固定顺序）

```text
取数 fetch()
  → 口径校验 validate()      # 守恒、行数、日期范围、维度取值
  → 原子写入 data.json       # 临时文件 + rename
  → 构建 build_dashboard.py
  → 静态闸门 preflight.py
  → 渲染检查 render_check.py
  → 发布 publish()
  → 回读校验 verify_published()
  → 记录台账 record() + 通知 notify()
```

硬规则：

1. **任一步失败即中止**，不发布半成品，线上继续保留上一版。
2. 数据校验失败（空数据、行数骤降、分项合计不等于总量、日期后退）不得用“重试”掩盖；应告警并人工排查。
3. 只有网络类偶发失败（超时、5xx、限流）才重试，采用退避（如 2s / 5s / 15s，最多 3 次）。
4. 数据写入用临时文件 + `os.replace`，避免半截 JSON。
5. 发布前确认静态闸门退出码 0；`--allow-stale` 只用于数据本身尚未落库的已知情况，需在台账写明原因。

## 3. 适配器接口（伪代码）

不同环境实现这些函数即可，流水线主体不变：

```python
# adapters/<your_env>.py
def fetch_data(since: str, until: str) -> dict: ...      # 返回符合数据契约的 JSON dict
def publish(html_dir: str, app_id: str) -> str: ...     # 返回 release_id 或页面 URL
def verify_published(app_id: str) -> bool: ...          # 回读并校验线上产物
def notify(message: str) -> None: ...                   # 发到约定的告警渠道
def schedule(name: str, cron: str, cmd: str) -> None: ...  # 注册定时任务
def online_snapshot(app_id: str) -> bytes: ...          # 导出线上当前版（防覆盖守卫用）
```

调度器的选择：cron / systemd timer / CI schedule / 平台定时任务均可，只需保证：

- 用 `flock` 或等价单实例锁
- 显式设置环境（PATH、凭据、代理、时区），不依赖交互式 shell 环境
- 固定投告警到可被看到的渠道

## 4. 防覆盖守卫（在线版本有人工编辑时）

如果目标发布平台允许人工在线编辑，自动刷新绝不能整页覆盖：

1. **模板 = 线上当前版**：刷新第一步导出线上当前版，以它为模板，只替换数据块/数据岛；禁止用历史快照或本地旧基线当模板。
2. **变更检测**：发布前把线上当前版与“我方上次发布产物”的哈希比对：
   - 不一致 ⇒ 有人在线改过 ⇒ **中止发布并告警**，等合并（或只替换数据不碰人工改动区域）
   - 首次无基准可放行，但发布后必须回读并保存新基准
3. **发布后回读**：重新导出线上产物，与本次构建逐字节（或对关键文件 md5）比对，同时再跑一遍 `preflight.py`。
4. 回读时机：确认发布状态为 `finished` / `success` 后再回读；过早导出会拿回旧版（体积、数据版本号未变）。

若发布平台是简单静态托管/对象存储且不提供在线编辑，可跳过“变更检测”，但仍要保留“发布后回读校验”。

## 5. 刷新脚本骨架

```bash
#!/usr/bin/env bash
set -euo pipefail

LOCK=/tmp/dashboard_refresh.lock
exec 9>"$LOCK"
flock -n 9 || { echo "already running"; exit 0; }

LOG="logs/dashboard_refresh_$(date +%F_%H%M).log"
mkdir -p logs
exec >>"$LOG" 2>&1

echo "[start] $(date '+%F %T')"
python3 scripts/fetch_and_validate.py --out data/dashboard.json \
  || { python3 scripts/notify.py "取数/校验失败，见 $LOG"; exit 1; }
python3 tools/build_dashboard.py --data data/dashboard.json --out dist/dashboard.html
python3 tools/preflight.py --html dist/dashboard.html --max-lag-days 2 --allow-stale
python3 tools/render_check.py --html dist/dashboard.html --min-kpi 4 --min-canvas 2 \
  || { python3 scripts/notify.py "渲染检查失败，未发布，见 $LOG"; exit 1; }

python3 scripts/publish_and_verify.py --html dist/dashboard.html \
  || { python3 scripts/notify.py "发布/回读失败，见 $LOG"; exit 1; }

python3 scripts/health.py mark --name "<dashboard>" --data-max "$(python3 -c 'import json;print(json.load(open("data/dashboard.json"))["meta"]["data_as_of"])')" \
  || true
echo "[done] $(date '+%F %T')"
```

注意：

- 取数失败时不要用上一版数据静默重发，也不要把 `data_as_of` 改成“今天”。
- 发布失败时，台账记 `fail` 并告警；下一轮（或补跑脚本）重新执行。
- 连续两次失败算故障；单次网络失败重试一次成功可记为偶发并记录原因。

## 6. 台账与巡检

维护一个轻量健康台账（如 `state/dashboard_health.json`），每个看板记录：

| 字段 | 说明 |
|------|------|
| `name` / `app_id` | 看板标识 |
| `last_ok_at` | 最近一次成功时间 |
| `data_as_of` | 最近一次成功的数据截止日（必须来自本次数据本身） |
| `refresh_cmd` | 刷新命令 |
| `status` | `ok` / `fail` / `disabled` |
| `note` | 失败原因或停用说明 |

巡检规则：

- 距上次成功超过 N 小时（如 26h）或 `data_as_of` 落后超过 2 天 ⇒ 告警并（可选）自动补跑。
- 补跑前先看台账，不重复刷已达标看板。
- 报“今天没更新”时先查数据源是否延迟（当日无数据行/最新日期停在前一天），再判是否看板故障；数据源延迟应改数据口径说明或等待落库，不要改前端伪造数据。

## 7. 停用与恢复

- 停用必须书面确认（消息/工单留痕），随后把台账 `status` 置 `disabled`，并在调度器中禁用任务（注意同名任务可能有多个，需全部核对）。
- 恢复时重新启用任务并立即手动跑一次；确认首跑通过后再视为恢复完成。
- 停用期间看板保留最后成功版本，交付说明中写明“数据停更在 YYYY-MM-DD”。

## 8. 安全与脱敏

- 页面与仓库不出现：内部库表名、内网地址、账号、密钥、Token、真实人名/手机号/邮箱、客户编码或本机绝对路径。
- 展示数据使用聚合指标；需要分权时在发布平台侧做访问控制，不要用 URL 参数区分客户。
- 仓库提交前跑 `python3 tools/scan_leaks.py`，0 命中方可提交。
- 对外发送看板前，确认链接权限、数据范围与口径说明随附。
