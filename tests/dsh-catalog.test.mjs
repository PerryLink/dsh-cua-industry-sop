/**
 * Optional integration check against an installed DSH skill registry.
 * The package itself has no DSH dependency; when DSH is not installed these
 * tests are skipped. Point DSH_INSTALL_DIR at the running @deepseek-ai/dsh
 * package directory (for a checkout, its apps/cli) to run them.
 */
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, join, resolve } from 'node:path'
import test from 'node:test'
import { fileURLToPath, pathToFileURL } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const plugin = await import('../lib/index.js')

async function loadDsh() {
  const anchors = []
  if (process.env.DSH_INSTALL_DIR) anchors.push(process.env.DSH_INSTALL_DIR)
  try {
    const npm = process.platform === 'win32' ? 'npm.cmd' : 'npm'
    const globalRoot = execFileSync(npm, ['root', '-g'], {
      encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], timeout: 10_000,
    }).trim()
    if (globalRoot) {
      anchors.push(join(globalRoot, '@deepseek-ai', 'dsh'))
      anchors.push(globalRoot)
    }
  } catch {
    // npm may be unavailable; DSH_INSTALL_DIR remains the only anchor then.
  }
  for (const anchor of anchors) {
    try {
      const manifestPath = join(anchor, 'package.json')
      if (!existsSync(manifestPath)) continue
      const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'))
      const require = createRequire(manifestPath)
      const skillEntry = require.resolve('@deepseek-ai/dsh-skill')
      const cordisEntry = require.resolve('@deepseek-ai/cordis')
      const skillModule = await import(pathToFileURL(skillEntry).href)
      const cordisModule = await import(pathToFileURL(cordisEntry).href)
      if (typeof skillModule.SkillRegistry !== 'function' || typeof cordisModule.Context !== 'function') continue
      return {
        Context: cordisModule.Context,
        SkillRegistry: skillModule.SkillRegistry,
        BUNDLED_SKILL_RANK: skillModule.BUNDLED_SKILL_RANK,
        version: manifest.name === '@deepseek-ai/dsh' ? manifest.version : undefined,
      }
    } catch {
      // Try the next installation anchor.
    }
  }
  return undefined
}

const dsh = await loadDsh()
const skip = dsh === undefined
  ? 'DSH installation not found; set DSH_INSTALL_DIR to run the real skill-registry checks'
  : false

test('DSH skill registry discovers, loads, and co-exists with the built-in skill name', { skip }, async (t) => {
  t.diagnostic(`integration target: DSH ${dsh.version ?? '(version unknown)'}`)
  assert.equal(plugin.SKILL_RANK, dsh.BUNDLED_SKILL_RANK)
  const ctx = new dsh.Context()
  await ctx.plugin(dsh.SkillRegistry)
  await ctx.plugin(plugin)

  const snapshot = await ctx.skills.snapshot({ signal: new AbortController().signal })
  assert.equal(snapshot.complete, true)
  const summary = snapshot.skills.find(skill => skill.name === 'cua-industry-sop')
  assert.ok(summary, 'cua-industry-sop must appear in the skill catalog')
  assert.equal(summary.provider, plugin.SKILL_PROVIDER)
  assert.equal(summary.source, 'bundled')
  assert.deepEqual(summary.invocation, { modelInvocable: true, userInvocable: true })
  assert.equal(summary.resourceBase.kind, 'directory')
  assert.ok(existsSync(join(summary.resourceBase.path, 'SKILL.md')))

  const loaded = await ctx.skills.get('cua-industry-sop')
  assert.ok(loaded)
  assert.equal(loaded.provider, plugin.SKILL_PROVIDER)
  assert.ok(loaded.content.includes('## 硬不变量'))
  assert.ok(!loaded.content.startsWith('---'))

  // Simulate the built-in computer-use skill's provider and verify the two
  // names coexist; the catalog must not collapse our skill into the built-in one.
  const unmount = ctx.skills.registerProvider(() => ({
    name: 'mock-native-cua',
    async list() {
      return [{
        name: 'computer-use',
        description: 'Built-in CUA rules (mock registration for a uniqueness check).',
        invocation: { modelInvocable: true, userInvocable: true },
        provider: 'mock-native-cua',
        source: 'bundled',
        rank: dsh.BUNDLED_SKILL_RANK,
        locator: 'mock-computer-use',
      }]
    },
    async get(candidate, options) {
      return { ...candidate, content: 'mock built-in body' }
    },
  }))
  const names = (await ctx.skills.list()).map(skill => skill.name)
  assert.ok(names.includes('computer-use'))
  assert.ok(names.includes('cua-industry-sop'))
  unmount()
  assert.deepEqual((await ctx.skills.list()).map(skill => skill.name), ['cua-industry-sop'])
})
