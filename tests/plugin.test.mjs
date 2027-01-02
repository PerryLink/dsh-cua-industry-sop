/** Static and provider-level checks for the installable DSH bundle. */
import assert from 'node:assert/strict'
import { access, readFile, stat } from 'node:fs/promises'
import { dirname, join, resolve, sep } from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const SKILL_DIR = join(ROOT, 'skill', 'cua-industry-sop')
const SKILL_IDS = ['bank-statement-export', 'invoice-reconciliation-export', 'legacy-erp-report-export']
const plugin = await import('../lib/index.js')

const PACKAGE = JSON.parse(await readFile(join(ROOT, 'package.json'), 'utf8'))
const SKILL_RAW = await readFile(join(SKILL_DIR, 'SKILL.md'), 'utf8')
const SKILL = plugin.parseSkillFrontmatter(SKILL_RAW, join(SKILL_DIR, 'SKILL.md'))

function fakeContext() {
  let provider
  let invalidations = 0
  const warnings = []
  const control = {
    signal: new AbortController().signal,
    invalidate() { invalidations += 1 },
  }
  const ctx = {
    logger: { warn(message) { warnings.push(message) } },
    skills: {
      registerProvider(create) {
        provider = create(control)
        return () => {}
      },
    },
  }
  return { ctx, warnings, get provider() { return provider }, get invalidations() { return invalidations } }
}

test('package declares an installable DSH bundle and its runtime resources', async () => {
  assert.equal(PACKAGE.name, 'dsh-cua-industry-sop')
  assert.equal(PACKAGE.version, '0.2.10')
  assert.equal(PACKAGE.private, false)
  assert.equal(PACKAGE.type, 'module')
  assert.equal(PACKAGE.main, 'lib/index.js')
  assert.equal(PACKAGE.exports['.'], './lib/index.js')
  assert.equal(PACKAGE.exports['./locale/*.json'], './locale/*.json')
  assert.equal(PACKAGE.exports['./icon'], './icon.svg')
  assert.equal(PACKAGE.dsh?.bundle?.patch, './cordis.patch.yml')
  assert.equal(PACKAGE.engines?.dsh, '>=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0')
  assert.deepEqual(PACKAGE.dependencies ?? {}, {})
  for (const entry of ['lib', 'cordis.patch.yml', 'locale', 'icon.svg', 'skill', 'install_skill.py', 'CHANGELOG.md', 'PUBLISHING.md', 'PILOT.md']) {
    assert.ok(PACKAGE.files.includes(entry), `package.json files must include ${entry}`)
    await access(join(ROOT, entry))
  }
  for (const script of ['test', 'test:python', 'test:node', 'verify']) {
    assert.equal(typeof PACKAGE.scripts[script], 'string', `${script} script is required`)
  }
})

test('bundle patch inserts one skill-provider row and changes nothing else', async () => {
  const patch = await readFile(join(ROOT, 'cordis.patch.yml'), 'utf8')
  const rows = patch.split(/\r?\n/u)
    .map(line => line.trimEnd())
    .filter(line => line.trim() !== '' && !line.trim().startsWith('#'))
  assert.deepEqual(rows, [
    '- insert:',
    '    - id: perrylink-cua-industry-sop',
    '      name: dsh-cua-industry-sop',
  ])
  // The patch must not override CUA, application grants, or any preset row.
  assert.ok(!/ui-cua|offerSkill|preset-|allowedApps|approval/i.test(rows.join('\n')))
})

test('locale metadata and icon are packaged and valid', async () => {
  for (const locale of ['en', 'zh']) {
    const metadata = JSON.parse(await readFile(join(ROOT, 'locale', `${locale}.json`), 'utf8'))
    assert.equal(typeof metadata.meta.title, 'string')
    assert.ok(metadata.meta.title.length > 0)
    assert.equal(typeof metadata.meta.description, 'string')
    assert.ok(metadata.meta.description.length > 20)
  }
  const icon = await readFile(join(ROOT, 'icon.svg'), 'utf8')
  assert.ok(icon.startsWith('<svg'))
  assert.match(icon, /width="36"/u)
  assert.match(icon, /height="36"/u)
  assert.match(icon, /viewBox="0 0 36 36"/u)
  assert.ok(!/<(?:script|style|image|foreignObject)\b/iu.test(icon))
  assert.ok((await stat(join(ROOT, 'icon.svg'))).size < 256 * 1024)
})

test('plugin registers a skill provider with a directory resourceBase', async () => {
  assert.equal(typeof plugin.apply, 'function')
  assert.equal(plugin.name, 'dsh-cua-industry-sop')
  assert.deepEqual(plugin.inject, ['skills'])
  assert.equal(plugin.SKILL_NAME, 'cua-industry-sop')
  assert.equal(plugin.SKILL_PROVIDER, 'dsh-cua-industry-sop')

  const fake = fakeContext()
  plugin.apply(fake.ctx)
  const provider = fake.provider
  assert.equal(provider.name, plugin.SKILL_PROVIDER)
  assert.equal(typeof provider.list, 'function')
  assert.equal(typeof provider.get, 'function')

  const options = { signal: new AbortController().signal }
  const observation = await provider.list(options)
  assert.equal(observation.complete, true)
  assert.equal(observation.candidates.length, 1)
  const [candidate] = observation.candidates
  assert.equal(candidate.name, 'cua-industry-sop')
  assert.equal(candidate.description, SKILL.description)
  assert.equal(candidate.provider, plugin.SKILL_PROVIDER)
  assert.equal(candidate.source, 'bundled')
  assert.equal(candidate.rank, plugin.SKILL_RANK)
  assert.equal(candidate.rank, 600)
  assert.deepEqual(candidate.invocation, { modelInvocable: true, userInvocable: true })
  assert.deepEqual(candidate.resourceBase, {
    kind: 'directory',
    path: SKILL_DIR.split(sep).join('/'),
  })
  assert.equal(candidate.locator, join(SKILL_DIR, 'SKILL.md'))

  const loaded = await provider.get(candidate, options)
  assert.equal(loaded.name, candidate.name)
  assert.equal(loaded.description, candidate.description)
  assert.equal(loaded.provider, candidate.provider)
  assert.equal(loaded.source, candidate.source)
  assert.deepEqual(loaded.invocation, candidate.invocation)
  assert.deepEqual(loaded.resourceBase, candidate.resourceBase)
  assert.equal('rank' in loaded, false)
  assert.equal('locator' in loaded, false)
  assert.equal(loaded.content, SKILL.content)
  assert.ok(!loaded.content.startsWith('---'))
  assert.equal(fake.invalidations, 0)
})

test('skill catalog entry does not collide with the built-in computer-use skill', async () => {
  const fake = fakeContext()
  plugin.apply(fake.ctx)
  const observation = await fake.provider.list({ signal: new AbortController().signal })
  const names = observation.candidates.map(candidate => candidate.name)
  assert.deepEqual(names, ['cua-industry-sop'])
  assert.notEqual(names[0], 'computer-use')
  assert.notEqual(names[0], 'office')
  assert.match(names[0], /^[a-z0-9]+(?:-[a-z0-9]+)*$/u)
})

test('every relative SOP resource is present and is the canonical package copy', async () => {
  for (const id of SKILL_IDS) {
    const relative = `references/sops/${id}.yaml`
    assert.ok(SKILL.content.includes(relative), `SKILL.md must reference ${relative}`)
    const resource = await readFile(join(SKILL_DIR, relative))
    const canonical = await readFile(join(ROOT, 'sops', `${id}.yaml`))
    assert.deepEqual(resource, canonical, `${relative} must match sops/${id}.yaml`)
  }
  assert.ok(SKILL.content.includes('references/execution-checklist.md'))
  await access(join(SKILL_DIR, 'references', 'execution-checklist.md'))
})

test('frontmatter parser handles the declared skill and rejects malformed metadata', () => {
  assert.equal(SKILL.name, 'cua-industry-sop')
  assert.ok(SKILL.description.includes('需现场验证'))
  assert.ok(SKILL.content.includes('## 硬不变量'))
  const quoted = plugin.parseSkillFrontmatter(
    '---\nname: sample-skill\ndescription: "A: quoted value"\nunknown: ignored\n---\n\nBody.\n',
    'sample',
  )
  assert.deepEqual(quoted, { name: 'sample-skill', description: 'A: quoted value', content: 'Body.' })
  assert.throws(() => plugin.parseSkillFrontmatter('no frontmatter', 'bad'), /missing YAML frontmatter/u)
  assert.throws(
    () => plugin.parseSkillFrontmatter('---\nname: bad_name\ndescription: x\n---\nBody\n', 'bad'),
    /kebab-case/u,
  )
  assert.throws(
    () => plugin.parseSkillFrontmatter('---\nname: sample-skill\n---\nBody\n', 'bad'),
    /"description" is required/u,
  )
  assert.throws(
    () => plugin.parseSkillFrontmatter('---\nname: sample-skill\ndescription: >\n  folded\n---\nBody\n', 'bad'),
    /unsupported value/u,
  )
})
