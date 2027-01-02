# dsh-cua-industry-sop

**简体中文** | [English](README-en.md) | [繁體中文](README-zh-TW.md) | [日本語](README-ja.md) | [한국어](README-ko.md) | [हिन्दी](README-hi.md) | [Español](README-es.md) | [Português](README-pt.md) | [Français](README-fr.md) | [Deutsch](README-de.md) | [Русский](README-ru.md)

面向 **DeepSeek Harness（DSH 0.3/0.4.x）** 的只读行业 Computer-Use Agent（CUA）标准作业程序（SOP）与技能包：覆盖 `bank-statement-export`（银行对账单）、`invoice-reconciliation-export`（发票对账）与 `legacy-erp-report-export`（传统 ERP 报表）三套只读导出流程，内置 G0–G3 人工审批闸门、断点续跑与双 SHA-256 脱敏证据校验（当前为 `draft` / `not-field-validated` 合成演练验证状态，正式落地前仍需现场验证）。

## 安装

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **兼容性**：DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0`（覆盖 `0.4.0-rc.1` 与 `0.4.1-alpha.1` 默认 PTC 模式），Node.js `^24.22.3 || >=26.13.1`，零 npm 运行时依赖。
- **挂载说明**：本插件通过 Cordis bundle 向 DSH Chat 会话注册 `cua-industry-sop` 技能（纯技能 SOP 包，CLI 安装，Desktop GUI 列表显示 `not-bundle` 属正常现象）；如需单独写入本地技能目录，可运行 `python3 install_skill.py`。

## 核心组件与命令

本插件为纯技能 SOP 套件（无独立 Web UI），提供以下组件与离线验证命令：

| 组件 | 入口 | 用途 |
| --- | --- | --- |
| DSH 技能提供者 | `lib/index.js` / `cordis.patch.yml` | 通过 Cordis bundle 向 Chat 会话注册 `cua-industry-sop` 技能。 |
| 离线干跑模拟器 | `npm run dry-run`（`python3 sim/dry_run.py --all`） | 在离线合成环境中全量演练三条 14 步只读行业 SOP。 |
| 结构与证据校验器 | `npm run validate`（`python3 validate.py --all`） | 依据 JSON Schema 2020-12 校验 SOP 定义与双哈希脱敏证据清单。 |
| 综合验收脚本 | `npm run verify` | 顺序执行 `dry_run.py`、`validate.py`、`pytest` 与 Node 契约测试。 |
| 独立技能安装脚本 | `npm run install-skill`（`python3 install_skill.py`） | 将 `skill/` 安装到本地 DSH 技能目录。 |

## 典型用法

1. **查看只读 SOP 与审批闸门**：在 `Standard` 会话中调用 `cua-industry-sop` 技能，查看 `bank-statement-export`、`invoice-reconciliation-export`、`legacy-erp-report-export` 的 14 步流程与 G0–G3 单次审批（`approve_once`）闸门。
2. **本地离线合成验证**：运行 `pnpm run verify`（或 `pnpm run check`），依次完成 `sim/dry_run.py --all`、`validate.py --all`、`pytest` 与 Node 契约测试。
3. **实体机现场验证**：真实落地前须在受支持的 macOS/Windows 真机与只读账号下按 [PILOT.md](PILOT.md) 完成现场验证清单。

## 配置

插件通过 `cordis.patch.yml` 挂载，默认无需额外配置键。SOP 列表、G0–G3 闸门定义与校验命令详见 [docs/configuration.md](docs/configuration.md)。

## 安全与隐私

- **状态声明（`draft` / `not-field-validated`）**：当前仅完成离线合成干跑、Schema 校验与自动化测试，不连接任何真实银行或 ERP 系统，也不替代人工审批；`Chat` 会话本身不包含 CUA 工具，需在 `Standard` 会话中配合受支持的 macOS/Windows 真机完成现场验证。
- **Fail-Closed 审批与脱敏证据**：四处人工审批闸门（G0–G3）均采用单次审批，遇到写操作弹窗立即中止并回滚；所有证据清单均输出原始与脱敏双 SHA-256 哈希。完整验证记录见 [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)。

## 更多文档与许可

- 中文市场说明：[docs/MARKET-zh.md](docs/MARKET-zh.md) · 英文市场说明：[docs/MARKET-en.md](docs/MARKET-en.md)
- 现场试点指南：[PILOT.md](PILOT.md) · 市场核验记录：[MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- 实拍截图分镜计划：[docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- 开源协议：Apache-2.0（详见 [LICENSE](LICENSE)）
