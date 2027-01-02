# dsh-cua-industry-sop

[简体中文](README.md) | [English](README-en.md) | [繁體中文](README-zh-TW.md) | [日本語](README-ja.md) | [한국어](README-ko.md) | [हिन्दी](README-hi.md) | [Español](README-es.md) | [Português](README-pt.md) | [Français](README-fr.md) | **Deutsch** | [Русский](README-ru.md)

Schreibgeschütztes Branchen-CUA-SOP-Paket (Computer-Use Agent) und Skill-Bundle für **DeepSeek Harness (DSH 0.3/0.4.x)**: umfasst `bank-statement-export`, `invoice-reconciliation-export` und `legacy-erp-report-export` mit menschlichen Freigabe-Gates G0–G3, Checkpoints sowie doppelter SHA-256-Nachweisprüfung (aktuell `draft` / `not-field-validated`, nur synthetisch trockengetestet).

## Installation

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **Kompatibilität**: DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0` (inkl. `0.4.0-rc.1` und Standard-PTC-Modus von `0.4.1-alpha.1`), Node.js `^24.22.3 || >=26.13.1`, ohne npm-Laufzeitabhängigkeiten.
- **Ladehinweis**: Registriert den Skill `cua-industry-sop` per Cordis bundle in DSH-Chat-Sitzungen; eigenständige Skill-Installation über `python3 install_skill.py`.

## Komponenten & Befehle

Reines Skill-SOP-Paket (ohne eigene Web UI) mit folgenden Komponenten und Offline-Prüfbefehlen:

| Komponente | Einstiegspunkt | Zweck |
| --- | --- | --- |
| DSH-Skill-Anbieter | `lib/index.js` / `cordis.patch.yml` | Registriert den Skill `cua-industry-sop` via Cordis bundle in Chat-Sitzungen. |
| Offline-Dry-Run-Simulator | `npm run dry-run` (`python3 sim/dry_run.py --all`) | Simuliert alle drei 14-stufigen Nur-Lesen-SOPs synthetisch. |
| Schema- & Nachweis-Validator | `npm run validate` (`python3 validate.py --all`) | Prüft SOPs und doppelte SHA-256-Nachweise gegen JSON Schema 2020-12. |
| Gesamt-Verifikation | `npm run verify` | Führt `dry_run.py`, `validate.py`, `pytest` und Node-Vertragstests aus. |
| Skill-Installer | `npm run install-skill` (`python3 install_skill.py`) | Installiert `skill/` in das lokale DSH-Skill-Verzeichnis. |

## Typischer Ablauf

1. **SOPs & Gates prüfen**: In einer `Standard`-Sitzung `cua-industry-sop` laden und die drei SOPs samt `approve_once`-Gates G0–G3 prüfen.
2. **Offline-Syntheseprüfung**: Mit `pnpm run verify` (oder `pnpm run check`) Dry-Run, Schema-Validierung und Tests ausführen.
3. **Vor-Ort-Pilotierung**: Vor Produktivbetrieb die Checkliste in [PILOT.md](PILOT.md) auf einem unterstützten macOS/Windows-System mit Nur-Lesen-Konto abschließen.

## Konfiguration

Wird über `cordis.patch.yml` eingebunden und benötigt keine zusätzlichen Konfigurationsschlüssel. Details siehe [docs/configuration.md](docs/configuration.md).

## Sicherheit & Datenschutz

- **Statushinweis (`draft` / `not-field-validated`)**: Nur offline synthetisch und per automatisierter Tests geprüft; verbindet sich nicht mit echten Banken oder ERP-Systemen und ersetzt keine menschliche Freigabe.
- **Fail-Closed-Gates & geschwärzte Nachweise**: Alle Gates G0–G3 verlangen Einzelfreigabe und brechen bei Schreibdialogen sofort ab. Details siehe [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md).

## Dokumentation & Lizenz

- Chinesische Marktbeschreibung: [docs/MARKET-zh.md](docs/MARKET-zh.md) · Englische Marktbeschreibung: [docs/MARKET-en.md](docs/MARKET-en.md)
- Pilot-Leitfaden: [PILOT.md](PILOT.md) · Prüfprotokoll: [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- Screenshot-Storyboard: [docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- Lizenz: Apache-2.0 (siehe [LICENSE](LICENSE))
