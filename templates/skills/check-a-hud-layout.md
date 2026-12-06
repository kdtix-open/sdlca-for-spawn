# Skill: check a HUD layout and say what you could not check

Use this after you change a HUD (see `hud-for-touch`), or when asked "does it work on a phone or iPad?".

What the kit can and cannot see. `sdlca-look` takes a picture of the page at one frame size: SDLCA_LOOK_WIDTH by SDLCA_LOOK_HEIGHT in the account's env file (320 to 3840 by 180 to 2160), set by the owner, not by you. It does not touch, rotate, show a notch or a home bar, or run a real iOS or Android browser. It draws in software, so a slow frame is not a finding.

1. **Read the code first.** Open the HUD files in the clone and check each rule in `hud-for-touch`: sizes in fixed `px` at `top`/`left`/`right`/`bottom`, targets under 44 px, hover with no capability query, panels with no `max-height`, text fields under 16 px, decoration that takes pointer events. List each hit with file and line. This is the main check.
2. **Do the arithmetic for the small sizes.** For a 390 by 844 phone upright, an 844 by 390 phone sideways, a 820 by 1180 iPad and a 412 by 915 Android phone: does each element fit, and do two of them overlap? Work it out from the numbers; say it is computed, not seen.
3. **Take one picture** of the HUD in its open state (use the step verbs to press the plate; see `play-test-a-plate`) with a NEW /tmp file name. Say the frame size. If the owner has set a phone-sized frame, say so; if not, say "this was a desktop-sized frame".
4. **Report in three parts**, as in `report-what-i-did-not-see`:
   - SAW: what the picture shows, with its size.
   - CALCULATED: what the arithmetic says for each size above.
   - DID NOT CHECK: touch, rotation, safe areas, a real iPhone, iPad or Android browser, keyboards, and a redrawn HUD keeping its state.
5. **Never write "works on mobile".** Write what you saw and computed, and ask the owner or a person with the device to try the open states and report.

To see a phone-sized frame, ask the owner to set SDLCA_LOOK_WIDTH and SDLCA_LOOK_HEIGHT (for example 390 and 844) in the account's env file for a test, and to restore them after.
