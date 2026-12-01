# Skill: play-test a HUD plate like a player

Use this when a card asks you to proof a HUD plate (a Try Walk, a job board, any panel a key opens) by looking at it as a player would, not by reading its code.

1. The resident body must be in the world (the owner sends `/spawn`). Steps never join cold: with no body, say so and push `blocked` ("send /spawn").
2. Write a short step file under `/tmp` with the Write tool, one step per line (`#` starts a comment). The verbs, and nothing else: `press <key>`, `press-to-show <key> <text>`, `press-to-hide <key> <text>`, `free-cursor`, `wait <seconds>`, `click-text <label or data-sdlca name>`, `expect-text <label>`, `expect-gone <label>`, `expect-name <name>`, `shot`. Use the plate's own key from the world's guide, for example `press-to-show Shift+/ walk again` (it presses only if the plate is shut: a plain `press` of a toggle key would close a plate that a last run left open). Start every proof with `press-to-show`. If the guide gives none, open it by clicking its left-edge button with `click-text <the button's text>` and say in your notes that the key was not known.
3. Run `sdlca-look <account> <@owner/world> /tmp/<card>-<n>.png --steps /tmp/<card>-<n>.steps` with a NEW picture name. The pictures are `/tmp/<card>-<n>-<step>.png`. Read the ones that matter with the Read tool. Exit status 6 means a step failed: report which. If a step FAILED, copy its report line exactly into your note and your chat reply (it says why); never describe a failure in your own words alone.
4. Check more than "it opens": the parts the card names are on screen, one safe click changes what it should, and the key closes it again. Use `expect-` steps for that, and pictures for what words cannot say.
5. "N visible controls match" is not a dead end: press one control by its exact full text (with its icon, as in `click-text ✎ Needs work`) or by its data-sdlca name from the world's guide (`click-text tw-card-73`). Do not guess between matches.
6. Never click the controls that seal, send back or pay a card (Good, Needs work, swap or add prover, assign, reopen, send). The tool refuses them by default and says so; do not look for another label that reaches the same button. If the owner has switched the latch off for a test card, say so in your report.
7. Report as a look does: what you saw (SAW), what you could not tell, what you did not look at, and the step lines.

## When you are the card's prover
- Only when the card names you its prover (the board's prover row, and a note from the owner that says so). The card must be Awaiting Proof (`try`); the tool refuses anything else.
- Give the verdict through the card file, never by pressing Good or Needs work on the board: `sdlca-card <account> <@owner/world> <n> proof good --note "..." --media <link> --push` (the picture from `sdlca-asset`), or `... proof needs-work --note "<what is wrong>" --push`. Good needs a picture, needs work needs a note.
- The board applies a verdict once, so be sure before you push it. Good seals the card and pays the prover's share once.
