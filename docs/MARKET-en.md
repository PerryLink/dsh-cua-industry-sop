# CUA Industry SOP Market Listing (English)

## Positioning

`dsh-cua-industry-sop` is a read-only industry Computer-Use Agent (CUA) SOP bundle and skill package for **DeepSeek Harness (DSH 0.3/0.4.x)**. It covers bank statement export, invoice reconciliation export, and legacy ERP report export with mandatory human approval gates, checkpoints, and dual SHA-256 redacted evidence manifests.

## Core Capabilities

- **Three 14-Step Read-Only Industry SOPs**: Ships `bank-statement-export`, `invoice-reconciliation-export`, and `legacy-erp-report-export` strictly scoped to read-only exports; any write prompt triggers recovery and abort.
- **Four Fail-Closed Human Approval Gates (G0–G3)**: Enforces `approve_once` human confirmation at pre-check (G0), read-only query/filter (G1), export confirmation (G2), and evidence archival (G3) with zero standing permissions.
- **Dual SHA-256 Redacted Evidence & Schema Validation**: Generates raw and redacted SHA-256 evidence manifests validated against JSON Schema 2020-12 (`schema/sop.schema.json` and `schema/evidence.schema.json`).
- **Cordis Bundle Skill Registration & Offline Verification**: Registers the `cua-industry-sop` skill for Chat sessions via `lib/index.js` and `cordis.patch.yml`, paired with offline `sim/dry_run.py` and `validate.py` tooling.

## Status & Boundary Notice

Currently `draft` / `not-field-validated` (verified only via offline synthetic dry-runs, JSON Schema validation, and `pytest` + Node contract tests—never connected to live banks or ERPs). Production adoption requires on-site validation on a supported macOS/Windows machine in a `Standard` session per [PILOT.md](../PILOT.md).

## Install & Configuration

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

No extra plugin configuration keys are required; see [configuration.md](configuration.md) for details.

## Compatibility & License

- **DSH**: `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0` (covers `0.4.0-rc.1` and `0.4.1-alpha.1` default PTC mode)
- **Node.js**: `^24.22.3 || >=26.13.1`
- **License**: Apache-2.0 (see [LICENSE](../LICENSE))
