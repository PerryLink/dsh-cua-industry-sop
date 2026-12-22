# dsh-cua-industry-sop 配置、SOP 规范与校验参考

本文档汇总 `dsh-cua-industry-sop` 的 Cordis 挂载、三条只读行业 CUA SOP 结构、人工审批闸门、禁止操作类别与校验命令。

## 1. Cordis 挂载配置

`cordis.patch.yml` 注册 Node 侧技能提供者（`cua-industry-sop`），默认无需额外配置项：

```yaml
- insert:
    - id: dsh-cua-industry-sop
      name: dsh-cua-industry-sop
```

如仅需在本地 DSH 技能目录中安装独立技能文件，也可执行：

```sh
python3 install_skill.py
```

## 2. 三条只读行业 CUA SOP

| SOP 文件 | 适用场景 | 步骤数 | 审批闸门 | 状态 |
|---|---|---|---|---|
| `sops/bank-statement-export.yaml` | 银行网银只读对账单导出 | 14 | G0–G3（4 处 `approve_once`） | `draft` / `not-field-validated` |
| `sops/invoice-reconciliation-export.yaml` | 发票与对账单只读导出 | 14 | G0–G3（4 处 `approve_once`） | `draft` / `not-field-validated` |
| `sops/legacy-erp-report-export.yaml` | 传统 ERP 只读报表导出 | 14 | G0–G3（4 处 `approve_once`） | `draft` / `not-field-validated` |

## 3. 安全闸门与禁止动作

- **4 处 fail-closed 人工审批闸门（G0–G3）**：所有关键阶段均采用 `approve_once` 单次放行，不授予持久授权。
- **8 类严格禁止动作**：`payment`、`tax_filing`、`credentials`、`write`、`security_bypass`、`data_exfiltration`、`evidence_tampering`、`scope_creep`。
- **9 类异常恢复策略**：遇到 `unexpected_write_dialog` 等写操作弹窗必须立即中止（abort），禁止继续或尝试绕过。
- **双哈希证据清单**：产出原始与脱敏双 SHA-256 哈希证据清单，依据 `schema/sop.schema.json` 与 `schema/evidence.schema.json`（JSON Schema 2020-12）校验。

## 4. 校验与演练命令

| 命令 | 说明 |
|---|---|
| `npm run dry-run`（`python3 sim/dry_run.py --all`） | 在离线合成环境中演练全部三条 SOP |
| `npm run validate`（`python3 validate.py --all`） | 依据 JSON Schema 2020-12 校验 SOP 与证据结构 |
| `npm run test:python` | 运行 Python `pytest` 单元测试 |
| `npm run test:node` | 运行 `plugin.test.mjs` 与 `dsh-catalog.test.mjs` |
| `npm run verify` | 串联执行 dry-run、validate、pytest 与 Node 测试 |

## 5. 现场验证前提

当前版本处于 `draft` / `not-field-validated` 阶段，仅通过离线合成演练与自动化测试。投入真实环境前，须在 macOS 或 Windows 实体机上配合只读账号与 DSH `Standard` 预设（Chat 预设不含 CUA 工具），并按 `PILOT.md` 模板完成 `needs_on_site_validation` 清单核验。
