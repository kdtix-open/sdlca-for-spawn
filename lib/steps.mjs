// SPDX-License-Identifier: Apache-2.0
// Run a checked step file on the page of a body that is already in the world, the way a player would: keys, a click on a control, a picture.
// usage: bun lib/steps.mjs <cdp-url> <plan.json> <work-folder>
// The plan is what lib/play.py prepare printed (the steps and the click latch). Pictures are written to <work-folder>/step-<n>.png and the
// report to <work-folder>/report.json; bin/sdlca-look places the pictures and prints the report. Exit status: 0 every step ran (a failed
// expect is in the report, not an error), 6 a step failed, 5 the page could not be reached, anything else it failed.
// It attaches over the Chrome DevTools Protocol to the page that `spawn client join --render cpu` started, and only on this machine. The
// click latch is checked again here against the control that was really found, so a label that resolves to another button than the one
// it names is still caught. Nothing from the page's address, storage or cookies is read or printed.
import { chromium } from 'playwright-core'
import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

// Steps whose failure stops the run: what follows would be about a page that did not do what the step said.
const ACTIONS = ['press', 'press-to-show', 'press-to-hide', 'free-cursor', 'click-text', 'shot']

const MAX_STEP_MS = 20000

// The control a label names: a visible button-like element whose text, title, aria-label or data-sdlca name is the label (an exact one
// first, else one that holds it). Spawn draws its HUD plates inside a frame of the page, not in the top document, so every frame is searched.
// More than one match, in all the frames together, is an error: the step must say which.
const CONTROLS = 'button, [role=button], a[href], input[type=button], input[type=submit], summary, [data-sdlca]'
// The frames a player can see: a frame whose element is hidden (the plate is closed) shows nothing, whatever text its document still holds.
async function shows(frame) {
  for (let f = frame; f.parentFrame(); f = f.parentFrame()) {
    try {
      if (!(await (await f.frameElement()).isVisible())) return false
    } catch {
      return false
    }
  }
  return true
}
async function live(page) {
  const out = []
  for (const f of page.frames()) if (!f.isDetached() && (await shows(f))) out.push(f)
  return out
}

export async function findControl(page, label) {
  const needle = label.trim().toLowerCase()
  const rows = []
  for (const [frameIndex, frame] of (await live(page)).entries()) {
    const found = await frame.evaluate(({ selector, needle }) => {
      const visible = (el) => {
        const r = el.getBoundingClientRect()
        const s = getComputedStyle(el)
        return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'
      }
      const out = []
      document.querySelectorAll(selector).forEach((el, index) => {
        if (!visible(el)) return
        const texts = {
          text: (el.innerText || el.value || '').replace(/\s+/g, ' ').trim(),
          title: (el.getAttribute('title') || '').trim(),
          aria: (el.getAttribute('aria-label') || '').trim(),
          name: (el.getAttribute('data-sdlca') || '').trim(),
        }
        const all = Object.values(texts).map((t) => t.toLowerCase())
        const exact = all.some((t) => t === needle)
        const holds = all.some((t) => t && t.includes(needle))
        if (exact || holds) out.push({ index, exact, texts })
      })
      return out
    }, { selector: CONTROLS, needle }).catch(() => [])
    for (const r of found) rows.push({ ...r, frameIndex })
  }
  const exact = rows.filter((r) => r.exact)
  const pool = exact.length ? exact : rows
  if (pool.length === 0) return { error: 'no visible control has that text, title or name' }
  if (pool.length > 1) return { error: pool.length + ' visible controls match; say which: the exact full text of one (with its icon), or its data-sdlca name (' + pool.slice(0, 4).map((r) => JSON.stringify(r.texts.text || r.texts.name || r.texts.title)).join(', ') + ')' }
  return { frameIndex: pool[0].frameIndex, index: pool[0].index, texts: pool[0].texts }
}

function latch(policy, texts) {
  if (policy.mode === 'any') return null
  if (policy.mode === 'none') return 'SDLCA_PLAY_CLICKS=none (no clicks)'
  // A control the world gave a data-sdlca name is judged by that name alone (hyphens and underscores read as spaces), unless the owner asked
  // for every control to be judged by all its text (SDLCA_PLAY_NAMED=text).
  const judged = texts.name && policy.named !== 'text' ? [texts.name.replace(/[-_]+/g, ' ')] : Object.values(texts).filter(Boolean)
  const low = judged.map((t) => t.replace(/\s+/g, ' ').toLowerCase())
  for (const word of policy.never) if (low.some((t) => t.includes(word))) return word
  return null
}

async function freeCursor(page) {
  await page.evaluate(() => { if (document.pointerLockElement) document.exitPointerLock() }).catch(() => {})
  await new Promise((resolve) => setTimeout(resolve, 250))
}

async function visibleText(page, needle) {
  for (const frame of await live(page)) {
    const hit = await frame.evaluate((needle) => (document.body ? document.body.innerText : '').replace(/\s+/g, ' ').toLowerCase().includes(needle), needle.toLowerCase()).catch(() => false)
    if (hit) return true
  }
  return false
}

async function visibleName(page, name) {
  for (const frame of await live(page)) {
    const hit = await frame.evaluate((name) => [...document.querySelectorAll('[data-sdlca]')].some((el) => {
      const r = el.getBoundingClientRect()
      return el.getAttribute('data-sdlca') === name && r.width > 0 && r.height > 0
    }), name).catch(() => false)
    if (hit) return true
  }
  return false
}

// The software-rendered page draws slowly while the world loads, and the client ends a page that finishes no frame in 2 seconds ("eye lost"),
// which a picture taken at the wrong moment can bring on. Before the first step this waits until frames come quickly (three in a row that
// take under 0.7 s each), for at most maxMs. It never gives up silently: the report says whether the page settled and how long it took.
export async function settle(page, maxMs = 90000) {
  const t0 = Date.now()
  let quick = 0
  while (Date.now() - t0 < maxMs) {
    const t = Date.now()
    const drew = await Promise.race([
      page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true))))),
      new Promise((resolve) => setTimeout(() => resolve(false), 3000)),
    ]).catch(() => false)
    if (drew && Date.now() - t < 700) {
      if (++quick >= 3) return { settled: true, ms: Date.now() - t0 }
    } else {
      quick = 0
    }
    await new Promise((resolve) => setTimeout(resolve, 700))
  }
  return { settled: false, ms: Date.now() - t0 }
}

// Run the steps. A failed step is recorded and the run goes on only for expects; a failed press or click stops the run (what follows would
// be about a page that did not do what the step said).
export async function runSteps(page, plan, folder) {
  const report = []
  for (const step of plan.steps) {
    const row = { n: step.n, verb: step.verb, ok: false, detail: '' }
    report.push(row)
    try {
      if (step.verb === 'press') {
        await page.keyboard.press(step.arg)
        await page.waitForTimeout(300)
        row.ok = true
      } else if (step.verb === 'press-to-show' || step.verb === 'press-to-hide') {
        // Idempotent: a toggle key pressed on a plate that is already open would shut it, so look first and press only if needed.
        const want = step.verb === 'press-to-show'
        if ((await visibleText(page, step.label)) === want) {
          row.ok = true
          row.detail = want ? 'already visible, no key pressed' : 'already gone, no key pressed'
        } else {
          await page.keyboard.press(step.key)
          await page.waitForTimeout(500)
          row.ok = (await visibleText(page, step.label)) === want
          row.detail = row.ok ? (want ? 'visible after the key' : 'gone after the key') : (want ? 'still not visible after the key' : 'still visible after the key')
        }
      } else if (step.verb === 'free-cursor') {
        await freeCursor(page)
        row.ok = true
      } else if (step.verb === 'wait') {
        await page.waitForTimeout(step.arg * 1000)
        row.ok = true
      } else if (step.verb === 'click-text') {
        await freeCursor(page) // a click needs a free cursor; under the pointer lock it would be the game's click
        const control = await findControl(page, step.arg)
        if (control.error) {
          row.detail = control.error
        } else {
          const refused = latch(plan.policy, control.texts)
          if (refused) {
            row.detail = 'refused by the click latch: the control says ' + JSON.stringify(refused) + ' (SDLCA_PLAY_CLICKS=' + plan.policy.mode + ', set in the account\'s env file)'
          } else {
            (await live(page))[control.frameIndex].locator(CONTROLS).nth(control.index).click({ timeout: 8000 })
            await page.waitForTimeout(400)
            row.ok = true
          }
        }
      } else if (step.verb === 'expect-text') {
        row.ok = await visibleText(page, step.arg)
        row.detail = row.ok ? 'visible' : 'not visible'
      } else if (step.verb === 'expect-gone') {
        row.ok = !(await visibleText(page, step.arg))
        row.detail = row.ok ? 'not visible' : 'still visible'
      } else if (step.verb === 'expect-name') {
        const hit = await visibleName(page, step.arg)
        row.ok = hit
        row.detail = hit ? 'visible' : 'no visible control has that name'
      } else if (step.verb === 'shot') {
        await page.screenshot({ path: join(folder, 'step-' + step.n + '.png'), timeout: 75000 })
        row.ok = true
      }
    } catch (error) {
      row.ok = false
      // Why it failed, in one line: the error's first line with any web address cut out (a page's address can carry a session), never its stack.
      const why = String((error && error.message) || '').split('\n')[0].replace(/\b[a-z][a-z0-9+.-]*:\/\/\S+/gi, '[address]').slice(0, 140)
      row.detail = (error && error.name === 'TimeoutError') ? 'the page did not answer in time' + (why ? ': ' + why : '') : 'the page refused the step' + (why ? ': ' + why : '')
    }
    if (!row.ok && ACTIONS.includes(step.verb)) break
  }
  return report
}

if (import.meta.main) {
  const [, , cdp, planPath, folder] = process.argv
  if (!cdp || !planPath || !folder) {
    console.error('usage: steps.mjs <cdp-url> <plan.json> <work-folder>')
    process.exit(2)
  }
  const host = new URL(cdp).hostname
  if (host !== '127.0.0.1' && host !== 'localhost') {
    console.error('refusing a CDP endpoint that is not on this machine')
    process.exit(2)
  }
  const plan = JSON.parse(readFileSync(planPath, 'utf8'))
  let browser
  try {
    browser = await chromium.connectOverCDP(cdp)
  } catch {
    console.error('steps.mjs: could not reach the page at the address given; its body may have ended')
    process.exit(5)
  }
  let code = 0
  try {
    const page = browser.contexts()[0]?.pages()[0]
    if (!page) {
      console.error('steps.mjs: the body has no page')
      process.exit(5)
    }
    const timer = setTimeout(() => { console.error('steps.mjs: the steps took too long'); process.exit(124) }, MAX_STEP_MS * plan.steps.length + 100000)
    const settled = await settle(page)
    const report = await runSteps(page, plan, folder)
    clearTimeout(timer)
    writeFileSync(join(folder, 'report.json'), JSON.stringify({ steps: report, settle: settled }))
    if (report.length < plan.steps.length || report.some((r) => !r.ok && ACTIONS.includes(r.verb))) code = 6
  } finally {
    await browser.close() // lets go of the page; the body stays in the world
  }
  process.exit(code)
}
