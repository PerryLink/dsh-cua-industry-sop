# 市场核实：行业 CUA SOP（网银 / 税控 / 旧 ERP）是否仍为空白

- 核实日期：**2026-12-15**（Asia/Shanghai，约 18:10–18:35）
- 核实对象：`04-build/dsh-gap-mvp-2026-12-15/cua-sop/` 立项前的市场查重
- 结论：**仍为空白**——在公开可检索的 DSH 生态（npm registry、GitHub 仓库/代码搜索、网页）中，**没有发现完整的“网银/税控/旧 ERP 行业 CUA SOP 包”**；相邻实现集中在 CUA 引擎、离线财务核对、云 ERP API 连接器、通用 SOP/清单引擎与“遗留系统记录-回放”研究，均不覆盖“只读导出 + 每步校验点 + 人工审批门 + 证据哈希/脱敏 + 失败恢复/回滚”的行业 SOP 交付。
- 策略：**不重复造引擎/解析器/连接器**；本包只交付行业 SOP 内容 + 机器可读 schema/validator + 合成干跑 + 证据与审批门规范 + DSH skill 包装；不声明兼容任何具体银行/税控/ERP 版本，全部标 **需现场验证**。
- 后续更新：**2026-12-17** 按 DSH `0.3.0-rc.3` 复核了基线影响（CUA 默认开启、`offerSkill` 默认注册、chat 预设只留 `web_search`/`web_fetch`），见 **§9**；§1–§8 保留 2026-12-15 检索时的原始记录。

---

## 1. 方法与口径

| 来源 | 做法 | 口径/局限 |
|---|---|---|
| npm registry | 直接调用 `https://registry.npmjs.org/-/v1/search` 与包元数据接口；检索词见 §2 | `total` 为模糊相关数，噪声很大；只采信名称/描述/README 命中，不把 total 当精确计数；npm 搜索索引可能滞后 |
| GitHub 仓库搜索 | GitHub REST `/search/repositories`（认证请求），检索词与命中数见 §3 | 星标/推送时间为 2026-12-15 快照；关键词搜索不是完备枚举，私有仓/未加关键词的仓可能漏检 |
| GitHub 代码搜索 | `/search/code`（认证请求），检索 `cua_run_code`、`CUA SOP`、`dsh-cua` 等；见 §4 | 7 次查询后触发速率限制，后续中文/组合查询未完成；“0 命中”只代表该查询当下无结果 |
| 网页检索 | `web_search`（中英文查询：DSH CUA SOP、网银/税控/旧 ERP、DeepSeek Harness Computer Use 等） | 结果只作旁证；外部网页可能有推广/过期内容 |
| 前序内部复核 | 2026-12-14 的 `01-research/dsh-linux-seeds-2026-12-14/OVERLAP.md`、`OVERLAP/08-market-vertical-institutions.md`、`05-connectors-vertical.md` | 与本轮独立检索交叉验证；本轮不直接复用其星数/下载数作为现值 |
| 凭据 | GitHub 认证检索使用工作区令牌加载器 `00-live/_key.mjs`（每次从文件读取，未回显、未写入本包） | 遵守 `AGENTS.md` §0.5；本文件不含任何令牌 |

> **未核实/局限**：① 私有仓库与未公开的客户交付物无法检索；② 商业 RPA 厂商（UiPath、影刀、来也、实在智能等）可能有网银/税控模板，但不是开放的 DSH CUA SOP 包，本轮**未**逐家审计；③ 中文关键词在 npm/GitHub 搜索中噪声极大，只能作量级参考；④ “未发现”不等于“绝对不存在”。

---

## 2. npm 检索记录

主要查询（按时间先后；`size=8/10`）：

| 查询 | 关键命中（版本 / 日期 / 性质） | 是否行业 CUA SOP |
|---|---|---|
| `dsh cua` | `@deepseek-ai/dsh-cua@0.2.1-alpha.3`（2026-10-14，共享 CUA 对象/授权/日志）；`@deepseek-ai/dsh-cua-bundle`；`@deepseek-ai/dsh-cua-mcp@0.2.3-alpha.1`；`@deepseek-ai/dsh-cua-windows@0.2.3-alpha.1`；`@deepseek-ai/dsh-cua-macos@0.2.3-alpha.1`；`dsh-cua-driver@0.1.3`（2026-12-15，trycua/cua-driver 桥）；`dsh-cua-driver-indicator-provider@1.0.1` | 否：全部是引擎/桥/权限层 |
| `dsh sop` | `dsh-sop@0.0.1`（2026-09-09，名称预留、首版开发中）；`@liuhange/dsh-sop-runner@0.1.5`（门店 SOP 自检/照片/JSONL）；`dsh-sop-agent-teams@0.1.0`（SOP 驱动多 Agent）；`dsh-sop-sync-check@0.2.12`（FMEA/控制计划一致性）；`@nangeagi/dsh-sop-capsules@0.2.0`（SOP 胶囊库） | 否：通用 SOP/清单/同步，无行业 CUA 流程 |
| `dsh bank` / `dsh bankrec` | `dsh-bankrec@0.2.2`（2026-11-22，PerryLink；CSV/CAMT.053/MT940 流水入库、1:1 对账、xlsx 底稿；本地离线）；`dsh-finops-suite@0.1.1` | 否：离线文件核对，不含 CUA 导出 |
| `dsh tax` / `dsh 税务` / `dsh 税控` | `dsh-fintax@0.9.3`（2026-12-12，跨境月结 + 国内对公银行回单离线核销）；`@hanjixin/dsh-tool-tax@1.2.0`（税务计算/筹划）；`dsh-invoice-check@0.1.4`；`dsh-invoice-ledger@0.1.8`；`@deepwhale-cn/dsh-industry-tax@0.1.0` | 否：离线算税/核对/解析，不是界面 SOP |
| `dsh einvoice` / `dsh 发票` | `dsh-einvoice@0.3.2`（2026-11-22，PerryLink；OFD/XML 发票入库、解析、去重、本地归档）；`@ethanyoq/dsh-invoice-downloader@0.2.1`（IMAP 下载+OCR+Excel）；`dsh-tool-invoice@1.0.0` | 否：文件级解析/归档/邮件下载，不操作 ERP/税控界面 |
| `dsh erp` | `@guosheng_047/dsh-erp@0.1.7`（2026-12-01，Adapt ERP；侧栏浏览器学习 ERP 站点、本地索引、写入需新鲜审批；目标 DSH 0.2.2-rc.5）；`@whyshu/argent@0.17.0`（2026-12-14，企业 ERP 连接/机器任务通道）；`dsh-plugin-m10-erp@0.1.17`（本地库存 ERP 面板）；`@us_momo/dsh-erp-analysis@1.18.0` | **相邻**：浏览器 ERP 学习/审批，但不是行业 SOP 包，也没有银行/税控/旧 ERP 报表 SOP 与证据清单标准 |
| `dsh kingdee` / `dsh 金蝶` | `dsh-kingdee@0.25.0`（2026-12-15，maxwell-feng；金蝶云星空 WebAPI 类型化工具，含查询/保存/提交/审核/反审核/删除）；`seletatech/dsh-kingdee-erp`；`LittleBeaverStudio/kingdee-portal` | 否：云 ERP API（且部分为写工具），不是旧 ERP 只读 CUA 界面 SOP |
| `dsh 用友` | 无 DSH 用友连接器命中（仅噪声） | 否 |
| `dsh 网银` / `dsh 回单` / `dsh 申报` | 仅 `dsh-fintax`、`dsh-invoice-*` 等离线工具；其余为噪声 | 否 |
| `cua sop` / `computer use sop` | 仅 `@deepseek-ai/dsh-cua*`、`@trycua/cua-driver` 等引擎；无行业 SOP | 否 |
| `bank statement automation agent` / `bank reconciliation computer use` / `computer use ERP legacy` | 通用 agent/桌面沙箱/银行 SDK；无 DSH SOP | 否 |
| `dsh 财务` / `dsh 对账`（GitHub 侧） | 见 §3：财务助手、账本、个人对账、成本对账；无银行/税控 CUA SOP | 否 |

关键包 README 核对（元数据 + README 摘要）：

- `dsh-bankrec`：只做本地流水/GL 对账与底稿，README 明示“不适用于自动调整分录或回写银行/ERP”；无界面操作，无网银导出。
- `dsh-einvoice`：纯本地 OFD/XML 解析/去重/归档，README 明示“无网络、不连税务机关/ERP”；不是税控/电子税务局界面导出。
- `dsh-fintax`：离线解析 17 通道账单与国内对公银行回单、Stage 3 五键核销；演示/导出在本机；不是 CUA 导出 SOP。
- `dsh-kingdee`：金蝶云星空 WebAPI；云 API 路线，且工具集包含写操作；与“旧 ERP 只读界面”互补而非重复。
- `@guosheng_047/dsh-erp`：侧栏浏览器 + 本地 SQLite 索引，“ERP write waits for a fresh approval”；目标 DSH 0.2.2-rc.5，桌面验收待完成；无银行/税控/报表 SOP、无哈希/脱敏/回滚/审批门清单。
- `dsh-click`：Windows UIA 桌面控制，“每个 mutating action 由审批门控”；是引擎/安全层，不是行业 SOP。
- `dsh-sop`（npm 0.0.1）：名称预留；GitHub `wenxueliu/dsh-sop` 是通用 DAG SOP 引擎（每步独立 Session，要求 `dsh >= 0.2.2-rc.3 < 0.3.0`），不含行业模板。

---

## 3. GitHub 仓库检索记录

认证搜索，仓库搜索命中（截至 2026-12-15）：

| 查询 | total | 代表命中 / 判读 |
|---|---|---|
| `dsh cua sop` | 0 | — |
| `dsh 网银` | 0 | — |
| `dsh 税控` | 0 | — |
| `dsh 回单` | 0 | — |
| `dsh erp cua` | 0 | — |
| `dsh computer use sop` | 0 | — |
| `cua sop bank` | 0 | — |
| `computer use bank reconciliation` | 0 | — |
| `computer use tax filing` | 11 | 均为无关项目（报税小工具、题库等） |
| `computer use erp legacy` | 2 | `yonahs-wonderful/restaurant-depot-cu-mocks`（★0，2026-08-17，mock 旧 ERP/发票门户页面供 CUA 演示）；`api-evangelist/minicor`（★1，API 画像） |
| `legacy erp automation agent` | 5 | `graft-org/graft`（★2，2026-07-16，遗留系统工具契约）；`ujvaripeter/Automated-Login-Agent...`；`dreduardoliceagac-create/agente-facturacion-cfdi` 等 |
| `bank statement export agent` | 8 | 多为 PDF 解析/记账 agent（`HarshithaG2619/Statement-Analyzer-AI-Agent`、`alextran8320/pia-bank-statement`、`ThuoBrian/bsr-agent` 等），无 DSH SOP |
| `invoice export erp sop` | 0 | — |
| `网银 回单 自动化` | 0 | — |
| `税控 自动化 发票 导出` | 0 | — |
| `旧ERP 自动化 查询` | 0 | — |
| `cua-replay` | 12 | `Aaronaferns/cua-replay`（★1，2026-12-02，旧 Web ERP 任务学习后回放、预点击账本保“恰好一次付款”）；`ShreyPatel4/cua-record-replay`（★0，2026-09-16，遗留后台 UI 记录回放）；`yutthaphon/cua-driver-local`（★0，2026-11-06，Windows cua-driver agent skill：按应用 profile + 可回放 recipe）；`zhangweiooy/cua-pywin` 等 |
| `dsh sop` | 44 | `gaog88666-boop/dsh-legal-workbench`（★20，SOP 查询/笔记）；`PerryLink/dsh-research-skills`（★3，研究 SOP）；`PerryLink/dsh-sop-sync-check`（★3）；`wangqiqi/planrun`（★2，plan-run-verify-release）；`wenxueliu/dsh-sop`（★0，通用 DAG 引擎）；`JOJO-Adam/dsh-opc-ops`（★0） |
| `dsh 财务` | 26 | 财务助手/财报分析/个人财务/量化；无 CUA SOP |
| `dsh 对账` | 32 | 账本、成本对账、项目对账、个人账单；无银行/税控 CUA SOP |
| `dsh 发票 导出` | 0 | — |
| `dsh kingdee` | 4 | `maxwell-feng/dsh-kingdee`（WebAPI）、`seletatech/dsh-kingdee-erp`、`LittleBeaverStudio/kingdee-portal`、`Drivpe/dsh-kingdee-knowledge` |
| `dsh 用友` | 0 | — |
| `dsh erp` | 16 | `liangdabiao/dsh-ecom-agent`（★8，含领星 ERP 只读 API）；`GuoMonth/dsh-erp`（★1）；`dengkun0/dsh-erp-bridge`（双向 ERP 集成/签名事件/审批门）；`xzl197/dsh-superagent-erp` 等 |
| `dsh tax` | 23 | `flying-ovaltine/dsh-taxscale`（★1，税务诊断/凭证复核/算税/申报技能——未逐仓审计，非 CUA 界面 SOP 的迹象）；`Mingfeiya/dsh-tax-assistant`；`PerryLink/dsh-einvoice` |
| `dsh bank` | 52 | `PerryLink/dsh-bankrec`（★3）、`PerryLink/dsh-mask` 等；无 CUA SOP |
| `dsh computer use` | 281 | 引擎/桥：`helloHub1212/dsh-windows-mcp`（★3755）、`Yu-tao-Li/dsh-computer-use-win`（★1184）、`Anionex/dsh-computer-use`（★119）、`mounta1n-18/dsh-computer-use`、`copylee711/dsh-computer-use`、`LJL454/dsh-computer-use`、`netease-youdao/LobsterAI`（★6730，桌面 agent）等；无行业 SOP 命中 |
| `computer use bank tax erp` | 0 | — |

结论：与“网银/税控/旧 ERP 行业 CUA SOP”最接近的公开项目是：

1. **`GuoMonth/dsh-erp`（Adapt ERP）**：DSH 内的浏览器 ERP 工作区/知识索引/写入审批；但它是“在浏览器里看 ERP + 写入前审批”的通用能力，不是行业 SOP 包，不覆盖银行回单/流水、发票/税控导出与对账、旧 ERP 报表导出，也没有证据 manifest、字段级脱敏、回滚/隔离、现场验证清单等交付物。
2. **`wenxueliu/dsh-sop`**：通用 SOP DAG 引擎；不含行业内容，且 engines 范围是 `>=0.2.2-rc.3 <0.3.0`，与本包 0.3.0-rc.2 文档基线不同；可作为未来运行时而非内容替代。
3. **`Aaronaferns/cua-replay` / `ShreyPatel4/cua-record-replay`**：记录-回放/“恰好一次”研究，面向旧 Web ERP 任务（含付款）；不是 DSH、不是只读、不是网银/税控 SOP。
4. **`yutthaphon/cua-driver-local`**：cua-driver 的 Windows agent skill + 按应用 profile/recipe；泛用桌面操作，不是 DSH 行业 SOP，也不含银行/税控/ERP 流程与审批/证据规范。
5. **`yonahs-wonderful/restaurant-depot-cu-mocks`**：mock 旧 ERP/发票门户页面；可佐证“用模拟页面做 CUA 演示”的可行性，但无 SOP 内容、无 DSH 集成。

---

## 4. GitHub 代码搜索记录

| 查询 | total | 判读 |
|---|---|---|
| `"cua_run_code" bank` | 5 | 无关 TSX/计划文档/会话快照/日报；未发现银行 SOP 实现 |
| `"cua_run_code" erp` | 647 | 绝大多数为 `deepseek-ai/deepseek-harness` 文档/包（CUA 文档含 “erp” 等词），非行业 SOP |
| `"cua_run_code" tax` | 271 | 同上，DSH 文档/包命中；非行业 SOP |
| `"cua_run_code" sop` | 67 | DSH 文档/`ui-tool`、`tan000tan/dsh-solidworks` 的 `PROJECT_STATE.md` 等；非行业 SOP |
| `"cua_run_code" invoice` | 1 | `agentspulse/agentspulse.github.io` 教程，无关 |
| `"CUA SOP"` | 48 | 全部为无关项目（学习平台、LIMS、数据分析等） |
| `"dsh-cua" sop` | 282 | DSH 文档/包、`dataelement/dsh-desktop`；非行业 SOP |
| `"computer use" "bank statement" dsh` 等 | — | 触发 GitHub 速率限制，未完成；属于本轮残余未知 |

结论：公开代码中**没有**以 `cua_run_code` 实现银行回单/流水、发票/税控导出或旧 ERP 报表 SOP 的仓库；`cua_run_code` 的公开用法几乎都来自 DSH 自身文档/示例。

---

## 5. 网页检索与相邻产品

- **ITPUB 博客《DeepSeek Harness会取代RPA吗？企业如何保留已有自动化资产？》**：明确指出“对于部分缺少开放 API 的老旧 ERP、财务和网银系统，RPA 依然是连接这些软件的重要手段”（https://blog.itpub.net/70047400/viewspace-3192006/）。这从侧面说明该场景真实存在，但文章讨论的是 RPA 资产，而非 DSH 行业 SOP 包。
- **DeepSeek API Docs：自动电脑操作 / Computer Use**：2026-12-15 读取时写着 DSH 内置 CUA 默认关闭、智能体只能操作已授权应用（https://api-docs.deepseek.com/zh-cn/guides/computer_use/）；**DSH 0.3.0-rc.3（2026-12-16 发布）已改为默认开启**（仅 macOS/Windows），见 §9。引擎能力已有，行业 SOP 仍缺。
- **`dsh-duizhang`（mario03690）**：银行/信用卡账单 PDF 与发票批量转台账表，`reconcile_ledger` 对账；文件/PDF 路线，不是 CUA 界面导出，也没有网银/税控/旧 ERP 操作步骤与审批门/证据包。
- **`dsh-netcafe`**：发票批量抽取到台账表；文件/LLM 抽取，不是界面 SOP。
- **`dsh-office-com`**：COM 驱动本机 Office；Office 自动化，不是银行/税控/ERP 界面 SOP。
- **Compliance Skills（`payroll-payment-bank-check-free`、`platform-settlement-check-free`、`payment-fee-check-free` 等）**：离线核对表/规则检查；不含 CUA 操作、审批门与证据 manifest。
- **`dsh-plugin-computer-use`、`dsh-windows-mcp`、`dsh-computer-use-win`、`dsh-click`、`dsh-cua-driver`**：CUA 引擎/桥/安全层；不是行业 SOP。

前序内部复核（2026-12-14）亦把“行业 CUA SOP（网银/税控/旧 ERP）”列为 **C12 真空白**：
- `01-research/dsh-linux-seeds-2026-12-14/OVERLAP.md`：C12 判定“保留（真空白，且适合你）”，30 天第一版为“1 个网银回单 SOP + 测试账户”。
- `OVERLAP/08-market-vertical-institutions.md` §0.7：“行业 CUA SOP：真空白。CUA 引擎拥挤……但网银/回单/税控/开票/电子税务局 SOP 包 = 0”。
- `05-connectors-vertical.md` Top 3 之一：“行业 CUA SOP 包（网银/税控/旧 ERP）”。

本轮独立检索与上述结论一致。

---

## 6. 策略结论：做什么、不做什么

**做（本包）**

1. 三条只读行业 SOP：银行回单/流水导出、发票/单据导出与对账、旧 ERP 查询/报表导出；每条含目标、适用/不适用、前置授权、14 步、每步校验点、G0–G3 人工审批门、证据/哈希/脱敏、失败恢复/回滚、禁止动作、现场验证清单。
2. 机器可读 YAML + JSON Schema + 语义校验器 + 负例测试；校验器硬性检查只读、禁止动作、审批门 fail-closed、证据覆盖、字段级脱敏、未验证声明。
3. 合成数据干跑（含 GBK 旧 ERP 报表、对账差异、脱敏与哈希）与可复算证据 manifest；全部输出可重复生成。
4. DSH `SKILL.md` 包装 + 执行检查单 + `install_skill.py` 最小安装包装；说明官方 CUA 平台限制、截图/模型边界、与审批策略的区别；未安装到任何真实 profile，也未在真实 profile 中加载验证。

**不做（避免重复/越界）**

- 不做 CUA 引擎/桥/权限层（官方与社区已拥挤，见 §2–§4）。
- 不重复实现离线流水/发票对账解析器（`dsh-bankrec`、`dsh-einvoice`、`dsh-ap-three-way`、`dsh-fintax` 已存在；本包输出可交给它们本地处理，但**未做集成测试**）。
- 不做云 ERP API 连接器（`dsh-kingdee` 等已有；旧 ERP 若有 API/只读副本应优先使用，本 SOP 仅覆盖无 API 的只读界面路径）。
- 不做通用 SOP DAG 引擎（`wenxueliu/dsh-sop` 等已有）或门店清单应用（`@liuhange/dsh-sop-runner`）。
- 不碰转账/支付/开票/申报/记账/审批写入；不输入真实密码/验证码/UKey 口令；不接真实银行/税控/ERP；不发布、不 push。
- 不声称已验证任何银行/ERP 版本；未完成现场验证前保持 `not-field-validated` / `draft`。

**潜在协作/补充**：`GuoMonth/dsh-erp` 的浏览器 ERP 知识索引与写入审批可作相邻能力；`dsh-click` 的 Windows UIA 审批/审计可作为 CUA 引擎替代；`wenxueliu/dsh-sop` 可作为后续运行时；`dsh-bankrec`/`dsh-einvoice` 可作为本地对账下游。是否合作由维护者决定；本包不依赖它们。

---

## 7. 残余不确定性与复跑建议

- **未核实**：私有仓/未公开客户交付；商业 RPA 模板；GitHub 代码搜索 7 次后的残余查询；`flying-ovaltine/dsh-taxscale` 是否含任何界面自动化（仅看描述，未读源码）；npm 搜索索引滞后。
- **复跑建议**（任一日期 ≥ 2027-01 时）：
  1. npm：`curl 'https://registry.npmjs.org/-/v1/search?text=dsh%20cua%20sop&size=20'`、`text=dsh%20bankrec`、`text=dsh%20einvoice`、`text=dsh%20erp`、`text=dsh%20sop`、`text=cua%20sop`。
  2. GitHub：仓库搜索 `dsh cua sop`、`dsh 网银`、`dsh 税控`、`dsh 回单`、`dsh erp cua`、`computer use bank reconciliation`、`computer use erp legacy`、`cua-replay`；代码搜索 `"cua_run_code" bank`、`"cua_run_code" invoice`、`"cua_run_code" sop`。
  3. 目录侧：`dsh-plugin-catalog`（2026-12-15 为 15,714 条；可下载后按 `cua`/`sop`/`网银`/`税控`/`回单`/`ERP` 关键词过滤），以及 dsh.so / dshbase / dshmarket。
  4. 若发现完整实现，优先引用/协作而非重复；仅当仍缺“行业只读 SOP + 审批/证据/脱敏/回滚”时继续维护本包。

---

## 8. 证据来源（本轮 + 前序）

**本轮检索（2026-12-15）**
- GitHub 关键仓库：https://github.com/GuoMonth/dsh-erp 、https://github.com/wenxueliu/dsh-sop 、https://github.com/Aaronaferns/cua-replay 、https://github.com/ShreyPatel4/cua-record-replay 、https://github.com/yutthaphon/cua-driver-local 、https://github.com/yonahs-wonderful/restaurant-depot-cu-mocks 、https://github.com/graft-org/graft 、https://github.com/PerryLink/dsh-bankrec 、https://github.com/PerryLink/dsh-einvoice 、https://github.com/maxwell-feng/dsh-kingdee 。
- npm registry search：`https://registry.npmjs.org/-/v1/search?text=...`（包元数据：`https://registry.npmjs.org/<pkg>`）。
- 关键包：`@deepseek-ai/dsh-cua`、`@deepseek-ai/dsh-cua-mcp`、`dsh-cua-driver`、`dsh-windows-mcp`、`dsh-computer-use-win`、`dsh-click`、`dsh-bankrec`、`dsh-einvoice`、`dsh-fintax`、`dsh-kingdee`、`dsh-ap-three-way`、`dsh-sop`、`@liuhange/dsh-sop-runner`、`@guosheng_047/dsh-erp`、`@whyshu/argent`、`dsh-plugin-m10-erp`、`dsh-invoice-ledger`、`dsh-invoice-check`、`@ethanyoq/dsh-invoice-downloader`。
- GitHub 仓库：`GuoMonth/dsh-erp`、`wenxueliu/dsh-sop`、`Aaronaferns/cua-replay`、`ShreyPatel4/cua-record-replay`、`yutthaphon/cua-driver-local`、`yonahs-wonderful/restaurant-depot-cu-mocks`、`graft-org/graft`、`maxwell-feng/dsh-kingdee`、`PerryLink/dsh-bankrec`、`PerryLink/dsh-einvoice`、`flying-ovaltine/dsh-taxscale`、`mario03690/dsh-duizhang`。
- 网页：ITPUB 博客（https://blog.itpub.net/70047400/viewspace-3192006/）、DeepSeek API Docs Computer Use（https://api-docs.deepseek.com/zh-cn/guides/computer_use/）、dshplugin.online / deepseek1024 插件页（`dsh-netcafe`、`dsh-duizhang`、`dsh-office-com`、`dsh-fintax`、Compliance Skills）、`dsh-plugin-computer-use` npm 页。

**前序（2026-12-14，本机只读）**
- `01-research/dsh-linux-seeds-2026-12-14/OVERLAP.md`（C12：行业 CUA SOP 真空白）
- `01-research/dsh-linux-seeds-2026-12-14/OVERLAP/08-market-vertical-institutions.md`（§0.7 行业 CUA SOP；市场重叠表）
- `01-research/dsh-linux-seeds-2026-12-14/05-connectors-vertical.md`（Top 3：财务 CUA SOP 包；`dsh-fintax` 等）
- 本机 DSH checkout `/home/yy/deepseek-harness` 文档（只读核对，未修改）：`docs/user/guide/computer-use.zh.md`、`docs/subsystems/computer-use.zh.md`、`packages/computer-use/cua/README.zh.md`、`docs/subsystems/approval.zh.md`、`docs/subsystems/skills.zh.md`；2026-12-15 检索时文档基线为 0.3.0-rc.2（2026-12-14 本地 checkout 状态），**未执行**真实 CUA。0.3.0-rc.3 复核见 §9。

---

## 9. DSH 0.3.0-rc.3 更新（2026-12-17）

- **基线**：DSH `0.3.0-rc.3`（npm 2026-12-16 发布；本机只读 checkout `d87fa15ef2`，`dsh --version` 实测 `0.3.0-rc.3`；Cordis 4.2.1）。复核日期 2026-12-17，平台 WSL2 Linux（无 CUA 运行时）。
- **rc.3 相关变更（只读核对升级指南与 CUA 文档，未执行 CUA）**：
  1. `ui-cua.enabled` 默认 `true`：在 macOS/Windows 上，未显式关闭的配置会加载 CUA 工具与窗口预览；应用授权与系统输入限制不变（"允许请求使用系统鼠标和键盘"仍默认关闭）。可在插件配置或 `cordis.patch.yml` 关闭。
  2. 原生提供方 `offerSkill` 默认 `true`：内置 `computer-use` skill 默认注册，会覆盖同层用户/自定义同名 skill，项目 skill 仍优先。本包 skill 名为 `cua-industry-sop`，不冲突。
  3. chat 预设只提供 `web_search`/`web_fetch`，并省略工作目录提示；被排除工具返回 `UNKNOWN_TOOL`。执行本包需 **Standard** 模式/预设（或自定义 `preset-chat.config.plugins`；`sdk-preset` 可把默认预设设为 `standard`）。
  4. CUA 仍只支持 macOS 14+ / Windows 11 x64，**不支持 WSL/Linux**；关于问题超时的 `timeoutMs`/`watchTimeout`/`holdTimeout`/`ASK_TIMED_OUT` 是 additive，不改变本包门的人审语义。
  来源：`docs/upgrade-guide/v0.3.0-rc.2/{cua-default-enabled,computer-use-skill,chat-tools}/guide.zh.md`（指南归档在 rc.3 checkout）、`docs/user/guide/computer-use.zh.md`、`docs/subsystems/computer-use.zh.md`、`packages/computer-use/cua/README.zh.md`、`packages/bundle/web-app/presets/chat.patch.yml`。
- **对本包的影响**：市场结论（"行业 CUA SOP 仍为空白"）**不变**；README/SKILL/SOP 中的 DSH 基线从 rc.2 更新到 rc.3；skill 安装从"仅手工复制"增加 `install_skill.py`；未实现/未声称 DSH npm bundle（npm 尚未发布，且 0.3.0-rc.3 的 skill 发现按目录扫描即可加载）。
- **2026-12-18 状态增补**：本包 0.2.0 已实现可安装 DSH bundle（`package.json` 的 `dsh.bundle.patch`、`cordis.patch.yml`、无 npm 依赖的 Node skill provider），bundle 已在临时 `DSH_HOME`/profile 中验证 tarball 安装与 `--dump-config`，skill provider 已通过真实 `SkillRegistry` 集成测试；**仍未在 macOS/Windows 真机 + 真实只读账户上现场验证（not-field-validated），未做 npm 首发，未 push/tag**。上一条中"未实现/未声称 DSH npm bundle"是 2026-12-17 的历史状态。
- **2026-12-18 状态增补（0.2.1）**：仅新增银行流水只读导出试点模板 [`PILOT.md`](PILOT.md) 与 README/PUBLISHING/CHANGELOG 链接，版本 0.2.1；**模板尚未执行，没有客户、真实测试账户或真机 CUA 结果**。代码、依赖、CUA 默认值与审批行为未改，仍未现场验证、未做 npm 首发、未 push/tag。
- **2026-12-18 状态增补（0.2.2）**：`engines.dsh` 改为 `>=0.2.1-0 <0.4.0-0 || >=0.3.0-0 <0.4.0-0`（保留原 `0.2.x` 兼容；strict semver 现接受 `0.3.0-rc.4`）；在发布版 DSH `0.3.0-rc.4` 上复验 pytest 131 + Node 8（含真实 `SkillRegistry` 与临时 profile bundle 安装/`--dump-config`）。代码、依赖、SOP 内容、CUA 默认值与审批行为未改，仍未现场验证；**0.2.2 由 2026-12-18-rc4 发布流程首发到 npm**（首版 token bootstrap；后续 OIDC Trusted Publishing），本开发子代理未 push/tag/publish。
- **仍未验证**：真实银行/税控/ERP；真实 CUA。**真实 CUA 验证需要 macOS/Windows 真机与真账户**；当前 WSL2 Linux 环境不具备，未做真机验证，也未使用真实 API key/真实账户执行任何 CUA 动作。
- 本更新不改动 §1–§8 的历史检索记录与日期。
