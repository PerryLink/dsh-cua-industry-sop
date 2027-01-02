# CUA Industry SOP 市场说明（中文）

## 一句话定位

`dsh-cua-industry-sop` 是面向 **DeepSeek Harness（DSH 0.3/0.4.x）** 的只读行业 Computer-Use Agent（CUA）标准作业程序（SOP）与技能包，覆盖银行对账单导出、发票对账导出与传统 ERP 报表导出三大场景，内置人工审批闸门、断点续跑与双 SHA-256 脱敏证据校验。

## 核心能力

- **三条 14 步标准只读行业 SOP**：提供 `bank-statement-export`、`invoice-reconciliation-export`、`legacy-erp-report-export` 三套结构化只读流程，仅以只读导出为唯一目标，遇到写操作弹窗立即进入异常恢复并中止。
- **四处 Fail-Closed 人工审批闸门（G0–G3）**：前置核验（G0）、只读检索筛选（G1）、导出确认（G2）与双哈希证据归档（G3）均采用 `approve_once` 单次审批，不保留持久放行权限。
- **双 SHA-256 脱敏证据与 Schema 校验**：产出原始与脱敏双哈希证据清单，并通过 `schema/sop.schema.json` 与 `schema/evidence.schema.json`（JSON Schema 2020-12）严格校验。
- **Cordis bundle 技能注册与离线演练**：通过 `lib/index.js` 与 `cordis.patch.yml` 在 Chat 会话中提供 `cua-industry-sop` 技能，并附带 `sim/dry_run.py` 合成干跑器与 `validate.py` 校验器。

## 状态边界声明

当前版本为 `draft` / `not-field-validated`（仅完成离线合成干跑、Schema 校验与 `pytest` + Node 契约单测，未接入真实银行或 ERP 系统）。正式落地前须在受支持的 macOS/Windows 真机与 `Standard` 会话下按 [PILOT.md](../PILOT.md) 完成现场验证。

## 安装与配置

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

默认无需额外配置键，详情见 [configuration.md](configuration.md)。

## 兼容性与许可

- **DSH 版本**：`>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0`（已覆盖 `0.4.0-rc.1` 与 `0.4.1-alpha.1` 默认 PTC 模式）
- **Node.js 版本**：`^24.22.3 || >=26.13.1`
- **开源协议**：Apache-2.0（详见 [LICENSE](../LICENSE)）
