# dsh-cua-industry-sop

[简体中文](README.md) | [English](README-en.md) | [繁體中文](README-zh-TW.md) | **日本語** | [한국어](README-ko.md) | [हिन्दी](README-hi.md) | [Español](README-es.md) | [Português](README-pt.md) | [Français](README-fr.md) | [Deutsch](README-de.md) | [Русский](README-ru.md)

**DeepSeek Harness（DSH 0.3/0.4.x）** 向けの読取専用業界 CUA（Computer-Use Agent）SOP バンドル＆スキルパッケージです。`bank-statement-export`、`invoice-reconciliation-export`、`legacy-erp-report-export` の 3 本の読取専用エクスポート手順に G0–G3 人的承認ゲート、チェックポイント、二重 SHA-256 マスキング証跡検証を備えます（現在は `draft` / `not-field-validated` の合成ドライラン検証済み状態）。

## インストール

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **互換性**：DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0`（`0.4.0-rc.1` および `0.4.1-alpha.1` デフォルト PTC モード対応）、Node.js `^24.22.3 || >=26.13.1`、npm ランタイム依存ゼロ。
- **登録方式**：Cordis bundle 経由で DSH Chat セッションへ `cua-industry-sop` スキルを登録します。単体導入は `python3 install_skill.py` で実行できます。

## コンポーネントとコマンド

独立した Web UI を持たないスキル専用 SOP パッケージで、以下のコンポーネントとオフライン検証コマンドを提供します。

| コンポーネント | エントリポイント | 用途 |
| --- | --- | --- |
| DSH スキルプロバイダ | `lib/index.js` / `cordis.patch.yml` | Cordis bundle 経由で `cua-industry-sop` スキルを Chat セッションへ登録。 |
| オフライン・ドライラン | `npm run dry-run`（`python3 sim/dry_run.py --all`） | 合成環境で 3 本の 14 ステップ読取専用 SOP を全件演習。 |
| スキーマ＆証跡検証器 | `npm run validate`（`python3 validate.py --all`） | JSON Schema 2020-12 で SOP と二重 SHA-256 証跡マニフェストを検証。 |
| 総合検証スクリプト | `npm run verify` | `dry_run.py`、`validate.py`、`pytest`、Node 契約テストを順次実行。 |
| 単体スキル導入スクリプト | `npm run install-skill`（`python3 install_skill.py`） | `skill/` をローカル DSH スキルディレクトリへ導入。 |

## 主な使い方

1. **SOP と承認ゲートの確認**：`Standard` セッションで `cua-industry-sop` スキルを読み込み、3 本の SOP と G0–G3 の `approve_once` ゲートを確認します。
2. **オフライン合成検証**：`pnpm run verify`（または `pnpm run check`）でドライラン・スキーマ検証・テスト一式を実行します。
3. **実機での現場検証**：本番導入前に macOS/Windows 実機と読取専用アカウントで [PILOT.md](PILOT.md) の現場検証項目を実施してください。

## 設定

`cordis.patch.yml` でマウントされ、追加の設定キーは不要です。詳細は [docs/configuration.md](docs/configuration.md) を参照してください。

## セキュリティとプライバシー

- **ステータス声明（`draft` / `not-field-validated`）**：オフライン合成演習と自動テストのみ完了しており、実際の銀行・ERP システムには接続せず、人的承認の代替にもなりません。
- **Fail-Closed 承認とマスキング証跡**：G0–G3 すべて都度承認を強制し、書込ダイアログ検知時は即中断・ロールバックします。検証記録は [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md) を参照してください。

## ドキュメントとライセンス

- 中国語マーケット説明：[docs/MARKET-zh.md](docs/MARKET-zh.md) · 英語マーケット説明：[docs/MARKET-en.md](docs/MARKET-en.md)
- パイロット手順：[PILOT.md](PILOT.md) · 検証記録：[MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- スクリーンショット計画：[docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- ライセンス：Apache-2.0（詳細は [LICENSE](LICENSE) を参照）
