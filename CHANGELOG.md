# Changelog

## [Unreleased]

## [0.2.10] - 2027-01-02

- Docs: standardize the 11-language READMEs, market docs, and documentation gate.
- Release: patch version bump.

## [0.2.9] - 2026-12-27

- Compatibility: support DeepSeek Harness `0.4.0-rc.1` and Node `>=24.9.0 <25 || >=26.13.1`.

## [0.2.7] - 2026-12-24

- Compatibility: align with DeepSeek Harness 0.4.0-alpha.1 (`dsh-v0.4.0-alpha.1`); refresh devDependencies/toolchain pins, append-only peer/engines clauses, and the five-language README verification stamps.

## [0.2.6] - 2026-12-23

- Maintenance release: sync the latest repository state, metadata and documentation.

## [0.2.5] - 2026-12-21

- Maintenance release: sync the latest repository state, metadata and documentation.

All notable changes to this project are documented here. Versions follow SemVer for the npm package; the three SOP documents keep their own `version` fields.

## [0.2.4] - 2026-12-19

- **Trusted Publishing（OIDC）验证发布**：仅同步版本号、测试内硬编码版本与 README 安装命令到 0.2.4；0.2.2 为首发版本（token bootstrap，2026-12-18）。0.2.3 验证构建因测试硬编码 0.2.2/README 命令未同步而失败、未发布 npm；无运行时、依赖、SOP 或 CUA 默认值变化。

## [0.2.2] - 2026-12-18

### Changed

- **DSH `0.3.0-rc.4` compatibility**: `engines.dsh` is now `>=0.2.1-0 <0.4.0-0 || >=0.3.0-0 <0.4.0-0`. The previous `>=0.2.1-0 <0.4.0-0` clause is preserved (so `0.2.x` and `0.3.0-rc.1`–`rc.3` compatibility under the host's `includePrerelease` evaluator is not dropped); the appended `>=0.3.0-0 <0.4.0-0` arm makes `0.3.0-rc.4` satisfy the range under strict semver as well.
- **Re-verified on rc.4 (2026-12-18)**: `npm test` passed with pytest `131 passed` and Node tests `8 passed`, including the optional real `SkillRegistry` integration check against the local DSH `0.3.0-rc.4` checkout (`dsh-v0.3.0-rc.4`); `npm run verify` (dry-run + validate + pytest + Node tests) passed. `engines.dsh` semver checks accept `0.3.0-rc.4`, `0.3.0-rc.3`, and `0.2.x`; reject `0.4.0-0`.
- Package version `0.2.1` → `0.2.2`; README/PUBLISHING/PILOT/tests synchronized (`README` adds the `dsh-v0.3.0-rc.4` / 2026-12-18 verification stamp). `CHANGELOG.md` remains in the package file list.
- **Release:** `0.2.2` is first-published to npm by the 2026-12-18-rc4 release flow. The first release uses token bootstrap (a valid `NPM_TOKEN`, never stored in the repository); later releases use npm OIDC Trusted Publishing after configuring the trusted publisher on npmjs.com (repo `PerryLink/dsh-cua-industry-sop`, workflow `release.yml`, environment empty, permission publish).

### Not done in this release

- **No code, runtime behavior, dependency, or CUA-default change.** 0.2.2 is a compatibility/verification release; the 0.2.1 field pilot template (`PILOT.md`) is still an unexecuted template.
- **Release execution and validation boundaries.** Push/tag/npm publish are performed by the 2026-12-18-rc4 release flow, not by the development subagent; no real-machine or real-account CUA validation; all three SOPs remain `draft` / `not-field-validated`.

## [0.2.1] - 2026-12-18

### Added

- **Field pilot template** (`PILOT.md`) for the `bank-statement-export` SOP: goal and scope, prerequisites (macOS 14+/Windows 11 x64, DSH 0.3.0-rc.3+, CUA enabled, Standard preset, real read-only test account, authorization/privacy/NDA points, no WSL/Linux CUA), pre-flight checklist, stepwise acceptance (skill installation, CUA run, human `approve_once` records for G0–G3, hash/evidence manifest checks, failure rollback), stop conditions, and evidence/redaction rules. The document is explicitly an **unexecuted template**: no customer, real account, real-machine CUA run, or field validation.
- Links to the pilot template from README and PUBLISHING; `PILOT.md` is included in the package file list.
- README/PUBLISHING/CHANGELOG command and tag examples updated from 0.2.0 to 0.2.1.

### Changed

- Package version `0.2.0` → `0.2.1`; the pytest/Node assertions for the package version and README command strings were synchronized.

### Not done in this release

- **No code, runtime behavior, dependency, or CUA-default change.** 0.2.1 only adds the pilot document, links, and the file-list entry.
- **No push, tag, or npm publish.** No real-machine or real-account validation; all three SOPs remain `draft` / `not-field-validated`.
- **No pilot execution.** The template has not been run with any customer, real test account, or real bank/ERP application.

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
