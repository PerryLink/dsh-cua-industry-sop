# dsh-cua-industry-sop

[简体中文](README.md) | **English** | [繁體中文](README-zh-TW.md) | [日本語](README-ja.md) | [한국어](README-ko.md) | [हिन्दी](README-hi.md) | [Español](README-es.md) | [Português](README-pt.md) | [Français](README-fr.md) | [Deutsch](README-de.md) | [Русский](README-ru.md)

Read-only industry Computer-Use Agent (CUA) SOP bundle and skill package for **DeepSeek Harness (DSH 0.3/0.4.x)**: covers `bank-statement-export`, `invoice-reconciliation-export`, and `legacy-erp-report-export` with G0–G3 human approval gates, checkpoints, and dual SHA-256 redacted evidence validation (currently `draft` / `not-field-validated`, synthetic dry-run verified only).

## Installation

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **Compatibility**: DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0` (covers `0.4.0-rc.1` and `0.4.1-alpha.1` default PTC mode), Node.js `^24.22.3 || >=26.13.1`, zero npm runtime dependencies.
- **Loading Note**: Registers the `cua-industry-sop` skill into DSH Chat sessions via a Cordis bundle (skill-only SOP package installed via CLI; `not-bundle` in Desktop GUI lists is expected). Run `python3 install_skill.py` to install the skill standalone.

## Components & Commands

This is a skill-only SOP bundle (no standalone Web UI) providing the following components and offline verification commands:

| Component | Entrypoint | Purpose |
| --- | --- | --- |
| DSH Skill Provider | `lib/index.js` / `cordis.patch.yml` | Registers the `cua-industry-sop` skill into Chat sessions via Cordis bundle. |
| Offline Dry-Run Simulator | `npm run dry-run` (`python3 sim/dry_run.py --all`) | Simulates all three 14-step read-only industry SOPs in a synthetic environment. |
| Schema & Evidence Validator | `npm run validate` (`python3 validate.py --all`) | Validates SOP definitions and dual SHA-256 redacted evidence manifests against JSON Schema 2020-12. |
| Full Verification Suite | `npm run verify` | Runs `dry_run.py`, `validate.py`, `pytest`, and Node contract tests sequentially. |
| Standalone Skill Installer | `npm run install-skill` (`python3 install_skill.py`) | Installs `skill/` into the local DSH skill directory. |

## Typical Workflow

1. **Inspect SOPs & Approval Gates**: Load `cua-industry-sop` in a `Standard` session to review the 14-step flows and G0–G3 `approve_once` human gates for `bank-statement-export`, `invoice-reconciliation-export`, and `legacy-erp-report-export`.
2. **Offline Synthetic Verification**: Run `pnpm run verify` (or `pnpm run check`) to execute `sim/dry_run.py --all`, `validate.py --all`, `pytest`, and Node contract tests.
3. **On-Site Pilot Validation**: Before production use, complete the on-site validation checklist in [PILOT.md](PILOT.md) on a supported macOS/Windows machine using read-only credentials.

## Configuration

Mounted via `cordis.patch.yml` with no extra plugin configuration keys required. See [docs/configuration.md](docs/configuration.md) for SOP listings, G0–G3 gates, and validator commands.

## Security & Privacy

- **Status Notice (`draft` / `not-field-validated`)**: Verified only via offline synthetic dry-runs, JSON Schema checks, and automated tests—never connects to live banking or ERP systems and never replaces human approval.
- **Fail-Closed Gates & Redacted Evidence**: All four approval gates (G0–G3) enforce `approve_once` confirmation; any write dialog triggers abort and rollback, and evidence manifests record dual raw/redacted SHA-256 hashes. See [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md) for verification details.

## Documentation & License

- Chinese Market Listing: [docs/MARKET-zh.md](docs/MARKET-zh.md) · English Market Listing: [docs/MARKET-en.md](docs/MARKET-en.md)
- Pilot Guide: [PILOT.md](PILOT.md) · Verification Record: [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- Screenshot Storyboard: [docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- License: Apache-2.0 (see [LICENSE](LICENSE))
