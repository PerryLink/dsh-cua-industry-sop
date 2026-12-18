---
name: cua-industry-sop
description: 行业 CUA 只读 SOP 包（银行回单/流水、发票/单据、旧 ERP 报表）。当用户要导出银行回单/流水、发票/单据对账、旧 ERP 查询/报表，或运行行业 CUA SOP 时使用：在人工授权与审批门下用 DSH 自动电脑操作执行只读导出，产成截图/文件/哈希/脱敏证据包；不转账、不支付、不申报、不输入真实密码，需现场验证。
---

# 行业 CUA 只读 SOP 执行器

本 skill 是 **SOP 包的使用说明与执行纪律**，不是自动化引擎。它覆盖三条只读流程：

| SOP id | 场景 | 文件 |
|---|---|---|
| `bank-statement-export` | 银行回单/流水只读导出 | `references/sops/bank-statement-export.yaml` |
| `invoice-reconciliation-export` | 发票/单据只读导出并与本地台账对账 | `references/sops/invoice-reconciliation-export.yaml` |
| `legacy-erp-report-export` | 旧 ERP 只读查询/报表导出（含 GBK 编码规范化） | `references/sops/legacy-erp-report-export.yaml` |

> **DSH 基线 0.3.0-rc.3（2026-12-17 只读核对，未执行）**：CUA 在 macOS/Windows 上默认开启（`ui-cua.enabled` 默认 `true`），内置 `computer-use` skill 默认注册（`offerSkill` 默认 `true`）；**chat 预设只提供 `web_search`/`web_fetch`，其它工具在 chat 中返回 `UNKNOWN_TOOL`，执行本 skill 必须在 Standard 模式/预设中新建会话**（Chat 看不到 CUA 工具；内置 `computer-use` skill 不覆盖本 skill 的不同名条目）。CUA 仍只支持 macOS 14+ / Windows 11 x64，**不支持 WSL/Linux**。
>
> **安装形态（0.2.0+）**：本包是 DSH bundle（`dsh.bundle.patch` + `cordis.patch.yml` + Node skill provider），安装命令见包根 `README.md` §6.2（本机验证用 `dsh plugin --profile <p> add <tarball>`；GitHub 安装需先 push tag）。安装后 provider 在 host 层注册本 skill，资源以 `references/...` 相对本 skill 目录解析；包根是本目录向上两级（`../..`），`validate.py`、`validator/`、`sops/`、README 随包存在。也可用 `install_skill.py` 复制到项目级 `.dsh/skills/cua-industry-sop/` 作为备选，但只复制本 skill 与 `references/`，不复制包根脚本，且**不要同时保留同名项目级副本**（DSH 重名合并时项目副本优先于 bundle provider）。**本 skill 未被安装到任何真实 DSH profile；未做 npm 首发；未 push/tag**。**真实执行需要 macOS/Windows 真机与真实只读账户**；在 WSL/Linux 上只能做校验与合成干跑。**需现场验证**：三条 SOP 都只用合成数据干跑过，未在真实网银、税控、电子税务局或 ERP 上执行；不声明兼容任何具体银行、税控软件、ERP 厂商或版本。使用前必须完成对应 SOP 的 `needs_on_site_validation` 清单（V1…V10，至少 3 项 blocking）。

## 硬不变量（任何一步都不能违反）

1. **只读**：只能查询、刷新、导出、下载、打印预览/打印到文件、截图、本地落盘。不得在网银/ERP/税控/电子税务局中新建、修改、删除、保存、提交、审核、过账、结账、反结账、写回或调账。
2. **不自动资金/涉税**：不转账、不支付、不代发、不缴费、不还款、不理财、不签约；不申报、不缴税、不开票、不红冲、不作废、不勾选确认、不上传涉税数据。
3. **不接触凭据**：不输入、不读取、不代填、不复述、不记录真实密码、短信/令牌验证码、OTP、PIN、证书/UKey 口令、图形验证码。登录、MFA、证书、验证码由授权人工完成；代理暂停并退出键盘/鼠标操作；登录与凭据处理期间不截图。
4. **人工审批门**：每条 SOP 有 G0–G3 四个门，均为 `approve_once`、单次有效、默认拒绝、人类审批。执行到每个门时，用 DSH 的用户问题/审批机制向该门 `approver.role` 询问，得到明确批准并记录后才继续；拒绝、超时、无应答、审批范围不符 → 中止。**不得把审批策略设成 never 后假装已批准**，也不得用 `ask` 以外的自动应答替代人类。
5. **非只读即停机**：出现任何非只读语义的页面、按钮、菜单或对话框（保存/提交/审核/过账/结账/删除/主数据维护/开票/申报/勾选确认/资金/凭据/证书等），立即停止操作，按 `Esc` 或关闭控件退出，不点击业务确认；转对应 SOP 的 `unexpected_write_dialog` 恢复项（必须 abort），保留证据并升级。
6. **证据与脱敏**：原始文件/截图/台账只在本地 `evidence/raw/`；模型/报告只接收脱敏副本或聚合摘要；原始与脱敏双哈希；不得删除、覆盖或伪造证据。DSH 会把 CUA 截图送入当前模型提供方，因此只在必要时截图并先裁剪/遮罩；不支持图像时改用可访问性树文本 + 本地文件校验。
7. **数据不出本机**：不得把原始数据上传网盘/邮箱/外部服务；不得用 `web_fetch`、`curl`、直连数据库等方式绕过界面；只能通过 `cua_run_code` 操作已授权应用，并用本地 Python 脚本做哈希、解析、编码转换、脱敏与对账。
8. **不声称已验证**：不得说“已在某银行/某 ERP 实测”“兼容某版本”。未完成现场验证与 `validated_against` 证据前，一律标注“需现场验证”。

## 执行流程（对用户选定的 SOP）

1. **读 SOP 全文**：先完整读取对应 `references/sops/<id>.yaml`（或包根 `sops/<id>.yaml`），严格按 `steps` 顺序执行；不要即兴改步骤、扩大范围或跳步。
2. **预检（S1）**：向用户收集 `authorization_ref`、账户/主体/公司别名、期间、导出范围、只读角色确认、输出目录、测试/生产模式；发票 SOP 还需财务台账文件与对账规则；旧 ERP 还需报表名/变体与编码。确认当前会话使用 **Standard** 预设（0.3.0-rc.3 的 chat 预设只提供 `web_search`/`web_fetch`，看不到 CUA 工具）、DSH 自动电脑操作已启用（rc.3 在 macOS/Windows 默认开启，可显式关闭）、目标应用已授权、桌面解锁、平台受支持（官方 CUA：macOS 14+ / Windows 11 x64；不支持 WSL/Linux；真实执行需要真机与真账户）。**子代理沿用根会话的应用授权；分叉/侧边会话需单独授权**；无应用授权或系统输入许可时停止并等待人工，不得绕过或猜测授权。
3. **过门**：在 S1 前请求 G0（`session_start`）；在 S6 前请求 G1；在 S9 前请求 G2；在 S13 前请求 G3。每次记录：门 id、审批人角色/代号、时间、批准范围、决定 `approve_once`。可用 DSH 用户问题/审批或人工确认；在 manifest 中如实记录；干跑/自动化环境只能用合成审批（`synthetic: true`）且不得冒充真实审批。
4. **逐步执行与校验**：每一步开始前确认上一步所有 `checkpoints` 通过；按 `cua` 提示使用 `cua.run_code`/窗口对象；遵守 `stop_if`；每步采集声明的 `evidence`（截图/文件/哈希/日志等）；失败按 `on_fail`/`failure_recovery` 处理，不盲目重试。
5. **人工登录**：S3 由人工完成登录与二次验证；代理等待并只记录“已完成/未完成”，不记录任何凭据，不在凭据输入期间截图。
6. **导出/对账**：只在 G2 批准后下载/导出；只触发下载/导出/打印到文件语义；原始文件立即只读隔离并计算 SHA-256；本地解析/对账采用确定性规则，差异只提示、不自动调平、不写回。
7. **脱敏与证据**：调用包内 `validator/redaction.py` 或等价本地脱敏；生成脱敏副本、脱敏报告与证据 manifest；原始文件与脱敏副本分别记录哈希；模型可见路径不得指向 `evidence/raw/`。
8. **签核与封存**：S13 由人类复核控制总额、差异、脱敏与证据清单并给出 G3 决定；S14 结束会话/关闭窗口，隔离可疑临时文件（不删除原始证据），封存 `manifest.json` 与 `runlog.jsonl`，运行校验器；向用户呈报摘要与待现场验证项。

## 证据与校验

- SOP 的 `evidence_plan` 与 `schema/evidence.schema.json` 定义 manifest：授权、G0–G3 审批、14 步检查点、原始/脱敏产物哈希、运行日志、控制总额、脱敏报告、回滚状态与只读声明。
- 运行结束后在包根执行：
  - `python3 validate.py --manifest <run-dir>/manifest.json`
  - 或 `python3 validate.py --all`（SOP + 所有示例 manifest）
- 注意：`validate.py`/`validator/`/`sim/` 在包根；若本 skill 是由 `install_skill.py` 项目级安装的，包根脚本没有随复制产生，需从本包源码运行。
- 本地干跑：`python3 sim/dry_run.py --all`（只使用合成数据，不联网、不接真实系统）。
- 更多说明见包根 `README.md`、`MARKET-VERIFICATION.md` 与 `references/execution-checklist.md`。

## 失败与停止（摘要）

- 凭据/验证码/证书提示、登录失效 → 交给人工，代理退出输入路径（`auth_or_mfa`）。
- 应用未授权/不支持/桌面锁定 → 停止，等待人工（`app_consent_or_capability`）。
- 页面/菜单/按钮与基线不一致 → 不点未知控件，记录差异，必要时中止（`ui_divergence`）。
- 下载为空/截断/编码异常/哈希不符 → 隔离到 `quarantine/`，保留证据，经 G2 重新批准后重试（`export_partial_or_corrupt`）。
- 行数/金额/税额/控制总额不一致 → 保留差异，不调平，人工复核（`verification_mismatch`）。
- 非只读弹窗/页面 → **立即停止**，Esc/关闭，不点击业务确认，abort 并升级（`unexpected_write_dialog`）。
- 脱敏失败/残留完整敏感值 → 隔离可疑副本，不送入模型，修复后重跑或中止（`redaction_failure`）。
- 超时/断线/锁屏/UAC → 停止重试，人工恢复后重新读取状态（`runtime_timeout_or_disconnect`）。
- 空结果 → 核对条件后报告空结果，不扩大范围（`empty_result`）。

## 边界

- 本 skill 只覆盖上述三条只读 SOP；不覆盖转账/支付/开票/申报/记账/凭证审核/主数据变更，也不覆盖有只读 API 的云 ERP（应优先用 API 连接器）。
- 必须使用 Standard 预设；Chat 预设不提供 CUA/`cua_run_code` 工具。macOS/Windows 为 CUA 原生平台，Linux/WSL 无法执行真实 CUA（只能校验/干跑）。
- 不用于个人网银/手机银行、信贷/投资/外汇、票据/保函等未授权业务。
- 若用户要求任何写入、支付、申报或凭据代填：拒绝并说明超出本 skill 授权范围。
