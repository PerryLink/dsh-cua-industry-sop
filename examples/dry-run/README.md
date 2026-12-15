# 合成干跑产物（自动生成，请勿手改）

本目录由 `python3 sim/dry_run.py --all` 生成，场景固定（run id + 时间戳），因此可重复、可逐字节比对。

- `bank-statement-export/`、`invoice-reconciliation-export/`、`legacy-erp-report-export/`：每个子目录含 `manifest.json`、`runlog.jsonl`、`evidence/{raw,redacted}/`、`exports/`、`reports/`、`quarantine/`。
- 所有数据均为**合成数据**（见 `../mock-data/README.md`）；画面为 SVG mock 屏幕（`SYNTHETIC MOCK SCREEN — NOT A REAL ...`），不是真实系统截图。
- `evidence/raw/` 仅本地保存；模型/报告使用 `exports/`、`reports/`、`evidence/redacted/` 或 `manifest.redaction.model_visible_paths` 中列出的安全副本。
- 若要更新：修改 `../mock-data/`、`../scenarios/` 或 `sim/dry_run.py` 后重跑，并运行 `python3 validate.py --all` 与测试；CI 会检查已提交示例可复现（`git diff --exit-code -- examples/dry-run`）。
- 元数据与验证结果：见包根 `README.md`、`MARKET-VERIFICATION.md`。
