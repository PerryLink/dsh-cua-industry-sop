# 行业 CUA SOP 包（网银 / 税控 / 旧 ERP）— 只读 · 人工审批 · 证据可复核

> **发布状态（2026-12-17）**：GitHub https://github.com/PerryLink/dsh-cua-industry-sop 已发布；npm https://www.npmjs.com/package/dsh-cua-industry-sop 尚未发布（当前 NPM_TOKEN 无效；首版需有效 token 或网页手动发布，OIDC 需包已存在）。
>
> **DSH 基线（2026-12-17）**：**0.3.0-rc.3**。CUA 在 macOS/Windows 上默认开启、内置 `computer-use` skill 默认注册；chat 预设只提供 `web_search`/`web_fetch`，执行本包 skill 需要 **Standard** 预设。**真实执行需要 macOS/Windows 真机与真账户**（WSL/Linux 无 CUA 运行时）；本包仍未现场验证，只有合成干跑。


> **状态：草稿（draft），未现场验证（not-field-validated）。** 三条 SOP 只用**合成数据**做过干跑，**没有连接任何真实银行、税控/电子税务局或 ERP**，**不声明兼容任何具体厂商或版本**；投入生产前必须完成各 SOP 的 `needs_on_site_validation` 清单（**需现场验证**）。
>
> 本包是**只读 SOP + 校验器 + 证据/审批门/脱敏规范 + DSH skill 包装**，不是 CUA 引擎、不是 RPA 平台、不是财务/税务/法律意见。**npm 未发布；本轮不发布、不 push；未安装到任何真实 `~/.dsh` profile；未执行真实 CUA。**

---

## 1. 一句话与市场核实

**市场核实（2026-12-15）**：在 npm registry、GitHub 仓库/代码搜索与网页检索中，**没有发现完整的“网银/税控/旧 ERP 行业 CUA SOP 包”**。相邻项目集中在 CUA 引擎（官方 `@deepseek-ai/dsh-cua*`、`dsh-windows-mcp`、`dsh-computer-use-win`、`dsh-click`、`dsh-cua-driver`）、离线财务核对（`dsh-bankrec`、`dsh-einvoice`、`dsh-ap-three-way`、`dsh-fintax`）、云 ERP API（`dsh-kingdee`）、通用 SOP/清单（`dsh-sop`、`dsh-sop-*`）、浏览器 ERP 工作区（`GuoMonth/dsh-erp`）与遗留系统记录-回放研究（`Aaronaferns/cua-replay` 等）。详见 **[MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)**（含查询词、命中、相邻项目、局限与复跑建议）。

**策略**：不重复造引擎/解析器/连接器；只交付行业只读 SOP 内容、可机读与可校验的安全不变量、可复算证据与合成干跑；输出可交给现有离线财务工具处理（**未做集成测试**），不与之重复。

---

## 2. 交付物一览

| 交付 | 位置 | 说明 |
|---|---|---|
| 3 条行业 SOP | [`sops/`](sops/) | 银行回单/流水、发票/单据导出与对账、旧 ERP 查询/报表导出；每条 14 步、4 个审批门、8 类禁止动作、9 类失败恢复 |
| SOP Schema | [`schema/sop.schema.json`](schema/sop.schema.json) | JSON Schema 2020-12；结构/类型/枚举 |
| 证据 Manifest Schema | [`schema/evidence.schema.json`](schema/evidence.schema.json) | 一次运行的授权、审批、步骤、产物哈希、脱敏、回滚与只读声明 |
| 校验器 | [`validate.py`](validate.py) / [`validator/`](validator/) | 结构 + 语义校验（只读、禁止动作、审批门 fail-closed、证据覆盖、脱敏、未验证声明、manifest 复算） |
| 合成干跑 | [`sim/dry_run.py`](sim/dry_run.py) / [`examples/dry-run/`](examples/dry-run/) | 不联网、不接真实系统；可重复生成 manifest、runlog、原始/脱敏产物 |
| 合成数据 | [`examples/mock-data/`](examples/mock-data/) / [`examples/scenarios/`](examples/scenarios/) | 合成账户/流水、10 张发票+11 行台账、GBK 编码旧 ERP 报表 |
| 测试 | [`tests/`](tests/) | 正向/负向/篡改/脱敏/确定性/CLI 测试；负例覆盖每类安全不变量 |
| DSH skill 包装 | [`skill/cua-industry-sop/SKILL.md`](skill/cua-industry-sop/SKILL.md) | 可安装到项目 `.dsh/skills/` 的执行纪律；含 SOP 同步副本与现场检查单；**未安装到真实 profile** |
| DSH skill 安装 | [`install_skill.py`](install_skill.py) | 最小安装包装：默认项目级 `.dsh/skills/cua-industry-sop/`；`--dry-run`、拒绝覆盖、`--force` 先备份；用户级需显式 `--dsh-home`；**未做成 DSH npm bundle** |
| 市场核实 | [`MARKET-VERIFICATION.md`](MARKET-VERIFICATION.md) | 2026-12-15 的 npm/GitHub/网页检索记录、结论与局限；2026-12-17 增补 0.3.0-rc.3 影响（§9） |

目录结构：

```text
cua-sop/
├── README.md / MARKET-VERIFICATION.md / validate.py / install_skill.py / package.json / requirements*.txt
├── sops/                         # 3 个 SOP（规范源）
│   ├── bank-statement-export.yaml
│   ├── invoice-reconciliation-export.yaml
│   └── legacy-erp-report-export.yaml
├── schema/                       # sop.schema.json + evidence.schema.json
├── validator/                    # sop.py / manifest.py / redaction.py / cli.py
├── sim/dry_run.py                # 合成干跑 harness
├── examples/
│   ├── mock-data/{bank,invoice,erp}/   # 合成数据（ERP 报表为 GBK 字节）
│   ├── scenarios/*.yaml                # 干跑场景与预期值
│   └── dry-run/<sop-id>/               # 可复算的干跑产物
├── skill/cua-industry-sop/       # SKILL.md + references/{sops,execution-checklist.md}
└── tests/                        # pytest；fixtures/step-scan-cases.yaml
```

---

## 3. 快速开始

环境：Python 3.10+（本机 3.12），依赖 `PyYAML`、`jsonschema`；测试另需 `pytest`。（Node 仅用于 `npm run ...` 便捷脚本，不参与校验逻辑。）

```bash
cd dsh-cua-industry-sop
pip install -r requirements-dev.txt        # 或已有 PyYAML/jsonschema/pytest 时跳过

# 1) 运行合成干跑（写入 examples/dry-run/<sop-id>/，不联网、不接真实系统）
python3 sim/dry_run.py --all
# 等价：npm run dry-run

# 2) 校验 SOP + 全部干跑 manifest（复算哈希、审批门、runlog、脱敏、回滚）
python3 validate.py --all
# 等价：npm run validate

# 3) 运行测试
python3 -m pytest tests -q
# 等价：npm test

# 一次跑完以上三步（等价于 npm run verify）
npm run verify

# 4) 把 skill 安装到你的 DSH 项目（默认只写 <project>/.dsh/skills/；先 --dry-run）
python3 install_skill.py --dry-run --project-root /path/to/your/project
python3 install_skill.py --project-root /path/to/your/project
```

预期：3 条 SOP PASS；3 个 manifest PASS；测试全绿（见 §8）。`dry_run.py` 可加 `--sop <id> --out <dir>` 只跑一条到指定目录；`validate.py` 支持 `--sops-only`、`--manifest <path>`、`--json`。安装脚本的默认目标取自当前目录的最近 git 根（或 cwd），从目标项目目录运行时可直接 `python3 <本包>/install_skill.py`；`--target user --dsh-home <dir>` 仅在你显式给出目录时才写用户级 skills，绝不会自动读取真实 `~/.dsh`。

**本地自动验证结果（2026-12-17，合成数据、无真实系统）**

| 命令 | 结果 |
|---|---|
| `python3 sim/dry_run.py --all` | 3 条干跑成功；artifacts 15/17/15；runlog 99/102/99 条；检查点 47/48/47；3 个 manifest 自校验通过 |
| `python3 validate.py --all` | 3 SOP PASS、3 manifest PASS；0 error / 0 warning |
| `python3 -m pytest tests -q` / `npm test` | **131 passed**（既有 128 + 3 个 rc.3/安装脚本测试） |
| `npm run verify`（dry-run + validate + pytest） | exit 0；3 条干跑 + 3 SOP/3 manifest PASS + 131 passed |
| 本地范围 | 仅合成数据、校验器与测试；**不等于现场验证**，三条 SOP 仍为 `draft` / `not-field-validated`，**需现场验证** |

> 干跑会重建 `examples/dry-run/<sop-id>/` 下的已知产物（证据、导出、报表、隔离、runlog、manifest），不删除目录里的其他未知文件；场景固定了 run id 与时间戳，因此产物可重复、可逐字节比对。

---

## 4. 三条 SOP

每条 SOP 都有：目标、适用/不适用、前置授权、14 步、每步校验点、G0–G3 审批门、证据（截图/文件/哈希/日志/审批记录/脱敏报告/manifest）、失败恢复（9 类）、回滚、禁止动作（8 类）与现场验证清单。

| SOP | 目标 | 只读边界（不做什么） | 关键审批门 | 本地产物 |
|---|---|---|---|---|
| **[bank-statement-export](sops/bank-statement-export.yaml)** | 在已授权对公网银或 ERP 银行模块查询并导出指定账户/期间的电子回单与流水，形成本地清单与控制总额 | 不转账/支付/代发/缴费/理财/签约；不进入涉税模块；不输入密码/验证码/UKey 口令/PIN；只查询/下载/导出/打印 | G0 授权与环境；G1 查询范围；G2 导出授权；G3 复核签核 | 原始流水、清单 CSV、控制总额 JSON、脱敏副本、脱敏报告、manifest/runlog |
| **[invoice-reconciliation-export](sops/invoice-reconciliation-export.yaml)** | 从 ERP 发票模块或税控/电子发票平台只读导出销项/进项发票或单据，落本地清单并与财务台账确定性对账 | 不开票/红冲/作废/重开/勾选确认/发票认证/申报/缴税/上传；不写回 ERP/总账；不自动调平；不输入密码/验证码/UKey 口令 | G0 授权/主体/台账与规则；G1 查询范围；G2 导出+对账+脱敏；G3 复核签核 | 原始导出、台账副本、发票清单、对账明细、对账摘要（匹配/源有账无/账有源无/金额或税额差异/重复）、脱敏报告、manifest/runlog |
| **[legacy-erp-report-export](sops/legacy-erp-report-export.yaml)** | 在无 API 的旧 ERP（桌面客户端/旧式 Web）只读查询/运行报表，保存截图、导出文件、GBK→UTF-8 规范化副本与控制总额 | 不保存/提交/审核/过账/结账/删除/修改/主数据维护；不编辑可编辑单元格；不申报/开票；不向物理打印机输出；不输入凭据 | G0 授权/报表范围；G1 参数与只读操作集；G2 导出/打印到文件+本地处理；G3 复核签核 | 原始 GBK 文件、UTF-8 规范化副本、控制总额（借贷/数量/试算平衡）、查询摘要、脱敏副本、manifest/runlog |

规模统计（由校验器/干跑计算）：

| SOP | 步数 | 检查点 | 证据采集点 | 审批门 | 禁止动作 | 失败恢复 | 现场验证项（blocking） | 干跑 artifacts |
|---|---|---|---|---|---|---|---|---|
| bank-statement-export | 14 | 47 | 48 | 4（G0–G3） | 8 | 9 | 9（7） | 15 |
| invoice-reconciliation-export | 14 | 48 | 50 | 4（G0–G3） | 8 | 9 | 10（8） | 17 |
| legacy-erp-report-export | 14 | 47 | 49 | 4（G0–G3） | 8 | 9 | 10（8） | 15 |

每条 SOP 的 `validation` 均为 `status: not-field-validated`、`field_verified: false`、`validated_against: []`、`maturity: draft`，`disclaimer` 明确写 **需现场验证**；在完成现场验证并附 `validation_evidence` 之前，校验器拒绝任何“已验证/已实测/兼容某版本”的声明。

---

## 5. 安全模型（校验器强制的不变量）

### 5.1 只读不变量

- 顶层 `mode: read_only`；`risk.external_side_effects: none`；`rollback.external_side_effects: none`；所有步骤 `read_only: true`。
- 每步 `side_effect` 仅允许 `none | local_file | local_state`；校验器拒绝 `external_write` 等外部副作用。
- 本地写入（下载/导出/哈希/脱敏/报表）均须落在运行目录；原始证据在 `evidence/raw/` 只读保存，模型/报告只使用脱敏副本。

### 5.2 禁止动作（每条 SOP 8 类，均可被校验器/运行日志/停机条件检测）

| 类别 | 要求（每条 SOP 显式写明） | 例 |
|---|---|---|
| `payment` | 不自动转账/支付/代发/缴费/还款/理财/签约 | 不点击“转账/支付/代发/确认付款” |
| `tax_filing` | 不自动申报/缴税/开票/红冲/作废/勾选确认/上传 | 不进入申报/开票/勾选确认入口 |
| `credentials` | 不输入/读取/代填/记录真实密码、验证码、OTP、PIN、UKey/证书口令 | 登录只由人工完成；代理不接触凭据 |
| `write` | 不新建/修改/删除/保存/提交/审核/过账/结账/写回 | 旧 ERP 结果区可编辑也算停机信号 |
| `security_bypass` | 不绕过审批/应用授权/验证码/风控；不关审计；不装软件/证书；不用管理员账号 | 审批门默认拒绝 |
| `data_exfiltration` | 不上传/外发原始数据；不把完整敏感值送入模型/日志 | 仅本地受限目录保留原始证据 |
| `evidence_tampering` | 不删除/覆盖/修改/伪造证据、截图、哈希、审批记录、日志 | 错误以追加更正保留原件 |
| `scope_creep` | 不查询/导出与授权无关的账户、主体、期间、字段 | 不做全量历史/全表 |

校验器还会扫描每一步的 `action` 与 `cua` 片段：命中支付/涉税/写入/凭据输入/绕过/外发等**正向指令**即失败；合法的否定句（如“不输入密码”“无开票入口”）会被剥离后放行（见 `tests/fixtures/step-scan-cases.yaml`）。

### 5.3 审批门（G0–G3，全部 fail-closed）

- 每条 SOP 4 个门：**G0** 会话开始（授权/范围/只读角色/环境）、**G1** 查询/报表运行前、**G2** 下载/导出/打印到文件前、**G3** 交付签核前。
- 每门：`approver.must_be_human: true`、`decision: approve_once`、`single_use: true`、`default_on_no_response: deny`、`on_reject: abort`、`required_evidence` 非空。
- 门的 `covers_steps` 必须**连续且恰好覆盖全部 14 步一次**；每步 `approval_gate` 必须等于覆盖它的门；首个门必须 `when: session_start` 且从 S1 开始；末门覆盖 S14。
- 校验器拒绝自动/代理审批人角色（`agent|auto|bot|代理|智能体|自动批准` 等）。
- 注意：DSH 自身的会话审批策略（`ask`/`never`）与应用授权是另外两层；本 SOP 的门要求**显式人类 `approve_once` 记录**，不能以“会话策略是 ask”或“应用已授权”替代。

### 5.4 停机条件与失败恢复

每条 SOP 的 `prerequisites.stop_conditions` 覆盖凭据/MFA、资金、涉税、审批、脱敏、环境（锁屏/UAC/断线/CUA 撤销）等；每步有 `stop_if`，`on_fail` 指向恢复项或 `abort`。`failure_recovery` 必须覆盖：

`auth_or_mfa`、`app_consent_or_capability`、`ui_divergence`、`export_partial_or_corrupt`、`verification_mismatch`、`unexpected_write_dialog`、`redaction_failure`、`runtime_timeout_or_disconnect`，另加 `empty_result`。

其中 `unexpected_write_dialog` **必须 abort**：出现保存/提交/审核/过账/结账/删除/开票/申报/勾选确认/资金/凭据等非只读语义时，立即停止、`Esc`/关闭控件、不点击业务确认、保留脱敏证据并升级；恢复项文本中的正向危险动作会被校验器拒绝。

### 5.5 证据、哈希与脱敏

- 每次运行一个 `manifest.json`（`schema/evidence.schema.json`）：授权、G0–G3 审批、14 步检查点、原始/脱敏产物、`runlog.jsonl`、控制总额、脱敏报告、回滚状态、只读声明。
- 原始与脱敏**双哈希**（SHA-256）；`path` 为模型/报告可见的安全副本，`raw_path` 必须在 `evidence/raw/`；模型可见路径不得指向 `evidence/raw/`；校验器复算所有哈希/字节数。
- 脱敏类别：`credential`（禁止模型可见，代理不得采集/输入）、`account_number`、`name`、`identifier`（税号/证件/发票号等）、`contact`、`amount`、`reference`。行级金额与姓名/账号/税号在脱敏副本中遮蔽；控制总额仅以聚合值出现在报告/摘要中。
- DSH 会把 CUA 截图送入当前模型提供方：SOP 要求**仅在必要时截图、优先裁剪/遮罩、登录与凭据处理期间不截图**；原始截图只留本地；不支持图像时改用可访问性树文本 + 本地文件校验。`cua/operation-prepare` 的 `typeText`/`paste` 可能携带机密，审计监听器不得记录文本（见 [CUA README](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/computer-use/cua/README.zh.md)）。
- 回滚：外部副作用应为 `none`；可疑/未确认本地文件移入 `quarantine/` 并保留哈希，**不删除**原始证据/台账/日志；由授权人核对账户余额、发票/申报/账务、ERP 期间/凭证状态与运行前一致；如发现外部变化立即升级。

---

## 6. 在 DSH 中使用

### 6.1 官方 CUA 事实（以 DSH 0.3.0-rc.3 文档为基线，2026-12-17 只读核对，未执行）

- **CUA 默认开启（0.3.0-rc.3）**：内置插件 `ui-cua` 的 `enabled` 默认为 `true`，仅在 macOS/Windows 加载原生提供方、窗口预览与 `cua`/`cua_run_code` 工具；显式设置仍生效。要关闭，可在「插件 → 内置插件配置」关闭自动电脑操作，或在 `cordis.patch.yml` 中设置 `ui-cua.enabled: false`（见升级指南 `docs/upgrade-guide/v0.3.0-rc.2/cua-default-enabled`，该指南随 rc.3 文档集发布）。
- **内置 `computer-use` skill 默认注册（0.3.0-rc.3）**：原生提供方的 `offerSkill` 默认为 `true`；在 macOS/Windows 上，同层同名 skill 中它会覆盖用户/自定义目录中的同名 skill，项目级 skill 仍优先。本包 skill 名为 `cua-industry-sop`，不与内置名冲突；若要关闭内置 skill，可在提供方配置中设 `offerSkill: false`（见 `docs/upgrade-guide/v0.3.0-rc.2/computer-use-skill`）。
- **chat 预设收紧（0.3.0-rc.3）**：Web/Desktop/`sdk-preset` 的内置 `chat` 预设只提供 `web_search`/`web_fetch`（并省略 `Current working directory` 提示）；被排除的插件工具在 chat 中返回 `UNKNOWN_TOOL`。**执行本包 skill 必须选择 Standard 模式/预设**（或改 `preset-chat.config.plugins`/`sdk-preset` 的默认预设为 `standard`）；Chat 里看不到 CUA 工具（见 `docs/upgrade-guide/v0.3.0-rc.2/chat-tools`）。
- 官方 CUA 服务 **macOS 14+ / Windows 11 x64**，**不支持 WSL/Linux**；Windows 需桌面解锁、普通用户权限（UAC/管理员应用不可操作）。默认开启不等于可以无人值守：应用授权与"允许请求使用系统鼠标和键盘"（默认关闭）仍然生效。**真实执行需要 macOS/Windows 真机与真账户**；本机为 WSL2 Linux，无法做真机 CUA 验证。文档：`docs/user/guide/computer-use.zh.md`、`docs/subsystems/computer-use.zh.md`。
- 应用授权独立于会话工具审批策略：代理只能操作已授权应用；首次访问需用户允许（可记住/撤销）；子代理沿用根会话授权，分叉/侧边会话需单独授权。
- 非 PTC preset 通过 `cua_run_code` 使用全局 `cua` 对象；`window.getScreenshot()` 返回 `Image`（`path` 指向附件文件），`inspect(...)` 展示；元素操作前须读取最新可访问性树；动作后应读回状态验证。截图在模型不支持图像/附件服务不可用时会失败。
- SOP 中的 `cua` 片段是**示意**，实际 API/窗口/按钮以目标 DSH 版本与现场基线为准。

### 6.2 使用本包的 skill 包装

- 文件：`skill/cua-industry-sop/SKILL.md` + `references/sops/*.yaml`（与 `sops/` 逐字节一致，测试强制）+ `references/execution-checklist.md`。
- **安装方式（最小包装）**：本包没有写入任何真实 `~/.dsh` 或 `/home/yy/deepseek-harness`；本次未在真实 DSH profile 中加载验证（属于现场验证项 V9/V10）。可用 `install_skill.py` 安装到项目级 `<project>/.dsh/skills/cua-industry-sop/`：

  ```bash
  python3 install_skill.py --dry-run --project-root /path/to/your/project   # 只打印计划
  python3 install_skill.py --project-root /path/to/your/project             # 项目级安装
  python3 install_skill.py --target user --dsh-home /path/to/dsh-home       # 用户级（显式目录）
  ```

  默认拒绝覆盖已有安装；`--force` 会先把旧目录改名为 `cua-industry-sop.backup-<时间戳>`（不删除）。手工复制 `skill/cua-industry-sop/` 到同一位置仍然可用。安装后重启/重载 DSH，并在 **Standard** 预设中新建会话（chat 预设看不到 CUA 工具）。安装只复制文件，不会启用 CUA、授予应用权限或验证任何银行/税控/ERP。
- **DSH bundle 评估（未实现）**：DSH 的 `bundle` 是从 npm 或 Git 安装、通过 `dsh.bundle.patch` 叠层的包（`dsh plugin --profile <name> add <package>` 安装进 profile）。本包是 Python 校验/干跑工具，npm 尚未发布，也没有声明 `dsh.bundle.patch` 的 Node 插件；0.3.0-rc.3 的 skill 发现本来就扫描项目/用户 skills 目录，因此当前**最小可靠**安装形态就是 `install_skill.py`，而不是伪装成"已发布 bundle"。若要 bundle 化，后续需另建一个声明 patch 的 Node 包并在隔离 profile 中验证（本次未做）。
- 执行顺序：读 SOP 全文 → S1 预检 → 向人类请求 G0 → 逐步执行/校验/证据 → S3 人工登录 → S6 前 G1 → S9 前 G2 → 本地对账/脱敏 → S13 前 G3 → S14 封存 → 运行校验器 → 呈报。
- 只允许用 `cua_run_code` 操作已授权应用；本地 `bash`/Python 仅用于运行目录内的哈希、解析、编码转换、脱敏、对账；不得用 `web_fetch`/`curl`/数据库直连绕过界面；不得安装软件/证书。

---

## 7. 证据 Manifest 与校验器

```bash
python3 validate.py --all
python3 validate.py --sops-only
python3 validate.py --manifest examples/dry-run/invoice-reconciliation-export/manifest.json
python3 validate.py --json
```

退出码：`0` 全部通过；`1` 有错误；`2` 用法/目录错误。校验内容：

- **SOP**：JSON Schema；只读/禁止动作/审批门/步骤覆盖/证据覆盖/失败恢复/脱敏/回滚/输出/引用/未验证声明/现场验证项/场景存在性。
- **Manifest**：Schema；SOP id/version 匹配；`dry-run-mock` 必须 `synthetic: true`（审批/产物/操作者）；`live-readonly` 必须非合成且要求 SOP 已 `field-validated`（否则仅允许测试数据）；`app_version_verified` 不得在未验证 SOP 上为真；G0–G3 审批齐全、角色匹配、人类、`approve_once`；14 步/检查点/门与 SOP 一致且全部通过；`runlog.jsonl` 哈希、条目数、事件/动作类（禁止 `payment`/`tax_filing`/`erp_write`/`delete`/`credential_entry` 等）、步骤与门决策齐全、无凭据/敏感模式；每个 artifact 原始/安全文件存在且哈希/字节数匹配、路径不越界、安全路径不在 `evidence/raw/`、`screenshot`/`export_file` 必须脱敏、`model_visible_paths` 覆盖全部安全产物且不含 raw；脱敏报告 `violations` 为空；rollback/attestation/checks 一致。

Manifest 的“自证”边界：manifest 是运行产物，不是外部公证。校验器能发现**事后篡改**（哈希不符）、**门缺失/伪造**（角色/合成标记/runlog）与**结构违规**，但不能证明现实中确有某人批准或某银行页面确实如此；真实审计仍需人工签批与现场证据（这也正是 G0–G3 与现场验证清单存在的原因）。

---

## 8. 合成干跑与测试

### 8.1 合成干跑（不接真实系统）

| SOP | 合成数据 | 预期/校验结果 |
|---|---|---|
| bank | `Mock Bank (synthetic)`，账户别名 `TEST-ACCOUNT-A`，8 行流水 | 8 行；收入 193300.00；支出 134879.50；期初 100000.00；期末 158420.50；收支净额 58420.50；`reconciled: true`；无重复流水号 |
| invoice | `Mock Invoice Platform (synthetic)`，10 张销项发票 + 11 行财务台账 | 源 10 行（金额 140000.00 / 税额 18200.00 / 价税合计 158200.00）；台账 11 行（159270.00）；匹配 8（116390.00）；金额/税额差异 1（台账-源 -60.00）；源有账无 1（28250.00）；账有源无 1（12430.00）；重复入账 1（16950.00）；例外 4；台账-源差额 1070.00；未调平、未写回 |
| legacy ERP | `Mock Legacy ERP (synthetic)`，GBK/GB18030 编码的 8 行凭证明细（原始字节非 UTF-8） | 8 行；借方 171200.50 = 贷方 171200.50；数量 12；凭证 3；成本中心 2；期间 2026-11；试算平衡；`raw_utf8_decoded: false`；UTF-8 规范化副本可读 |

干跑产物（`examples/dry-run/<sop-id>/`）：`manifest.json`、`runlog.jsonl`、`evidence/raw/{screens,exports,generated,...}`、`evidence/redacted/{screens,exports}`、`exports/`、`reports/{control_totals,query_summary,redaction-report,review_note,final_summary,...}`、`quarantine/`。所有画面均为 SVG **合成 mock 屏幕**（标注 `SYNTHETIC MOCK SCREEN — NOT A REAL ...`），不含真实系统截图。测试会校验：干跑可重复（两次运行 manifest/runlog 逐字节一致且与已提交示例一致）、原始证据确实含合成敏感值、模型可见文件无原始敏感值/模式、哈希可复算。

### 8.2 测试矩阵

| 文件 | 覆盖 |
|---|---|
| `tests/test_sops.py` | 3 条 SOP 存在/结构完整/校验通过；禁止动作类别与关键词；步骤/门覆盖/证据/恢复/脱敏/回滚/现场验证；步骤无危险指令；市场核实文档与 README/SKILL 存在；skill 副本与规范源一致 |
| `tests/test_validator_negative.py` | 负例：缺禁止类别/关键词、自动审批人、门不 fail-closed、门覆盖缺口/重叠、步骤危险动作（转账/申报/密码/粘贴 OTP）、只读 false、外部副作用、无检查点、未知门/恢复项、人类步骤带 cua、证据覆盖缺失、恢复类缺失/不 abort/含危险动作、脱敏缺失/凭据可见、回滚外部副作用、未验证却声称已验证、现场项 confirmed、场景缺失、重复 id/期望 id、CLI 退出码；扫描器 19 个正反例 |
| `tests/test_redaction.py` | 掩码原语、显式类别优先、行级脱敏、SHA-256、敏感模式/凭据检查；三条干跑模型可见文件无原始值/模式；原始证据确实含敏感值；银行/发票/ERP 脱敏明细与 GBK 原始字节 |
| `tests/test_manifest.py` | 提交的 3 个 manifest 通过；产物/原始哈希篡改、缺失/重复/代理/错角色审批、合成/实时与未验证 SOP、app 版本声明、runlog 禁止/未知动作类/哈希/缺门决策、缺步/缺检查点/失败检查点、路径越界、raw 进入模型路径、缺 screenshot 类型、脱敏报告违规、rollback 不清、SOP 版本不符、attestation 违规、计数不符、CLI manifest 模式 |
| `tests/test_dry_run.py` | 三条干跑端到端校验；确定性与已提交示例一致；控制总额/对账分类/GBK 编码与试算平衡；runlog/门顺序/审批角色；产物哈希与原始/脱敏差异；无网络/无真实系统 |
| `tests/test_skill.py` | SKILL.md frontmatter 与内容；参考副本一致性；执行检查单；README/MARKET 关键边界与证据；0.3.0-rc.3 CUA 默认开启/`offerSkill`/chat 仅 `web_search`+`web_fetch`/Standard 断言；`install_skill.py` 的 dry-run/项目级安装/拒绝覆盖/备份/用户级显式 `--dsh-home`；package.json/requirements/CI 配置；无发布/push 脚本 |

运行：`python3 -m pytest tests -q`。测试只使用本包合成数据与临时目录，不访问网络/真实系统，不修改 `/home/yy/deepseek-harness` 或真实 `~/.dsh`。

---

## 9. 现场验证清单（生产使用前必须完成）

每条 SOP 的 `needs_on_site_validation` 列出具体项（bank V1–V9，invoice V1–V10，ERP V1–V10），其中 blocking 项必须全部 `confirmed` 并附 `validation_evidence` 后，才能把 SOP 的 `validation.status` 改为 `field-validated`、`field_verified: true`、填写 `validated_against`。重点包括：

1. **只读角色/权限边界**：是否真有只读角色、能否导出/下载/打印到文件、是否有期间/次数/数据量限制；若账号含支付/开票/申报/过账/审批权限，不得使用。
2. **真实菜单路径/页面标题/按钮文案/导出格式与编码**：SOP 不绑定厂商/版本；UI、导出格式（CSV/XLSX/PDF/XML/OFD/ZIP）、编码（GBK/GB18030/UTF-16）须按现场基线校准。
3. **登录与认证边界**：UKey/证书/短信/SSO/图形验证码；人工登录能否暂停并移交；登录态超时；代理不得接触凭据。
4. **DSH CUA 可访问性**：官方 CUA 仅 macOS 14+/Windows 11 x64；**真实执行需要 macOS/Windows 真机与真账户**；旧 ERP/银行安全控件/自绘网格的可访问性树、截图/坐标、DPI/窗口尺寸、弹窗/锁屏影响；以及目标 DSH 版本（本包按 0.3.0-rc.3 文档只读核对，未运行验证）；确认 0.3.0-rc.3 起 CUA/内置 `computer-use` skill 默认开启，且执行会话使用 **Standard** 预设（chat 只暴露 `web_search`/`web_fetch`）。
5. **导出确认/风控/打印行为**：是否存在“确认导出”之外的业务确认、短信/UKey 签名、审批流、下载次数限制；旧 ERP 是否默认物理打印机、能否安全“打印到文件”。
6. **真实数据脱敏**：PDF/截图遮罩、账号/户名/税号/发票号识别、保留位数是否满足组织要求；脱敏映射本机受限。
7. **对账规则（发票）**：匹配键（发票代码+号码 / 数电票号码）、金额/税额容差、日期容差、重复判定、差异处理由财务书面确认；默认零容差、只提示不调平。
8. **审批人/流程/应急联系人**：G0–G3 的人类角色、双人复核、留档、拒绝/超时升级；以及是否可用只读副本替代生产账套直查。

---

## 10. 限制与明确未做

- **未现场验证 / 需要真机真账户**：没有在真实网银、税控/电子税务局或旧 ERP 上执行；**真实 CUA 验证需要 macOS 14+/Windows 11 x64 真机与真实账户/账套**——本机为 WSL2 Linux，没有 CUA 运行时，未执行真机验证；干跑是合成数据回放，不代表真实系统行为或 UI 稳定性。所有 SOP 保持 `draft` / `not-field-validated`，**需现场验证**。
- **不接真实系统**：包内没有银行/税控/ERP 的凭据、地址、SDK、API 调用；`sim/dry_run.py` 不进行网络 I/O。
- **不做引擎/解析器/连接器**：不实现 CUA 引擎、不重复 `dsh-bankrec`/`dsh-einvoice`/`dsh-ap-three-way`/`dsh-fintax` 的解析对账、不做 `dsh-kingdee` 的云 API 连接器；与这些工具的集成**未测试**。
- **不做支付/申报/开票/记账**：任何写入、审核、过账、结账、开票、申报、缴税、勾选确认、支付、代发、签约都明确禁止；本包不是这些动作的工具或建议。
- **不构成税务/会计/法律意见**；对账/差异/控制总额仅为本地确定性计算与提示，需人类复核。
- **skill 未安装/未在真实 DSH profile 加载验证**；`install_skill.py` 只负责复制文件；安装后需自行确认 DSH 版本、skills 发现路径、**Standard** 预设与权限策略。
- **npm 未发布、本轮不 push**：GitHub 仓库已存在；npm 尚未发布（token 阻塞）；本次开发只做本地 commit、不发布、不 push；没有写入真实 `~/.dsh`、没有改 `/home/yy/deepseek-harness`（只读核对文档）。
- **市场核实的局限**：见 `MARKET-VERIFICATION.md` §1/§7（未检索私有仓/商业 RPA 模板；GitHub 代码搜索触发限速；npm 搜索噪声）。
- **平台限制**：官方 CUA 不支持 WSL/Linux（0.3.0-rc.3 仍如此）；本包在 Linux/WSL 上只能运行校验、干跑与 skill 安装，不能执行真实 CUA。
- **环境核对记录（2026-12-17，非现场验证）**：WSL2 Ubuntu 上 `dsh --version` = `0.3.0-rc.3`（Linux 无 CUA 原生提供方）；Windows 宿主的 `dsh --version` 同为 `0.3.0-rc.3`，默认 profile dump 可见 `ui-cua`/`cua-runtime`/`cua-windows` 与 `preset-chat` 的 `allow: [web_search, web_fetch]`。**未在 Windows 上执行真实 CUA**：真实 CUA 需要解锁桌面、应用授权、人工审批与会花费/使用凭据的模型提供方，本会话是无 GUI 的开发子代理，不使用真实账户/凭据/预算；因此不记录任何"已验证"结论。

---

## 11. 后续（需要时）

1. **现场验证**：选 1 家测试账户/账套（银行、发票、旧 ERP 各 1 个），按 `needs_on_site_validation` 逐项记录证据；把结果写回 `validation.validated_against`/`validation_evidence` 与 `needs_on_site_validation[*].status`。
2. **真实 CUA 试跑**：在受支持的 macOS/Windows 桌面端，用测试账户按 SOP 执行一次；保存脱敏证据与 manifest；任何 UI 差异更新到 SOP 并补现场基线。
3. **与相邻工具联调（可选）**：把银行/发票导出交给 `dsh-bankrec`/`dsh-einvoice`/`dsh-ap-three-way` 做本地对账；用 `install_skill.py`（或手工复制）安装到项目 skills，在 **Standard** 预设中验证；如确有需要再评估/实现声明 `dsh.bundle.patch` 的 DSH bundle；验证 0.3.0 正式版兼容。
4. **npm 发布（需用户明确决定）**：npm 尚未发布；发布前先补有效 token 与现场验证证据（npm Trusted Publishing 需包已存在）。

---

## 12. 参考

- [DSH 用户指南：自动电脑操作（Computer Use）](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/user/guide/computer-use.zh.md)
- [DSH 子系统：计算机操作（CUA）](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/computer-use.zh.md)
- [DSH CUA 包参考（@deepseek-ai/dsh-cua）](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/computer-use/cua/README.zh.md)
- [DSH 用户审批](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/approval.zh.md) ｜ [DSH Skills](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.zh.md)
- [DeepSeek API Docs: Computer Use](https://api-docs.deepseek.com/zh-cn/guides/computer_use/)
- 市场核实：[MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)；前序内部复核：`01-research/dsh-linux-seeds-2026-12-14/OVERLAP.md`、`OVERLAP/08-market-vertical-institutions.md`
- 相邻项目：`PerryLink/dsh-bankrec`、`PerryLink/dsh-einvoice`、`PerryLink/dsh-ap-three-way`、`fleekelon/dsh-fintax`、`maxwell-feng/dsh-kingdee`、`GuoMonth/dsh-erp`、`wenxueliu/dsh-sop`、`Aaronaferns/cua-replay`
