# Publishing

Current package version: **0.2.1** (2026-12-18).

Status: the GitHub repository (`PerryLink/dsh-cua-industry-sop`) exists; **npm has not published this package yet, and no npm first release was done**. This development round produced only a local commit: **no push, no tag, no npm publish**. The package is now an installable DSH bundle and can be installed from a locally built tarball before any npm release.

Field pilot kit: [`PILOT.md`](PILOT.md) (added in 0.2.1) is a **template** for a `bank-statement-export` on-site pilot. It has **not been executed**: there is no customer, real test account, real-machine CUA run, or field validation. Version 0.2.1 changes no runtime code, dependencies, or CUA behavior; it only adds the pilot document, documentation links, and the package file-list entry.

## Install as a DSH bundle

Build the tarball from the repository root:

```bash
npm pack --pack-destination dist
# produces: dist/dsh-cua-industry-sop-0.2.1.tgz
dsh plugin --profile <p> add ./dist/dsh-cua-industry-sop-0.2.1.tgz
```

Local bundle verification (DSH 0.3.0-rc.3, temporary `DSH_HOME` and profile only; no real `~/.dsh`; performed on the 0.2.0 runtime, which 0.2.1 leaves unchanged):

- `npm pack --pack-destination <tmp>` included `lib/index.js`, `cordis.patch.yml`, `skill/`, `locale/`, `icon.svg`, and the Python package files.
- `dsh plugin --profile verify add <tarball>` succeeded.
- `dsh --profile verify --dump-config` contained `- id: cua-industry-sop` and `name: dsh-cua-industry-sop`, inserted by the bundle's patch.
- The installed package was loaded through DSH 0.3.0-rc.3's real `SkillRegistry`: catalog discovery and `get('cua-industry-sop')` succeeded, with all three SOP reference files reachable under its `resourceBase`.
- This verified installation, config composition, and provider discovery. It did **not** start a full Web/Desktop session or run CUA; those remain field-validation items.
- For 0.2.1, the tarball contents were checked with `npm pack` (see `PILOT.md` in the package); no new DSH install or CUA run was performed for this documentation-only version.

After a maintainer explicitly pushes a `v0.2.1` tag, the GitHub form is documented but **not executed or verified here** (no tag/push):

```bash
dsh plugin --profile <p> add github:PerryLink/dsh-cua-industry-sop#v0.2.1
```

## npm Trusted Publishing

This repository is prepared for npm Trusted Publishing (OIDC), but npm requires the package to exist before a trusted publisher can be configured.

1. First publish `dsh-cua-industry-sop@0.2.1` manually with a valid npm token or the npmjs.com web UI.
2. Open https://www.npmjs.com/package/dsh-cua-industry-sop/access → Trusted Publishing → GitHub Actions.
3. Repository: `PerryLink/dsh-cua-industry-sop`; Workflow: `release.yml`; Environment: empty; Permission: publish.
4. Push a `v*` tag; `release.yml` runs the Python checks and Node tests, then publishes with provenance.

Status (2026-12-18): GitHub repository exists; npm not published yet (the current NPM_TOKEN fails auth). Version 0.2.1 is a local commit only; no `v0.2.1` tag or push has been made.
