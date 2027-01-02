# dsh-cua-industry-sop

[简体中文](README.md) | [English](README-en.md) | [繁體中文](README-zh-TW.md) | [日本語](README-ja.md) | [한국어](README-ko.md) | [हिन्दी](README-hi.md) | [Español](README-es.md) | [Português](README-pt.md) | **Français** | [Deutsch](README-de.md) | [Русский](README-ru.md)

Pack de SOP métiers en lecture seule et compétence CUA (Computer-Use Agent) pour **DeepSeek Harness (DSH 0.3/0.4.x)** : couvre `bank-statement-export`, `invoice-reconciliation-export` et `legacy-erp-report-export` avec sas d'approbation humaine G0–G3, points de reprise et manifestes de preuves anonymisées à double SHA-256 (statut actuel `draft` / `not-field-validated`, validé en simulation synthétique).

## Installation

```bash
dsh plugin --profile <profile> add dsh-cua-industry-sop
```

- **Compatibilité** : DeepSeek Harness `>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0` (couvre `0.4.0-rc.1` et le mode PTC par défaut de `0.4.1-alpha.1`), Node.js `^24.22.3 || >=26.13.1`, zéro dépendance npm d'exécution.
- **Chargement** : Enregistre la compétence `cua-industry-sop` dans les sessions Chat DSH via Cordis bundle ; installation autonome possible via `python3 install_skill.py`.

## Composants et commandes

Pack SOP composé uniquement de compétences (sans Web UI dédiée) fournissant les composants et commandes de validation hors ligne suivants :

| Composant | Point d'entrée | Rôle |
| --- | --- | --- |
| Fournisseur de compétence DSH | `lib/index.js` / `cordis.patch.yml` | Enregistre `cua-industry-sop` dans les sessions Chat via Cordis bundle. |
| Simulateur dry-run hors ligne | `npm run dry-run` (`python3 sim/dry_run.py --all`) | Simule les trois SOP en lecture seule en 14 étapes sur données synthétiques. |
| Validateur de schéma et preuves | `npm run validate` (`python3 validate.py --all`) | Valide SOP et manifestes double SHA-256 selon JSON Schema 2020-12. |
| Suite de vérification complète | `npm run verify` | Exécute `dry_run.py`, `validate.py`, `pytest` et les tests Node. |
| Installateur autonome | `npm run install-skill` (`python3 install_skill.py`) | Installe `skill/` dans le répertoire local des compétences DSH. |

## Utilisation typique

1. **Consulter les SOP et sas** : Chargez `cua-industry-sop` en session `Standard` pour examiner les trois SOP et les sas `approve_once` G0–G3.
2. **Vérification synthétique hors ligne** : Lancez `pnpm run verify` (ou `pnpm run check`) pour exécuter dry-run, validation de schéma et tests.
3. **Validation sur site** : Avant mise en production, suivez la check-list de [PILOT.md](PILOT.md) sur une machine macOS/Windows prise en charge avec compte en lecture seule.

## Configuration

Monté via `cordis.patch.yml` sans aucune clé de configuration supplémentaire. Détails dans [docs/configuration.md](docs/configuration.md).

## Sécurité et confidentialité

- **Statut (`draft` / `not-field-validated`)** : Validé uniquement par simulation hors ligne et tests automatisés ; ne se connecte jamais à des banques ou ERP réels et ne remplace pas l'approbation humaine.
- **Sas Fail-Closed et preuves anonymisées** : Tous les sas G0–G3 imposent une approbation unique et interrompent l'exécution à la moindre invite d'écriture. Voir [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md).

## Documentation et licence

- Fiche marché en chinois : [docs/MARKET-zh.md](docs/MARKET-zh.md) · Fiche en anglais : [docs/MARKET-en.md](docs/MARKET-en.md)
- Guide pilote : [PILOT.md](PILOT.md) · Registre de vérification : [MARKET-VERIFICATION.md](MARKET-VERIFICATION.md)
- Scénario de captures d'écran : [docs/SCREENSHOT-STORYBOARD.md](docs/SCREENSHOT-STORYBOARD.md)
- Licence : Apache-2.0 (voir [LICENSE](LICENSE))
