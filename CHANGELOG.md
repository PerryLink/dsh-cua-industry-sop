# Changelog

All notable changes to this project are documented here. Versions follow SemVer for the npm package; the three SOP documents keep their own `version` fields.

## [0.2.0] - 2026-12-18

### Added

- **Installable DSH bundle**: `package.json` now declares `dsh.bundle.patch` → `cordis.patch.yml`, `type: module`, package `exports`, display `locale/*.json` and `icon.svg`, and `engines.dsh` (`>=0.2.1-0 <0.4.0-0`).
- **Node skill provider** (`lib/index.js`): registers the bundled `cua-industry-sop` skill with `ctx.skills.registerProvider`, exposes the package skill directory as `resourceBase` for `references/...`, and has no runtime npm dependencies.
- **Node tests** (`tests/plugin.test.mjs`, `tests/dsh-catalog.test.mjs`): package/bundle manifest, single-row patch, locale/icon, provider registration, skill listing/loading, relative SOP resources, frontmatter parsing, and an optional real-DSH-registry discovery check that skips when no DSH installation is available.
- **Bundle installation instructions** for GitHub tags and local tarballs, including a temporary `DSH_HOME`/profile verification procedure.
- **Isolated-profile verification (DSH 0.3.0-rc.3)**: tarball installation and `--dump-config` succeeded in a temporary `DSH_HOME`; loading the installed package through the real `SkillRegistry` discovered `cua-industry-sop`, loaded its body, and resolved all SOP reference files. No full Web/Desktop session was started.

### Changed

- Package version `0.1.0` → `0.2.0`.
- `npm test` and `npm run verify` now run the pytest suite and the Node tests; explicit `test:python` and `test:node` scripts were added.
- README and PUBLISHING now distinguish the installable bundle (real skill-provider code, verified in an isolated profile) from field validation (still not done) and npm publishing (still not done).
- CI runs the Node tests in addition to the Python checks.

### Not done in this release

- **No npm publish and no push/tag from the development environment.** The GitHub repository exists; npm bootstrap and Trusted Publishing still require a valid token and an explicit release decision.
- **No real-machine or real-account validation.** The CUA SOPs remain `draft` / `not-field-validated`; macOS/Windows real desktop plus real read-only accounts are still required.
- **No claims about specific banks, tax-control software, electronic tax bureaus, or ERP vendors/versions.**

## [0.1.0] - 2026-12-15

Initial public draft: three read-only industry SOPs (bank statement/receipt export, invoice/document export and reconciliation, legacy ERP report export), JSON Schemas, validator, synthetic dry-run harness and examples, pytest suite, a DSH `SKILL.md` wrapper, and `install_skill.py` for project-level installation.
