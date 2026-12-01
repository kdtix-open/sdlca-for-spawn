// SPDX-License-Identifier: Apache-2.0
// A real-browser check of lib/steps.mjs against tests/browser/plate.html. It is NOT part of tests/run.sh (CI has no browser): run it by hand
// with   bun tests/browser/run.mjs   after   bun install   and a Chromium that playwright-core can start (PLAYWRIGHT_CHROMIUM or its cache).
import { chromium } from 'playwright-core'
import { existsSync, mkdtempSync, readdirSync } from 'node:fs'
import { tmpdir, homedir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { runSteps } from '../../lib/steps.mjs'

const here = dirname(fileURLToPath(import.meta.url))
const cache = join(homedir(), '.cache', 'ms-playwright')
const found = process.env.PLAYWRIGHT_CHROMIUM || (existsSync(cache) ? readdirSync(cache).filter((d) => d.startsWith('chromium-')).map((d) => join(cache, d, 'chrome-linux', 'chrome')).find(existsSync) : undefined)
const browser = await chromium.launch({ executablePath: found, args: ['--no-sandbox'] })
let failed = 0
let last = null
const check = (name, ok) => { console.log((ok ? '  ok   ' : '  FAIL ') + name); if (!ok) { failed++; if (last) console.log('       report:', JSON.stringify(last.map((x) => [x.n, x.verb, x.ok, x.detail]))) } }
const never = ['good', 'needs work', 'swap prover', 'add prover', 'assign', 'reopen', 'send']
const plan = (mode, steps, allow = []) => ({ policy: { mode, never: never.filter((w) => !allow.includes(w)) }, steps: steps.map((s, i) => ({ n: i + 1, ...s })) })
async function run(mode, steps, allow) {
  const page = await browser.newPage()
  await page.goto('file://' + join(here, 'plate.html'))
  const folder = mkdtempSync(join(tmpdir(), 'steps-'))
  const report = await runSteps(page, plan(mode, steps, allow), folder)
  last = report
  const sealed = await page.evaluate(() => window.sealed || null)
  const lastKey = await page.evaluate(() => window.lastKey || null)
  await page.close()
  return { report, sealed, lastKey, folder }
}
let r = await run('guarded', [
  { verb: 'press', arg: 'Shift+/' }, { verb: 'expect-text', arg: 'Try Walk' }, { verb: 'expect-name', arg: 'tw-prover-row' },
  { verb: 'click-text', arg: 'oldest' }, { verb: 'expect-text', arg: 'sorted: oldest' }, { verb: 'shot' },
  { verb: 'press', arg: 'Shift+/' }, { verb: 'expect-gone', arg: 'prover: sdlca_spawn' },
])
console.log('Shift+/ arrived as', r.lastKey)
check('a plate opens with its key, shows its parts, a safe click works, the key closes it', r.report.every((x) => x.ok))
check('a picture was written', existsSync(join(r.folder, 'step-6.png')))
r = await run('guarded', [{ verb: 'click-text', arg: 'tw-open' }, { verb: 'expect-text', arg: 'walk again' }, { verb: 'click-text', arg: 'tw-close' }, { verb: 'expect-gone', arg: 'walk again' }])
check('a control in the top page opens the plate, and a control inside its frame closes it', r.report.every((x) => x.ok))
r = await run('guarded', [{ verb: 'press', arg: 'Shift+/' }, { verb: 'click-text', arg: '✓ Good' }])
check('guarded: a click on Good is refused and nothing was clicked', !r.report[1].ok && /latch/.test(r.report[1].detail) && r.sealed === null)
r = await run('guarded', [{ verb: 'press', arg: 'Shift+/' }, { verb: 'click-text', arg: 'seal' }])
check('guarded: a control whose TITLE says Good is refused at click time even though its label is not on the list', !r.report[1].ok && /latch/.test(r.report[1].detail) && r.sealed === null)
r = await run('guarded', [{ verb: 'press', arg: 'Shift+/' }, { verb: 'click-text', arg: 'twin one' }])
check('two controls with the same text: refused as ambiguous', !r.report[1].ok && /match/.test(r.report[1].detail))
r = await run('guarded', [{ verb: 'press', arg: 'Shift+/' }, { verb: 'click-text', arg: 'nothing like this' }])
check('no such control: a failed step, not a click', !r.report[1].ok && /no visible control/.test(r.report[1].detail))
r = await run('any', [{ verb: 'press', arg: 'Shift+/' }, { verb: 'click-text', arg: '✓ Good' }])
check('any: the latch is off and the click goes through', r.report[1].ok && r.sealed === 'good')
r = await run('guarded', [{ verb: 'press', arg: 'Shift+/' }, { verb: 'click-text', arg: '✓ Good' }], ['good'])
check('guarded with Good taken off the never list: the click goes through', r.report[1].ok && r.sealed === 'good')
r = await run('none', [{ verb: 'press', arg: 'Shift+/' }, { verb: 'click-text', arg: 'oldest' }])
check('none: no click at all', !r.report[1].ok && r.sealed === null)
r = await run('guarded', [{ verb: 'press', arg: 'Shift+/' }, { verb: 'expect-text', arg: 'not on the page' }, { verb: 'expect-name', arg: 'nope' }])
check('an expect that fails is a result and the run goes on', !r.report[1].ok && !r.report[2].ok && r.report.length === 3)
await browser.close()
console.log(failed ? failed + ' FAILED' : 'all ok')
process.exit(failed ? 1 : 0)
