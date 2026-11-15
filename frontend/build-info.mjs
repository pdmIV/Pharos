import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

export function buildInfo(root) {
  root = typeof root === 'string' ? root : fileURLToPath(root)
  const files = ['index.html', 'package.json', 'package-lock.json', 'tsconfig.json', 'vite.config.ts', 'build-info.mjs', 'build-info.d.mts']
  function walk(directory) {
    for (const entry of readdirSync(join(root, directory), { withFileTypes: true })) {
      const relative = `${directory}/${entry.name}`
      if (entry.isDirectory()) walk(relative)
      else if (entry.isFile()) files.push(relative)
    }
  }
  walk('src'); walk('public')
  const hash = createHash('sha256')
  for (const relative of files.sort()) {
    let bytes = readFileSync(join(root, relative))
    if (/\.(?:tsx?|css|html|json|svg|mjs|mts)$/.test(relative)) bytes = Buffer.from(bytes.toString('utf8').replaceAll('\r\n', '\n'))
    hash.update(relative); hash.update('\0'); hash.update(bytes); hash.update('\0')
  }
  let revision = null
  try { revision = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim() } catch { /* ZIP installs have no Git metadata. */ }
  return { product: 'Pharos', interface: 'liquid-glass', source_hash: hash.digest('hex'), revision }
}
