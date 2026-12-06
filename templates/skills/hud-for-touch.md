# Skill: build a HUD that works on phones and tablets

Use this when you write or change a world's HUD (`scripts/ui.js`, plates, panels, gauges) and people may play on an iPhone, iPad or Android phone or tablet in a browser.

First read the world's engine skills `game-ui`, `mobile-controls` and `pointer-raycasting` (in `.spawn/engine/skills/` once the engine is cloned). They say what the platform owns: its rail, its CSS variables and the touch controls. This skill does not repeat them; it adds the layout habits. Where they disagree, they win.

1. **Size, not device.** Lay out from the width and height the page has now, in `min()`, `max()`, `clamp()`, `%` and `vw`/`vh`. Never branch on "phone" or "iPad" or the user agent. A window can resize, rotate or split.
2. **Both orientations.** A phone held sideways is about 360 to 430 px tall. A tall panel needs `max-height: calc(100vh - 24px); overflow: auto; overscroll-behavior: contain`. Never leave a close button below the fold.
3. **Touch targets.** At least 44 by 44 CSS px (Apple), better 48 (Android), with 8 px between targets. Text a person reads: 14 px or more. Fixed 11 px labels are for decoration only.
4. **Keep the corners and the thumbs clear.** The engine's touch controls take part of the screen (`mobile-controls` says which part): keep your HUD out of it. Put always-on items where that skill leaves room, and big panels in the middle only while open. Leave a margin for a notch and a home bar; use `env(safe-area-inset-*)` only after you have checked that it works inside the HUD frame (it can read 0).
5. **Touch and mouse both.** Wrap hover styles in `@media (hover: hover) and (pointer: fine)`. Use `touch-action: manipulation` on buttons so a tap is immediate. Use `pointer-events: none` on decoration and `auto` only on things that take a press, so a HUD layer never eats a touch meant for the game.
6. **Text fields.** 16 px or larger, or iOS zooms the page. Never disable zoom.
7. **A HUD that is redrawn.** The HUD is a string built again for each player. Do not keep state in the elements (what is open, scroll, typed text) unless you have seen it survive a redraw in the world; keep it in the player's state.
8. **Do not fight the platform.** Do not draw over the platform's own controls or move them.

Say what you could not check: you cannot touch, rotate or use a real iPhone or Android browser from here. See `check-a-hud-layout`.
