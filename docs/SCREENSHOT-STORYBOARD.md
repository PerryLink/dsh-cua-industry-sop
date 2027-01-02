# dsh-cua-industry-sop 实拍截图分镜脚本（Screenshot Storyboard）

> **当前状态**：本插件为纯技能 SOP 套件（无独立 Web UI，且处于 `draft` / `not-field-validated` 合成演练阶段），11 语 README 暂不嵌入占位 `<img>`；待后续在脱敏合成环境完成 `1440×900` 实拍截图后再回填。
> **建议落盘目录**：`C:\dshcap\dsh-cua-industry-sop\`

## 计划分镜（1440×900 PNG，脱敏演示数据）

| 序号 | 目标文件名 | 场景主题 | 展示要素 | 脱敏要求 |
| --- | --- | --- | --- | --- |
| 1 | `01-skill-sop-overview.png` | Chat 会话调用 `cua-industry-sop` 技能 | 展示 DSH Chat 中加载三条只读 SOP（`bank-statement-export` / `invoice-reconciliation-export` / `legacy-erp-report-export`）与 G0–G3 审批闸门说明 | 使用合成示例上下文，不含任何真实银行/ERP 界面 |
| 2 | `02-dry-run-and-validate.png` | 离线合成干跑与 Schema 校验 | 展示终端运行 `sim/dry_run.py --all` 与 `validate.py --all` 全通过输出及双 SHA-256 脱敏证据摘要 | 隐去本地用户名与绝对路径 |
| 3 | `03-pytest-and-contract.png` | Python + Node 综合验收 | 展示 `pnpm run check`（`verify` + `check:readmes`）通过界面 | 确保环境变量无敏感信息 |

## 实拍验收清单

1. 分辨率统一 `1440×900`，PNG 无裁切、无系统弹窗遮挡。
2. 严禁截取真实网银或真实 ERP 界面，确认脱敏后再拷入 `docs/screenshots/` 并同步更新 11 语 README。
