# HUD skills research

This page records the research behind the kit's two skills for HUDs on phones and tablets, [`hud-for-touch`](../templates/skills/hud-for-touch.md) and [`check-a-hud-layout`](../templates/skills/check-a-hud-layout.md). It was done on 2026-12-06. The skills are our own text under Apache-2.0. Nothing from the sources below was copied; they are listed so that people can read them and so that credit goes where the ideas were first seen.

## What Spawn's HUD is

A world's HUD is HTML that `scripts/ui.js` returns for each player. The page runs the game in one frame and the HUD in a sandboxed frame inside it, on an origin of its own (see the world's `AGENTS.md`). Spawn publishes its own `game-ui`, `mobile-controls` and `pointer-raycasting` skills with the engine, and the kit's skills send the agent to those first.

## What was read

| Source | License | What it covers | What it lacks for Spawn |
| --- | --- | --- | --- |
| [emilkowalski/skills, `mobile-native`](https://github.com/emilkowalski/skills) | MIT | Making a mobile web page feel native: stuck hover, tap flash, viewport height, input zoom, safe areas, long-press, pull-to-refresh | A game canvas, a sandboxed HUD frame, a platform rail |
| [wshobson/agents, `responsive-design`](https://github.com/wshobson/agents) | MIT | A short general responsive-design skill | Touch, games |
| [davila7/claude-code-templates, `mobile-design`](https://github.com/davila7/claude-code-templates) | MIT | Native-app design: thumb zones, platform defaults, React Native and Flutter rules | The browser; it is aimed at native apps |
| [testdino-hq/playwright-skill, mobile and responsive](https://github.com/testdino-hq/playwright-skill) | MIT | Playwright device emulation and breakpoint tests | Our look tool has a frame size only, no touch emulation |
| Community three.js touch-control skills and guides (a mobile three.js skill, `threejs-input`, `three-joystick`, a joystick guide) | Not checked | Virtual joysticks, `touch-action: none`, `pointer-events: none` on decoration, one pointer per finger | The engine already supplies touch controls; we only need to stay out of their way |

Apple's and Google's own agent skills (the Xcode 27 export and `github.com/android/skills`) are for native apps. Neither has a skill for web HUDs or Liquid Glass, so they were read for ideas only.

## What the skills add that the sources do not have

1. A pointer to the engine's own skills first, so ours never contradicts the platform.
2. The limits of our tools, said plainly: a frame size only (`sdlca-look --size`), no touch, no real iOS or Android browser. The checking skill makes the agent report SAW, CALCULATED and DID NOT CHECK instead of "works on mobile".
3. The redraw rule: the HUD is rebuilt from a string and nodes are matched by id, so inputs, scroll boxes and open panels get stable ids.
4. Spawn's own names for safe areas, touch zones and the rail, as Savi gave them on 2026-12-06 (checked against `game-ui` by the agent, not copied from it).

## Open questions

- Do typed text and focus survive a resize or a redraw? Not tested yet; the skill says "stable ids, then check".
- A per-`/spawn` frame size would let an agent look at an open plate at phone size without the owner editing the env file. It is not built.
