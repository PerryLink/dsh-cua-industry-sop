# dsh-cua-industry-sop

[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE) [![DSH plugin](https://img.shields.io/badge/dsh--plugin-✅-green)](https://github.com/topics/dsh-plugin)

简体中文 | [English](README-en.md)

**面向 DeepSeek Harness 的只读行业 CUA SOP 套件与技能包：覆盖银行对账单、发票对账与传统 ERP 报表导出，内置审批闸门、断点续跑与双哈希脱敏证据校验（当前为 `draft` / 合成演练验证状态）。**

<!-- automd:compat -->
DSH `>=0.4.0-rc.1 <0.5.0-0`（已适配 `0.4.1-alpha.1` PTC 默认模式） · Node `^24.22.3 || >=26.13.1` · Apache-2.0 · Zero npm runtime dependencies
<!-- /automd:compat -->

<!-- automd:npm-downloads -->
> npm 累计下载量：**763**（2026-12-19 至 2026-12-21，[官方 API 核验](https://api.npmjs.org/downloads/point/2026-12-19:2026-12-21/dsh-cua-industry-sop)；npm 官方口径，含 CI/镜像/爬虫）
<!-- /automd:npm-downloads -->


### 装完后第一句试试

> 在 Standard 预设下查看 `cua-industry-sop` 技能的三条只读行业 SOP 与审批闸门，或在本地运行 `npm run verify` 执行离线合成演练。

## 简介

`dsh-cua-industry-sop` 为 DeepSeek Harness 提供三条面向企业财务与后台系统的只读 Computer-Use Agent（CUA）标准作业程序（SOP）及配套的 `cua-industry-sop` 技能。每条 SOP 均以只读导出为唯一目标，在关键步骤强制挂起等待人工单次审批，并输出可校验的原始/脱敏双 SHA-256 证据清单。

> **状态声明（`draft` / `not-field-validated`）**：本仓库当前仅完成离线合成环境干跑（`sim/dry_run.py --all`）、JSON Schema 2020-12 校验（`validate.py --all`）及自动化单元测试（Python `pytest` 与 Node 契约测试），尚未接入真实银行或 ERP 系统。真实落地前须在 macOS 或 Windows 实体机上配合只读账号与 `Standard` 预设完成 `PILOT.md` 中的 `needs_on_site_validation` 现场验证清单。

## 快速上手

1. 安装插件包：

```sh
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

2. 验证插件配置与本地干跑：

```sh
# macOS / Linux
dsh --profile <profile> --dump-config | grep dsh-cua-industry-sop
# Windows PowerShell
dsh --profile <profile> --dump-config | Select-String dsh-cua-industry-sop
npm run verify
```

> **使用前注意**：本插件为**纯技能 SOP 包（CLI 安装，Desktop GUI 列表显示 `not-bundle` 属正常现象）**。如需单独将技能写入本地 DSH 技能目录，可运行 `python3 install_skill.py`。卸载请执行 `dsh plugin --profile <profile> remove dsh-cua-industry-sop`。


### 从 DSH Desktop 市场安装

所有 PerryLink 插件均可在 DSH Desktop 内置市场中浏览：**市场 → 来源 → 添加来源 → 粘贴** `https://perrylink-dsh-catalog.perrylink.workers.dev/catalog-source.json` **→ 选中**。安装仍需通过市场的 npm 身份校验与你的确认。

## 核心能力

- **三条标准只读行业 SOP**：覆盖 `sops/bank-statement-export.yaml`（银行网银对账单导出）、`sops/invoice-reconciliation-export.yaml`（发票与对账单导出）与 `sops/legacy-erp-report-export.yaml`（传统 ERP 报表导出），每条均包含 14 个结构化步骤。
- **四处 Fail-Closed 人工审批闸门（G0–G3）**：所有关键界面跳转与导出确认均采用 `approve_once` 单次审批，不保留持久放行权限。
- **双哈希证据与 Schema 校验**：产出原始与脱敏双 SHA-256 证据清单，通过 `schema/sop.schema.json` 与 `schema/evidence.schema.json`（JSON Schema 2020-12）严格校验。
- **离线合成演练与节点技能注册**：通过 `lib/index.js` 与 `cordis.patch.yml` 向宿主注册 `cua-industry-sop` 技能，并附带可离线复现的 Python 校验器与干跑模拟器。

## 工作原理

插件在 Node 侧通过 Cordis bundle 注册 `cua-industry-sop` 技能，向 Agent 暴露三条只读 SOP 规范与审批约束。执行流程严格遵循“前置核验（G0）→ 只读检索与筛选（G1）→ 报表/对账单导出确认（G2）→ 双哈希证据落盘与脱敏归档（G3）”的 14 步状态机；任何一步触发写操作弹窗或越界动作都会进入异常恢复并中止流程。

## 命令、工具与界面

| 组件 | 入口 | 用途 |
|---|---|---|
| DSH 技能提供者 | `lib/index.js` / `cordis.patch.yml` | 向宿主注册 `cua-industry-sop` 技能 |
| 离线干跑模拟器 | `npm run dry-run`（`python3 sim/dry_run.py --all`） | 在合成环境中全量演练三条 SOP |
| 结构与证据校验器 | `npm run validate`（`python3 validate.py --all`） | 依据 JSON Schema 2020-12 校验 SOP 与证据 |
| 综合验收脚本 | `npm run verify` | 顺序执行 dry-run、validate、pytest 与 Node 测试 |
| 独立技能安装脚本 | `npm run install-skill`（`python3 install_skill.py`） | 将 `skill/` 安装到本地 DSH 技能目录 |

## 配置

插件通过 `cordis.patch.yml` 挂载，默认无需额外配置键。SOP 列表、闸门定义与校验命令详解见 [docs/configuration.md](docs/configuration.md)。

```yaml
- insert:
    - id: dsh-cua-industry-sop
      name: dsh-cua-industry-sop
```

## 安全边界、权限与已知限制

- **8 类严格禁止动作**：明确禁止 `payment`、`tax_filing`、`credentials`、`write`、`security_bypass`、`data_exfiltration`、`evidence_tampering`、`scope_creep`。
- **9 类异常恢复与中止**：遇到 `unexpected_write_dialog` 等意外写弹窗必须立即 abort，严禁尝试绕过或点击确认。
- **预设与环境限制**：DeepSeek Harness 的 Chat 预设不包含 CUA 工具，真实演练须切换至 `Standard` 预设并在 macOS/Windows 实体机上使用只读账号。
- **未做现场生产验证**：`PILOT.md` 试点模板尚未执行，请勿将本草稿直接用于未经核验的生产网银或 ERP 操作。

## 兼容性

- **DeepSeek Harness**：`>=0.4.0-rc.1 <0.5.0-0`（已适配 `0.4.1-alpha.1` PTC 默认模式）
- **Node.js**：`^24.22.3 || >=26.13.1`（零 npm 运行时依赖）
- **Python**：用于运行 `validate.py`、`sim/dry_run.py` 与 `pytest` 测试套件

## 扩展与进阶

可参照 `sops/` 中的现有 YAML 与 `schema/sop.schema.json` 编写新的只读行业 SOP，使用 `python3 validate.py --all` 与 `python3 sim/dry_run.py --all` 校验闸门覆盖率、禁止动作清单与双哈希证据格式后再纳入试点。

## FAQ

- **现在可以直接连真实网银或 ERP 吗？**
  不可以。当前处于 `draft` / `not-field-validated` 状态，仅通过离线合成验证；上机前须按 `PILOT.md` 使用只读账号完成现场核验。
- **为什么在 Chat 预设下无法执行 SOP？**
  Chat 预设未启用 CUA 桌面操作工具，请切换到 `Standard` 预设并在实体机桌面环境运行。
- **遇到意外弹窗或写操作提示会怎样？**
  SOP 内置的 9 类异常恢复策略规定，遇到 `unexpected_write_dialog` 等写弹窗必须立即中止（abort），由人工接管。

## 生态与互操作

本插件属于 PerryLink DeepSeek Harness 插件家族，可与审计日志、密钥隔离及财务核对类插件协同使用。完整 99 个插件清单见 [docs/family.md](docs/family.md)。

## 开发与许可证

- 本地验证：`npm run verify`（执行干跑、Schema 校验、Python `pytest` 与 Node 测试）
- 许可证：Apache-2.0（见 [LICENSE](LICENSE)）

<!-- automd:footer -->
© PerryLink · Apache-2.0 · [GitHub](https://github.com/PerryLink/dsh-cua-industry-sop)
<!-- /automd:footer -->
