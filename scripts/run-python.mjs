import { spawnSync } from 'node:child_process'

const args = process.argv.slice(2)
const candidates = process.platform === 'win32'
  ? [
      { cmd: 'py', prefix: ['-3'] },
      { cmd: 'python', prefix: [] },
      { cmd: 'python3', prefix: [] },
    ]
  : [
      { cmd: 'python3', prefix: [] },
      { cmd: 'python', prefix: [] },
    ]

for (const cand of candidates) {
  const probe = spawnSync(cand.cmd, [...cand.prefix, '--version'], { encoding: 'utf8', windowsHide: true })
  if (probe.status === 0 && !/Microsoft Store/i.test((probe.stdout ?? '') + (probe.stderr ?? ''))) {
    const res = spawnSync(cand.cmd, [...cand.prefix, ...args], { stdio: 'inherit', windowsHide: true })
    process.exit(res.status ?? 1)
  }
}

console.error('No working Python 3 interpreter found (tried py -3, python, python3).')
process.exit(1)
