# dsh-cua-industry-sop

[简体中文](README.md) | [English](README-en.md) | **繁體中文** | [日本語](README-ja.md) | [한국어](README-ko.md) | [हिन्दी](README-hi.md) | [Español](README-es.md) | [Português](README-pt.md) | [Français](README-fr.md) | [Deutsch](README-de.md) | [Русский](README-ru.md)

面向 **DeepSeek Harness（DSH 0.3/0.4.x）** 的唯讀產業 Computer-Use Agent（CUA）標準作業程序（SOP）與技能包：涵蓋 `bank-statement-export`、`invoice-reconciliation-export` 與 `legacy-erp-report-export` 三套唯讀匯出流程，內建 G0–G3 人工審批閘門、斷點續跑與雙 SHA-256 脫敏證據校驗（目前為 `draft` / `not-field-validated` 合成演練狀態）。

## 安裝

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **相容性**：DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0`（涵蓋 `0.4.0-rc.1` 與 `0.4.1-alpha.1` 預設 PTC 模式），Node.js `^24.22.3 || >=26.13.1`，零 npm 執行期相依。
- **掛載說明**：透過 Cordis bundle 向 DSH Chat 會話註冊 `cua-industry-sop` 技能；如需獨立安裝技能可執行 `python3 install_skill.py`。

## 核心元件與命令

本外掛為純技能 SOP 套件（無獨立 Web UI），提供以下元件與離線驗證命令：

| 元件 | 入口 | 用途 |
| --- | --- | --- |
| DSH 技能提供者 | `lib/index.js` / `cordis.patch.yml` | 透過 Cordis bundle 向 Chat 會話註冊 `cua-industry-sop` 技能。 |
| 離線乾跑模擬器 | `npm run dry-run`（`python3 sim/dry_run.py --all`） | 於離線合成環境全量演練三條 14 步唯讀產業 SOP。 |
| 結構與證據校驗器 | `npm run validate`（`python3 validate.py --all`） | 依 JSON Schema 2020-12 校驗 SOP 與雙雜湊脫敏證據清單。 |
| 綜合驗收腳本 | `npm run verify` | 依序執行 `dry_run.py`、`validate.py`、`pytest` 與 Node 契約測試。 |
| 獨立技能安裝腳本 | `npm run install-skill`（`python3 install_skill.py`） | 將 `skill/` 安裝至本地 DSH 技能目錄。 |

## 典型用法

1. **檢視唯讀 SOP 與審批閘門**：在 `Standard` 會話呼叫 `cua-industry-sop` 技能，查閱三條 SOP 與 G0–G3 單次審批（`approve_once`）閘門。
2. **離線合成驗證**：執行 `pnpm run verify`（或 `pnpm run check`）完成全量乾跑、Schema 校驗與雙語言測試。
3. **實體機現場驗證**：正式導入前請於受支援的 macOS/Windows 真機依 [PILOT.md](PILOT.md) 完成現場驗證清單。

## 設定

外掛透過 `cordis.patch.yml` 掛載，預設無需額外設定鍵。完整說明見 [docs/configuration.md](docs/configuration.md)。

## 安全與隱私

- **狀態聲明（`draft` / `not-field-validated`）**：目前僅完成離線合成演練與自動化測試，不連線任何真實銀行或 ERP 系統，亦不取代人工審批。
- **Fail-Closed 審批與脫敏證據**：G0–G3 閘門均採單次審批，遇寫入彈窗立即中止回滾，並輸出原始與脫敏雙 SHA-256 證據。詳見 [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)。

## 更多文件與授權

- 中文市場說明：[docs/MARKET-zh.md](docs/MARKET-zh.md) · 英文市場說明：[docs/MARKET-en.md](docs/MARKET-en.md)
- 現場試點指南：[PILOT.md](PILOT.md) · 核驗紀錄：[MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- 實拍截圖分鏡計畫：[docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- 開源授權：Apache-2.0（詳見 [LICENSE](LICENSE)）
