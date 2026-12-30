/** DSH skill provider for the read-only industry CUA SOP pack. */
import { readFile } from 'node:fs/promises'
import { isAbsolute, join, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

/** Cordis plugin identity. */
export const name = 'dsh-cua-industry-sop'
/** Registry used by the bundled provider. */
export const inject = ['skills']

/** Skill name declared by `skill/cua-industry-sop/SKILL.md`. */
export const SKILL_NAME = 'cua-industry-sop'
/** Provider name shown in skill summaries. */
export const SKILL_PROVIDER = 'dsh-cua-industry-sop'
/** Matches DSH's `BUNDLED_SKILL_RANK`; no dependency on the DSH package is imported. */
export const SKILL_RANK = 600
/** Directory containing this package's skill folders, resolved beside `lib/`. */
export const SKILL_ROOT = fileURLToPath(new URL('../skill/', import.meta.url))

const SKILL_NAME_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/u
const FRONTMATTER = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/u

/**
 * Parse the small, scalar-only YAML frontmatter used by this package's SKILL.md.
 * The package has no runtime dependencies, so nested YAML, flow collections, and
 * block scalars are rejected instead of being interpreted incorrectly.
 * @param raw - complete SKILL.md text.
 * @param source - label used in errors.
 * @returns the declared name, description, and the Markdown body without frontmatter.
 */
export function parseSkillFrontmatter(raw, source = 'SKILL.md') {
  const match = FRONTMATTER.exec(raw)
  if (match?.[1] === undefined) throw new Error(`${source}: missing YAML frontmatter`)
  const fields = Object.create(null)
  const lines = match[1].split(/\r?\n/u)
  for (const [index, line] of lines.entries()) {
    if (/^\s*$/u.test(line) || /^\s*#/u.test(line)) continue
    const pair = /^([A-Za-z0-9_-]+):(?:\s*(.*))?$/u.exec(line)
    if (pair?.[1] === undefined) {
      throw new Error(`${source}: unsupported frontmatter line ${index + 2}: ${line}`)
    }
    const value = (pair[2] ?? '').trim()
    if (value === '' || /^[|>\[{&*!]/u.test(value)) {
      throw new Error(`${source}: unsupported value for frontmatter field "${pair[1]}"`)
    }
    fields[pair[1]] = scalar(value, source, pair[1])
  }
  const { name, description } = fields
  if (typeof name !== 'string' || !SKILL_NAME_PATTERN.test(name)) {
    throw new Error(`${source}: frontmatter "name" must be kebab-case`)
  }
  if (typeof description !== 'string' || description.length === 0) {
    throw new Error(`${source}: frontmatter "description" is required`)
  }
  const content = raw.slice(match[0].length).trim()
  if (content.length === 0) throw new Error(`${source}: skill body is empty`)
  return { name, description, content }
}

function scalar(value, source, field) {
  if (value.startsWith('"') && value.endsWith('"') && value.length >= 2) {
    try {
      return JSON.parse(value)
    } catch {
      throw new Error(`${source}: invalid double-quoted frontmatter field "${field}"`)
    }
  }
  if (value.startsWith("'") && value.endsWith("'") && value.length >= 2) {
    return value.slice(1, -1).replace(/''/gu, "'")
  }
  return value
}

function failureOf(error) {
  const code = error instanceof Error && 'code' in error ? error.code : undefined
  return code === 'ENOENT' || code === 'ENOTDIR'
}

/**
 * Register the packaged `cua-industry-sop` skill with `ctx.skills`. Discovery
 * reads `SKILL.md` on every list; loading reads it again and exposes the
 * package skill directory as `resourceBase` so `references/...` stays relative.
 * @param ctx - Context carrying the skill registry.
 */
export function apply(ctx) {
  const assetRoot = SKILL_ROOT
  if (!isAbsolute(assetRoot)) throw new Error('dsh-cua-industry-sop: skill root must be absolute')
  const directory = join(assetRoot, SKILL_NAME)
  const skillPath = join(directory, 'SKILL.md')
  const reportedFailures = new Map()
  const report = (message) => {
    if (reportedFailures.get(message) === true) return
    reportedFailures.set(message, true)
    if (typeof ctx.logger?.warn === 'function') ctx.logger.warn(message)
  }
  async function readSkill(signal) {
    const fiberSignal = ctx.fiber?.signal
    let raw
    let controller
    let onSig
    let onFiber
    let effectiveSignal = signal ?? fiberSignal
    if (signal && fiberSignal && signal !== fiberSignal) {
      if (signal.aborted) {
        effectiveSignal = signal
      } else if (fiberSignal.aborted) {
        effectiveSignal = fiberSignal
      } else {
        controller = new AbortController()
        onSig = () => controller.abort(signal.reason)
        onFiber = () => controller.abort(fiberSignal.reason)
        signal.addEventListener('abort', onSig, { once: true })
        fiberSignal.addEventListener('abort', onFiber, { once: true })
        effectiveSignal = controller.signal
      }
    }
    try {
      raw = await readFile(skillPath, { encoding: 'utf8', signal: effectiveSignal })
    } catch (error) {
      if (effectiveSignal?.aborted === true) throw error
      return { kind: 'failed', error, persistent: failureOf(error) }
    } finally {
      if (onSig && signal) signal.removeEventListener('abort', onSig)
      if (onFiber && fiberSignal) fiberSignal.removeEventListener('abort', onFiber)
    }
    try {
      const parsed = parseSkillFrontmatter(raw, skillPath)
      if (parsed.name !== SKILL_NAME) {
        throw new Error(`${skillPath}: declares skill "${parsed.name}", expected "${SKILL_NAME}"`)
      }
      return { kind: 'loaded', ...parsed }
    } catch (error) {
      return { kind: 'failed', error, persistent: true }
    }
  }
  function failed(error, persistent) {
    report(`dsh-cua-industry-sop: skill "${SKILL_NAME}" is unavailable: ${String(error)}`)
    return { kind: 'failed', error, persistent }
  }

  const registerProvider = () => {
    const dispose = ctx.skills.registerProvider((control) => ({
      name: SKILL_PROVIDER,
      async list(options) {
        const read = await readSkill(options?.signal)
        if (read.kind === 'failed') {
          failed(read.error, read.persistent)
          return { candidates: [], complete: read.persistent }
        }
        /** @type {import('@deepseek-ai/dsh-skill').SkillCandidate} */
        const candidate = {
          name: SKILL_NAME,
          description: read.description,
          invocation: { modelInvocable: true, userInvocable: true },
          provider: SKILL_PROVIDER,
          source: 'bundled',
          rank: SKILL_RANK,
          resourceBase: { kind: 'directory', path: directory.split(sep).join('/') },
          locator: skillPath,
        }
        return { candidates: [candidate], complete: true }
      },
      async get(candidate, options) {
        const read = await readSkill(options?.signal)
        if (read.kind === 'failed') {
          const failure = failed(read.error, read.persistent)
          if (!failure.persistent) throw failure.error
          control.invalidate()
          return undefined
        }
        if (candidate.name !== SKILL_NAME) return undefined
        const { rank: _rank, locator: _locator, ...summary } = candidate
        return { ...summary, content: read.content }
      },
    }))
    return () => {
      if (typeof dispose === 'function') dispose()
    }
  }
  if (typeof ctx.effect === 'function') {
    ctx.effect(registerProvider, 'dsh-cua-industry-sop: skill provider')
  } else {
    registerProvider()
  }
}
