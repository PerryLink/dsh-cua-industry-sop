# dsh-cua-industry-sop

[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE) [![DSH plugin](https://img.shields.io/badge/dsh--plugin-✅-green)](https://github.com/topics/dsh-plugin)

[简体中文](README.md) | English

**Read-only industry CUA SOP bundle and skills for DeepSeek Harness: bank statement, invoice reconciliation, and legacy ERP report export with fail-closed approval gates and SHA-256 redacted evidence validation (`draft` / synthetic-verified).**

<!-- automd:compat -->
DSH `>=0.4.0-rc.1 <0.5.0-0` · Node `>=24.9.0 <25 || >=26.13.1` · Apache-2.0 · Zero npm runtime dependencies
<!-- /automd:compat -->

<!-- automd:npm-downloads -->
> npm total downloads: **763** (2026-12-19 to 2026-12-21, [official API](https://api.npmjs.org/downloads/point/2026-12-19:2026-12-21/dsh-cua-industry-sop); raw npm count incl. CI/mirrors/bots)
<!-- /automd:npm-downloads -->

## Overview

`dsh-cua-industry-sop` ships three read-only Computer-Use Agent (CUA) Standard Operating Procedures (SOPs) and a `cua-industry-sop` skill for DeepSeek Harness. Each SOP restricts execution to read-only exports, enforces human `approve_once` gates at critical boundaries, and produces dual-hash (raw and redacted SHA-256) evidence manifests validated against JSON Schema 2020-12.

> **Status notice (`draft` / `not-field-validated`)**: This repository is verified only via offline synthetic dry-runs (`sim/dry_run.py --all`), schema validation (`validate.py --all`), and automated tests (Python `pytest` and Node contract tests). Live use requires a real macOS or Windows machine, a dedicated read-only account, the DSH `Standard` preset (the Chat preset lacks CUA tools), and completing the `needs_on_site_validation` checklist in `PILOT.md`.

## Quick Start

1. Install the plugin:

```sh
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

2. Verify registration and run the offline verification suite:

```sh
# macOS / Linux
dsh --profile <profile> --dump-config | grep dsh-cua-industry-sop
# Windows PowerShell
dsh --profile <profile> --dump-config | Select-String dsh-cua-industry-sop
npm run verify
```

> **Before you start**: This is a **skill-only SOP plugin (CLI-installed; showing `not-bundle` in Desktop GUI is expected)**. Optionally install the standalone skill file into your local DSH skill directory via `python3 install_skill.py`. To uninstall, run `dsh plugin --profile <profile> remove dsh-cua-industry-sop`.

## Core Capabilities

- **Three read-only industry SOPs**: Covers `sops/bank-statement-export.yaml`, `sops/invoice-reconciliation-export.yaml`, and `sops/legacy-erp-report-export.yaml`, each structured into 14 steps.
- **Four fail-closed human approval gates (G0–G3)**: Every critical transition requires single-use `approve_once` confirmation with no persistent grant.
- **Dual-hash evidence and schema validation**: Generates raw and redacted SHA-256 evidence manifests validated against `schema/sop.schema.json` and `schema/evidence.schema.json` (JSON Schema 2020-12).
- **Offline simulator and Node skill provider**: Registers `cua-industry-sop` via `lib/index.js` and `cordis.patch.yml`, backed by Python validation and dry-run simulation scripts.

## How It Works

The Node entrypoint registers the `cua-industry-sop` skill through Cordis so the agent can load the read-only SOP definitions and safety constraints. Each workflow follows a 14-step state machine with four approval checkpoints (G0–G3) from pre-flight verification through read-only export and redacted evidence archival. Any unexpected write prompt or forbidden action triggers failure recovery and aborts immediately.

## Commands, Tools & UI

| Component | Entrypoint | Purpose |
|---|---|---|
| DSH skill provider | `lib/index.js` / `cordis.patch.yml` | Registers the `cua-industry-sop` skill in DeepSeek Harness |
| Synthetic dry-run simulator | `npm run dry-run` (`python3 sim/dry_run.py --all`) | Runs offline synthetic simulations for all three SOPs |
| Schema & evidence validator | `npm run validate` (`python3 validate.py --all`) | Validates SOPs and evidence against JSON Schema 2020-12 |
| Full verification script | `npm run verify` | Runs dry-run, validation, `pytest`, and Node contract tests |
| Standalone skill installer | `npm run install-skill` (`python3 install_skill.py`) | Installs `skill/` into a local DSH skill directory |

## Configuration

The bundle mounts through `cordis.patch.yml` without requiring extra configuration keys. See [docs/configuration.md](docs/configuration.md) for the full SOP table, gate rules, and validation commands.

```yaml
- insert:
    - id: dsh-cua-industry-sop
      name: dsh-cua-industry-sop
```

## Security Boundaries, Permissions & Known Limitations

- **8 forbidden action categories**: Explicitly blocks `payment`, `tax_filing`, `credentials`, `write`, `security_bypass`, `data_exfiltration`, `evidence_tampering`, and `scope_creep`.
- **9 failure-recovery classes**: Conditions such as `unexpected_write_dialog` require an immediate abort rather than dismissal or retry.
- **Preset & host requirements**: The DSH Chat preset does not include CUA tools; real validation requires the `Standard` preset on a physical macOS/Windows desktop with a read-only account.
- **Not field-validated**: `PILOT.md` has not been executed against live banking or ERP environments.

## Compatibility

- **DeepSeek Harness**: `>=0.4.0-rc.1 <0.5.0-0`
- **Node.js**: `>=24.9.0 <25 || >=26.13.1` (zero npm runtime dependencies)
- **Python**: Required for `validate.py`, `sim/dry_run.py`, and the `pytest` suite

## Extensions & Advanced Usage

Author additional read-only SOPs in `sops/` following `schema/sop.schema.json`, then verify gate coverage, forbidden action rules, and dual-hash evidence manifests with `python3 validate.py --all` and `python3 sim/dry_run.py --all`.

## FAQ

- **Can I run these SOPs against a live bank or ERP today?**
  No. The bundle is `draft` / `not-field-validated` and verified only in synthetic dry-runs; complete the on-site checklist in `PILOT.md` using a read-only account first.
- **Why does the Chat preset not work for CUA execution?**
  The Chat preset excludes CUA desktop tools. Switch to the `Standard` preset on a macOS or Windows machine.
- **What happens if a write dialog appears unexpectedly?**
  The failure-recovery rules classify `unexpected_write_dialog` as a mandatory abort so a human operator takes over.

## Ecosystem & Interoperability

Part of the PerryLink DeepSeek Harness plugin family, designed to pair with audit logging, secret-seam isolation, and local finance reconciliation plugins. See the full 99-plugin catalog in [docs/family.md](docs/family.md).

## Development & License

- Local verification: `npm run verify`
- License: Apache-2.0 (see [LICENSE](LICENSE))

<!-- automd:footer -->
© PerryLink · Apache-2.0 · [GitHub](https://github.com/PerryLink/dsh-cua-industry-sop)
<!-- /automd:footer -->
