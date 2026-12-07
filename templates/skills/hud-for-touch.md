# Skill: build a HUD that works on phones and tablets

Use this when you write or change a world's HUD (`scripts/ui.js`, plates, panels, gauges) and people may play on an iPhone, iPad or Android phone or tablet in a browser.

First read the engine skills `game-ui`, `mobile-controls` and `pointer-raycasting` (in `.spawn/engine/skills/` once the engine is cloned). They win where they disagree with this page. The names below were given by Savi in the world's notes on 2026-12-06; check them against `game-ui`.

1. **Size, not device.** Lay out from the width and height the page has now, with `min()`, `max()`, `clamp()`, `%` and `vw`/`vh`. Never branch on "phone", "iPad" or the user agent. A window can resize or rotate.
2. **Safe areas: use the engine's variables, not `env()`.** Spawn hands the HUD `var(--spawn-safe-area-top)`, `-right`, `-bottom` and `-left`. Write them with a `0px` fallback, as `var(--spawn-safe-area-top, 0px)`.
3. **Keep out of the platform's parts.** The movement stick owns the bottom left. The touch buttons sit bottom right, as high as `var(--spawn-touch-corner-band-height, 0px)` above the bottom safe area. The right edge, about 50 px wide, is Spawn's rail: never cover it (`--spawn-chrome-reservation-right-top` and `--spawn-chrome-reservation-right-inset` tell a top-right plate where it starts).
4. **Fit a 390 px wide phone.** Plates placed side by side must `flex-wrap`. A panel taller than about 640 px scrolls (`max-height` with `overflow: auto`). A close button never sits below the fold.
5. **Touch targets.** At least 44 by 44 px (48 is better), 8 px apart. Text a person reads: 14 px or more.
6. **Presses.** Put `pointer-events-auto` on every button and `pointer-events: none` on decoration, so a HUD layer never eats a touch meant for the game. Wrap hover styles in `@media (hover: hover) and (pointer: fine)`.
7. **The HUD is rebuilt from a string, but nodes are matched by id.** Give every input, scroll box and open panel a stable id so it keeps its node. Then check: typed text and focus across a resize are not tested yet.
8. **Text fields** are 16 px or larger, or iOS zooms. Never disable zoom.
9. **No SVG filters** in the HUD: they can crash iPhone Safari.

Say what you could not check. See `check-a-hud-layout`.
