# Publishing

Current package version: **0.2.4** (2026-12-19; OIDC verification release; 0.2.2 was the first 2026-12-18-rc4 token-bootstrap release).

Status (2026-12-18-rc4 release): the GitHub repository (`PerryLink/dsh-cua-industry-sop`) exists. **Version 0.2.2 is being first-published to npm by the 2026-12-18-rc4 release flow**: the first release uses token bootstrap (a valid `NPM_TOKEN` held by the release operator; never stored in this repository), and later releases use npm OIDC Trusted Publishing after configuring the package on npmjs.com (repo `PerryLink/dsh-cua-industry-sop`, workflow `release.yml`, environment empty, permission publish). Before this release round npm had not published this package and no npm first release had been done (2026-12-19 pre-release query returned 404). The package is an installable DSH bundle and can also be installed from a locally built tarball.

Field pilot kit: [`PILOT.md`](PILOT.md) (added in 0.2.1) is a **template** for a `bank-statement-export` on-site pilot. It has **not been executed**: there is no customer, real test account, real-machine CUA run, or field validation. Version 0.2.1 changes no runtime code, dependencies, or CUA behavior; it only adds the pilot document, documentation links, and the package file-list entry.

Version 0.2.2 is a **DSH `0.3.0-rc.4` compatibility/verification release**: `engines.dsh` becomes `>=0.2.1-0 <0.4.0-0 || >=0.3.0-0 <0.4.0-0` (the existing `>=0.2.1-0 <0.4.0-0` clause is kept; the appended arm makes `0.3.0-rc.4` satisfy the range under strict semver), tests were re-run on rc.4, and no runtime code, dependency, SOP content, or CUA default changed.

## Install as a DSH bundle

Build the tarball from the repository root:

```bash
npm pack --pack-destination dist
# produces: dist/dsh-cua-industry-sop-0.2.2.tgz
dsh plugin --profile <p> add ./dist/dsh-cua-industry-sop-0.2.2.tgz
```

Local bundle verification (temporary `DSH_HOME` and profile only; no real `~/.dsh`):

- **2026-12-18, DSH `0.3.0-rc.4` (0.2.2, current):** `npm pack` produced `dsh-cua-industry-sop-0.2.2.tgz` (155 files); `dsh plugin --profile verify add <tarball>` succeeded against a freshly installed Linux `@deepseek-ai/dsh@0.3.0-rc.4`; `dsh --profile verify --dump-config` contained `- id: cua-industry-sop` and `name: dsh-cua-industry-sop`; the Node `SkillRegistry` test passed against both the local rc.4 checkout and the published rc.4 install. This verified installation, config composition, and provider discovery. It did **not** start a full Web/Desktop session or run CUA; those remain field-validation items.
- **2026-12-17/18, DSH `0.3.0-rc.3` (0.2.0/0.2.1, historical):** the earlier verification included `lib/index.js`, `cordis.patch.yml`, `skill/`, `locale/`, `icon.svg`, and the Python package files; `dsh plugin --profile verify add <tarball>` and `--dump-config` succeeded; the installed package was loaded through DSH 0.3.0-rc.3's real `SkillRegistry` (catalog discovery and `get('cua-industry-sop')`, with all three SOP reference files reachable under its `resourceBase`). For the documentation-only 0.2.1 release, only `npm pack` contents were checked (see `PILOT.md` in the package).

Once the release flow pushes the `v0.2.2` tag, the GitHub form is documented below (**the local docs in this repository do not execute or verify tag/push themselves**):

```bash
dsh plugin --profile <p> add github:PerryLink/dsh-cua-industry-sop#v0.2.2
```

## npm Trusted Publishing

Version `0.2.2` is being first-published to npm by the **2026-12-18-rc4 release flow**.

- **First release (token bootstrap):** the release operator publishes `dsh-cua-industry-sop@0.2.2` with a valid `NPM_TOKEN` (or the npmjs.com web UI as an equivalent fallback). The token is never stored in this repository.
- **Later releases (OIDC Trusted Publishing):** npm requires the package to exist before a trusted publisher can be configured. After the bootstrap, configure the trusted publisher on npmjs.com: repository `PerryLink/dsh-cua-industry-sop`, workflow `release.yml`, environment empty, permission publish. Subsequent versions then publish with provenance via OIDC (`id-token: write`) without an `NPM_TOKEN` secret.
- The `release.yml` publish job checks `npm view "$name" version` first; while the package does not exist it emits a warning and skips publish, so the bootstrap must happen before the tag-driven OIDC path can publish.

1. Bootstrap: publish `dsh-cua-industry-sop@0.2.2` with a valid npm token or the npmjs.com web UI.
2. Open https://www.npmjs.com/package/dsh-cua-industry-sop/access → Trusted Publishing → GitHub Actions.
3. Repository: `PerryLink/dsh-cua-industry-sop`; Workflow: `release.yml`; Environment: empty; Permission: publish.
4. Later versions: push a `v*` tag; `release.yml` runs the Python checks and Node tests, then publishes with provenance.

Status (2026-12-18): GitHub repository exists; before this release round npm still returned 404 (2026-12-19 pre-release `npm view`). Version `0.2.2` is first-published by the 2026-12-18-rc4 release flow via token bootstrap; subsequent versions use OIDC Trusted Publishing as described above. No npm token value is stored in this repository.
