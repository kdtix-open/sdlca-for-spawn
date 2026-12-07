// SPDX-License-Identifier: Apache-2.0
// Save one screenshot of a joined body's page.
// usage: bun lib/shot.mjs <cdp-url> <out.png> [wait-seconds] [yaw|-] [pitch|-] [session] [at|-] [face|-] [stand-off-metres] [retry 0|1]
// at and face are 'x,y,z' in world metres: the body is stood there (a transient game script run, see place() below) and the camera is
// turned toward the face point from the eye (feet + 1.6 m). Yaw 0 faces -z (forward is (-sin yaw, -cos yaw)); positive pitch looks up.
// With a yaw or pitch it first aims the camera (see aim() below); the session names the body for `spawn client where`.
// Exit status: 0 a picture was saved; 3 the page was too busy to answer in time (try again); 4 the body could not be stood near the asked
// position (no picture is taken: it would show the wrong place); 5 the page could not be reached at all (a resident body that ended;
// bin/sdlca-look then joins cold); anything else, it failed.
// stand-off moves the stand point that many metres back from the face point along the line between them (no world geometry is read).
// retry 1 says an earlier attempt of the same look already placed and aimed the body: a body still in place is not placed again, and a
// camera still aimed is not aimed again (state.lookHold is still renewed).
// The page is the Chromium tab that `spawn client join --render cpu` prints; Playwright attaches to it
// over the Chrome DevTools Protocol. Only local endpoints are accepted.
// It writes the picture wherever it is told. bin/sdlca-look gives it a path in a private folder of its own and
// places the file at the caller's path afterwards, as a new file that never follows a link, and it does not show
// the "saved" line below, because that path is the private one.
import { chromium } from 'playwright-core'
import { execFileSync } from 'node:child_process'
import { appendFileSync } from 'node:fs'

const [, , cdp, out, wait = '8', yawArg = '-', pitchArg = '-', session = '', atArg = '-', faceArg = '-', standOffArg = '0', retryArg = '0'] = process.argv
const retry = retryArg === '1'
if (!cdp || !out) {
  console.error('usage: shot.mjs <cdp-url> <out.png> [wait-seconds] [yaw|-] [pitch|-] [session] [at|-] [face|-] [stand-off-metres] [retry 0|1]')
  process.exit(2)
}
const host = new URL(cdp).hostname
if (host !== '127.0.0.1' && host !== 'localhost') {
  console.error('refusing a CDP endpoint that is not on this machine')
  process.exit(2)
}

// One line of JSON for the account's trace file (bin/sdlca-look names it in SDLCA_TRACE_FILE), the same shape as lib/common.sh's trace: it
// never fails the picture, and only numbers and short plain words go in.
function trace(ev, fields) {
  const file = process.env.SDLCA_TRACE_FILE
  if (!file || process.env.SDLCA_TRACE === '0') return
  const clean = {}
  ev = String(ev).replace(/[^A-Za-z0-9._-]/g, '_').slice(0, 60)
  for (const [k, v] of Object.entries(fields || {})) clean[k.replace(/[^A-Za-z0-9_]/g, '_')] = typeof v === 'number' && Number.isFinite(v) ? Math.round(v) : String(v).replace(/[^A-Za-z0-9._:@/ -]/g, '_').slice(0, 200)
  for (const reserved of ['ts', 'turn', 'ev']) delete clean[reserved]
  try {
    appendFileSync(file, JSON.stringify({ ts: Date.now(), turn: process.env.SDLCA_TURN_ID || '-', ev, ...clean }) + '\n')
  } catch {}
}
const wrap = (d) => ((((d + 180) % 360) + 360) % 360) - 180
// The look as the game's own sim reports it (a documented verb), or null.
function readLook() {
  try {
    const text = execFileSync('spawn', ['client', 'where', '--name', session], { encoding: 'utf8', timeout: 30000, stdio: ['ignore', 'pipe', 'ignore'] })
    const m = /look: yaw (-?\d+)\D+pitch (-?\d+)/.exec(text)
    return m ? { yaw: Number(m[1]), pitch: Number(m[2]) } : null
  } catch {
    return null
  }
}
// Aim like a player: the first click takes the pointer lock, and under it a mouse move turns the look. How far a pixel turns it is not
// assumed: one small move measures it for each axis, then a few corrections close the gap. Best effort: a picture is taken either way.
async function aim(page, wantYaw, wantPitch) {
  if (retry) {
    const now = readLook()
    if (now && (wantYaw === null || Math.abs(wrap(wantYaw - now.yaw)) <= 3) && (wantPitch === null || Math.abs(wantPitch - now.pitch) <= 3)) {
      console.error('shot.mjs: the camera is still aimed from the earlier attempt (yaw ' + now.yaw + ' pitch ' + now.pitch + ')')
      return
    }
  }
  let size = page.viewportSize()
  if (!size) size = await page.evaluate(() => ({ width: innerWidth, height: innerHeight }))
  // A mouse move can only go as far as the page is wide, and under the pointer lock a move is all the turn there is: about 170 degrees from
  // one edge to the other. The click that takes the lock turns nothing, so it is made at the edge the turn starts from (moving right turns
  // the look to lower yaw, as in a game), and the whole width is then there to turn through.
  // A resident body can still hold the pointer lock from an earlier look. A click then is the GAME's click (the first one is the only click
  // that takes the lock), and a mouse move from an unknown place would turn the camera. Let the lock go first, so the aim starts as from new.
  await page.evaluate(() => { if (document.pointerLockElement) document.exitPointerLock() }).catch(() => {})
  await page.waitForTimeout(300)
  const first = readLook()
  let x = size.width / 2, y = size.height / 2
  if (first && wantYaw !== null && Math.abs(wrap(wantYaw - first.yaw)) > 25) x = wrap(wantYaw - first.yaw) < 0 ? 10 : size.width - 10
  if (first && wantPitch !== null && Math.abs(wantPitch - first.pitch) > 25) y = wantPitch - first.pitch < 0 ? size.height - 10 : 10
  await page.mouse.move(x, y)
  await page.mouse.click(x, y)
  await page.waitForTimeout(500)
  let look = readLook()
  if (!look) return console.error('shot.mjs: could not read the look; the camera was not aimed')
  const gain = { yaw: 0, pitch: 0 }
  const nudge = async (axis, px) => {
    const before = look
    const nx = axis === 'yaw' ? Math.min(Math.max(x + px, 10), size.width - 10) : x
    const ny = axis === 'pitch' ? Math.min(Math.max(y + px, 10), size.height - 10) : y
    const moved = axis === 'yaw' ? nx - x : ny - y
    if (moved === 0) return false
    const steps = Math.max(8, Math.ceil(Math.abs(moved) / 40))
    for (let i = 1; i <= steps; i++) await page.mouse.move(x + ((nx - x) * i) / steps, y + ((ny - y) * i) / steps)
    x = nx
    y = ny
    await page.waitForTimeout(400)
    look = readLook() || before
    const turned = axis === 'yaw' ? wrap(look.yaw - before.yaw) : look.pitch - before.pitch
    if (Math.abs(turned) >= 1) gain[axis] = turned / moved
    return true
  }
  for (let round = 0; round < 6; round++) {
    const errYaw = wantYaw === null ? 0 : wrap(wantYaw - look.yaw)
    const errPitch = wantPitch === null ? 0 : wantPitch - look.pitch
    if (Math.abs(errYaw) <= 3 && Math.abs(errPitch) <= 3) break
    console.error('shot.mjs: aim round ' + round + ': yaw ' + look.yaw + ' pitch ' + look.pitch + ', gains ' + gain.yaw.toFixed(3) + ' ' + gain.pitch.toFixed(3) + ', mouse at ' + Math.round(x) + ',' + Math.round(y))
    if (Math.abs(errYaw) > 3) await nudge('yaw', gain.yaw ? Math.max(-1300, Math.min(1300, Math.round(errYaw / gain.yaw))) : errYaw < 0 ? 30 : -30)
    if (Math.abs(errPitch) > 3) await nudge('pitch', gain.pitch ? Math.max(-700, Math.min(700, Math.round(errPitch / gain.pitch))) : errPitch > 0 ? -30 : 30)
  }
  console.error('shot.mjs: look is now yaw ' + look.yaw + ' pitch ' + look.pitch)
  // Say it plainly when the aim was not reached (the rounds ran out, or the mouse hit the edge of the page): a picture taken facing the wrong way
  // looks like a picture of an empty world, and the agent must not report it as what stood there.
  const missYaw = wantYaw === null ? 0 : Math.abs(wrap(wantYaw - look.yaw))
  const missPitch = wantPitch === null ? 0 : Math.abs(wantPitch - look.pitch)
  if (missYaw > 6 || missPitch > 6) console.error('shot.mjs: WARNING the aim was NOT reached: wanted yaw ' + wantYaw + ' pitch ' + wantPitch + ', the look is yaw ' + look.yaw + ' pitch ' + look.pitch + '; the picture may not show what was asked for')
}

const EYE = 1.6
// One tolerance for placing: the retry loop stops inside it, and a body that ends outside it is not a look of the asked place (metres, 3D).
const PLACE_TOL = 1.0
// A body or camera that ends nearer than this to the thing it should show gives a picture of a wall (metres).
const MIN_FACE_DISTANCE = 0.5
const near = (got, want) => Math.hypot(got[0] - want[0], got[1] - want[1], got[2] - want[2]) < PLACE_TOL
const point = (text) => text.split(',').map(Number)
// The body's position as the game's own sim reports it, or null.
function readPosition() {
  try {
    const text = execFileSync('spawn', ['client', 'where', '--name', session], { encoding: 'utf8', timeout: 30000, stdio: ['ignore', 'pipe', 'ignore'] })
    const m = /position: \((-?[\d.]+), (-?[\d.]+), (-?[\d.]+)\)/.exec(text)
    return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null
  } catch {
    return null
  }
}
// Stand the body's feet at a world position. It is a run of the client's `exec` in the game realm without --persist, so nothing is
// saved: the body moves in this room and the world's files are untouched. A world can move a body again while it arrives (a hold that
// keeps it on the floor), so the position is read back and the move is repeated a few times. Returns the position reached, or null.
async function place(target) {
  const [x, y, z] = target
  // state.lookHold is a convention that a world can honor: a body that carries it (a ctx.now() stamp, which a world treats as fresh for a few
  // minutes) is being looked through, so a script that moves idle bodies should leave it where it stands. Worlds that do not read it ignore it.
  const source = 'ctx.self.feetPosition = { x: ' + x + ', y: ' + y + ', z: ' + z + ' }; try { ctx.self.state.lookHold = ctx.now() } catch (e) {} return 1;'
  let got = null // always run once: it also renews state.lookHold, which a world treats as fresh for only a few minutes
  const before = retry ? readPosition() : null
  const attempts = before && near(before, target) ? 1 : 5 // an earlier attempt of this look already stood the body here: renew the hold and go on
  for (let attempt = 0; attempt < attempts; attempt++) {
    try {
      execFileSync('spawn', ['client', 'exec', '--name', session, '-e', source], { encoding: 'utf8', timeout: 60000, stdio: ['ignore', 'ignore', 'ignore'] })
    } catch {
      console.error('shot.mjs: the placement run failed (attempt ' + (attempt + 1) + ')')
    }
    await new Promise((resolve) => setTimeout(resolve, 1500)) // not page.waitForTimeout: the page can be replaced while the body is placed
    got = readPosition()
    if (got && near(got, target)) break
  }
  console.error('shot.mjs: body wanted at ' + target.join(', ') + ', now at ' + (got ? got.map((v) => v.toFixed(2)).join(', ') : 'unknown'))
  return got
}
// The yaw and pitch (degrees) that turn the camera from an eye toward a point. Forward is (-sin yaw, -cos yaw).
function lookAngles(eye, target) {
  const dx = target[0] - eye[0], dy = target[1] - eye[1], dz = target[2] - eye[2]
  const flat = Math.hypot(dx, dz)
  if (flat < 1e-6 && Math.abs(dy) < 1e-6) return null
  return { yaw: Math.round((Math.atan2(-dx, -dz) * 180) / Math.PI), pitch: Math.round((Math.atan2(dy, flat) * 180) / Math.PI) }
}

let browser
try {
  browser = await chromium.connectOverCDP(cdp)
} catch {
  console.error('shot.mjs: could not reach the page at the address given; its body may have ended')
  process.exit(5)
}
try {
  let page = browser.contexts()[0].pages()[0]
  // The software renderer draws nothing until the world has loaded, so early pictures are black. bin/sdlca-look decides whether a
  // picture is real, and calls this again until it is; this only waits as long as it is told and takes one picture.
  const w0 = Date.now()
  trace('shot.begin', { step: 'wait' })
  await page.waitForTimeout(Number(wait) * 1000)
  trace('shot.wait', { dur_ms: Date.now() - w0 })
  let wantYaw = yawArg === '-' ? null : wrap(Number(yawArg))
  let wantPitch = pitchArg === '-' ? null : Number(pitchArg)
  let feet = null
  if (atArg !== '-' && session) {
    const asked = point(atArg)
    const standOff = Number(standOffArg) || 0
    if (standOff > 0 && faceArg !== '-') {
      const f = point(faceArg)
      const flat = Math.hypot(asked[0] - f[0], asked[2] - f[2])
      if (flat > 1e-6) {
        asked[0] += ((asked[0] - f[0]) / flat) * standOff
        asked[2] += ((asked[2] - f[2]) / flat) * standOff
        console.error('shot.mjs: stand-off ' + standOff + ' m: the body is asked for ' + asked.map((v) => v.toFixed(2)).join(', '))
      }
    }
    const t0 = Date.now()
    trace('shot.begin', { step: 'place' })
    feet = await place(asked)
    const off = feet ? Math.hypot(feet[0] - asked[0], feet[1] - asked[1], feet[2] - asked[2]) : -1
    trace('shot.place', { dur_ms: Date.now() - t0, reached: feet ? feet.map((v) => v.toFixed(1)).join(',') : 'unknown', off_cm: off < 0 ? -1 : off * 100 })
    if (off > 0.75) console.error('shot.mjs: warning: the body stands ' + off.toFixed(2) + ' m from the asked spot; a collider or the world moved it, so the picture may not show what was meant')
    // A body that is not near the asked spot makes a picture of the wrong place (or of nothing: numbers that were local to a parent, not
    // world metres, put a body far below the floor). That is a failed look, said plainly, and not a picture.
    if (!feet || !near(feet, asked)) {
      console.error('shot.mjs: the body stands at ' + (feet ? feet.map((v) => v.toFixed(1)).join(', ') : 'an unknown place') + ', not near the ' + asked.join(', ') +
        ' that --at asked for, so no picture was taken. --at is in WORLD metres, where a scene child\'s feetPosition is local to its parent: add the parents\' positions' +
        ' (in The First Den the floor is y 24, and home-root sits at world -3, 24, -3). A y far below the floor means the numbers were local.')
      process.exitCode = 4
      throw new Error('placement failed')
    }
    page = browser.contexts()[0]?.pages()[0] // the page may have been replaced by the move
    if (!page) {
      console.error('shot.mjs: the page went away while the body was placed, so no picture was taken')
      process.exitCode = 4
      throw new Error('placement failed')
    }
  }
  if (faceArg !== '-' && session) {
    feet = feet || readPosition()
    if (!feet) console.error('shot.mjs: could not read where the body stands; --face was not used')
    else {
      const faceAt = point(faceArg)
      const gap = Math.hypot(faceAt[0] - feet[0], faceAt[1] - (feet[1] + EYE), faceAt[2] - feet[2])
      trace('shot.face', { dist_cm: gap * 100 })
      if (gap < MIN_FACE_DISTANCE) console.error('shot.mjs: warning: the eye is only ' + gap.toFixed(2) + ' m from the face point; the picture may show a wall or the inside of something. Try --stand-off 1.5')
      const angles = lookAngles([feet[0], feet[1] + EYE, feet[2]], faceAt)
      if (angles) {
        if (wantYaw === null) wantYaw = angles.yaw
        if (wantPitch === null) wantPitch = Math.max(-80, Math.min(80, angles.pitch))
      }
    }
  }
  if ((wantYaw !== null || wantPitch !== null) && session) {
    const t0 = Date.now()
    trace('shot.begin', { step: 'aim' })
    await aim(page, wantYaw, wantPitch)
    trace('shot.aim', { dur_ms: Date.now() - t0 })
  }
  const t1 = Date.now()
  trace('shot.begin', { step: 'screenshot' })
  // Playwright's own limit is 30 s, and a software-rendered 1280 x 720 frame took up to 21 s in a measured turn, so one slow frame was a failed attempt.
  await page.screenshot({ path: out, timeout: 75000 })
  trace('shot.screenshot', { dur_ms: Date.now() - t1 })
  // The picture took seconds to minutes: say where the body really stood when it was taken (a world script or a collider can move it).
  // The picture is kept either way.
  if (session) {
    const after = readPosition()
    if (after) {
      const moved = feet ? Math.hypot(after[0] - feet[0], after[1] - feet[1], after[2] - feet[2]) : 0
      trace('shot.after', { at: after.map((v) => v.toFixed(1)).join(','), moved_cm: moved * 100 })
      console.error('shot.mjs: the body stood at ' + after.map((v) => v.toFixed(2)).join(', ') + ' after the picture')
      if (moved > 0.5) console.error('shot.mjs: warning: the body moved ' + moved.toFixed(2) + ' m during the picture, so it may show another view than was aimed at')
    }
  }
  console.log('saved', out)
} catch (error) {
  // While the world loads, the page is too busy drawing to answer: the screenshot times out. That is not a failure of this tool, and
  // bin/sdlca-look asks again, so it gets a status of its own (3) and one plain line, not a stack trace.
  if (error && error.message === 'placement failed') {
    // said above, in the one line that matters
  } else if (error && error.name === 'TimeoutError') {
    console.error('shot.mjs: the page did not answer in time; it is busy drawing')
    process.exitCode = 3
  } else {
    // Anything else (the page crashed, was closed, or the browser went away): one plain line and a line in the trace, so that the cause is
    // known without a stack trace, and a status of its own (7). Only the first line of the message is kept, cut short.
    const first = String((error && error.message) || error).split('\n')[0].slice(0, 120)
    trace('shot.error', { name: (error && error.name) || 'Error', msg: first })
    console.error('shot.mjs: the screenshot failed (' + ((error && error.name) || 'Error') + '): ' + first)
    process.exitCode = 7
  }
} finally {
  await browser.close() // lets go of the page; the body stays in the world until `spawn client leave`
}
