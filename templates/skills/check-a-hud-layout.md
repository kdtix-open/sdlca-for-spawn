# Skill: check a HUD layout and say what you could not check

Use this after you change a HUD (see `hud-for-touch`), or when asked "does it work on a phone or iPad?".

What the kit can and cannot see. `sdlca-look` takes a picture at one frame size. It does not touch, rotate, show a notch or a home bar, or run a real iOS or Android browser, and it draws in software, so a slow frame is not a finding. Layout comes from size alone.

1. **Read the code first.** Open the HUD files in the clone and check each rule in `hud-for-touch`: fixed `px` at `top`/`left`/`right`/`bottom`, targets under 44 px, hover with no capability query, panels with no `max-height`, fields under 16 px, buttons without `pointer-events-auto`, inputs and panels without an id, `env(safe-area-inset-*)`, SVG filters. List each hit with file and line. This is the main check.
2. **Do the arithmetic for three sizes:** 390 by 844 (a phone upright), 844 by 390 (sideways) and 1280 by 720. Does each element fit, and do two overlap, or cover the stick, the touch buttons or the rail? Say it is computed, not seen.
3. **Take pictures with a NEW /tmp file name each.** A plain look at another size: `sdlca-look <account> <world> /tmp/hud-390.png --size 390x844` (it joins cold, so it is slower). `--size` cannot be combined with `--steps`, so an open plate at phone size needs the owner to set SDLCA_LOOK_WIDTH and SDLCA_LOOK_HEIGHT in the account's env file and send `/spawn` again; ask, and say what size the picture has.
4. **Report in three parts**, as in `report-what-i-did-not-see`:
   - SAW: what the pictures show, with each size.
   - CALCULATED: what the arithmetic says for each size.
   - DID NOT CHECK: touch, rotation, safe areas, a real iPhone, iPad or Android browser, and typed text or focus across a redraw.
5. **Never write "works on mobile".** Write what you saw and computed, and ask a person with the device to try the open states.
