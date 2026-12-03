# Step scripts: proofing a HUD plate like a player

A HUD plate is a panel that a key opens in a world, with buttons you click, such as a Try Walk or a job board. A **step script** is a short text file that plays on your agent's body the way a player would: press a key, click a control, check what is on screen, take a picture. `sdlca-look --steps` runs it and prints one line per step. This page is the whole guide. For a quick start, read [Run one](#run-one) and the [examples](#examples).

The kit is an unofficial community project and is not affiliated with Spawn. Step scripts are tested against a small local page in a real browser and on one real world; see [Tested with](tested-with.md).

## What it is for, and what it is not for

Use it to check **what a player sees and does**: the plate opens with its key, the parts it should show are there, one safe click changes what it should, the key closes it again, and a picture shows the result. It is how an agent proofs a card about a plate "visually, like a player", and not by reading code.

It is not a way to drive the whole game. It has no typing, no scrolling, no dragging and no walking. A step can only press one of a short list of keys and click a control on the page. Walking the body to a place is `sdlca-look --at`, and a picture from a spot is `--spot` ([Looking at a world](looking-at-a-world.md)).

## Before you run one

1. **The body must already be in the world.** Steps play on the resident body and never join cold. Send `@@<agent> /spawn near me` in the world's chat, as the owner. The body then stands next to you, and a one-hour default keeps it there (`/spawn ttl 14400 near me` for four hours). Without it the tool says so and stops.
2. **Give the page a minute.** The software-rendered page draws slowly while the world loads, and Spawn's client ends a page that finishes no frame in 2 seconds. The runner waits for quick frames before its first step (at most 90 seconds) and its first report line says whether the page settled.
3. **The agent needs three allow rules** in its permissions, if it runs the script itself (see [Keep the allow list in a file](configuration.md#keep-the-allow-list-in-a-file)): `Bash(<kit>/bin/sdlca-look *)`, `Read(//tmp/*.png)` to read the pictures, and `Edit(//tmp/*.steps)` to write the step file. The rule must be `Edit(...)`: Claude Code does not match a `Write(...)` rule for files. A step file can also live in the world's clone, which needs no extra rule.
4. **Know the plate's key and names.** They belong to the world. A world's builders put them in its guide (`SDLCA_WORLD_GUIDES`), for example the key for Try Walk and a `data-sdlca` name for each safe control. The examples here use one world's names (`Shift+/`, `walk again`, `tw-card-67`) as stand-ins: take yours from your world's guide.

## Run one

```bash
bin/sdlca-look <account> <@owner/world> /tmp/<name>.png --steps /tmp/<name>.steps
```

- `<name>.png` must be a **new** `.png` under `/tmp` (the same rule as any look). It is a name to build on: the pictures are `/tmp/<name>-<step number>.png`, one for each `shot` step, each a new file. Nothing is written at the plain name.
- `--steps` does not combine with `--at`, `--face`, `--spot`, `--yaw`, `--pitch` or `--stand-off`: the body plays where it stands.
- The time limit is `SDLCA_LOOK_TIMEOUT` (default 240 seconds), and it covers the wait for the page and every step. Give a Bash tool call a timeout longer than that.

The output is a report, then the pictures:

```
the page was drawing quickly after 2 s
step 1 press-to-show Shift+/ walk again: ok (visible after the key)
step 2 click-text tw-card-67: ok
step 3 expect-name tw-prover-row: ok (visible)
step 4 shot: ok
step 5 press-to-hide Shift+/ walk again: ok (gone after the key)
saved /tmp/c67-4.png
```

The exit status is **0** when every step passed and **6** when any step failed. The pictures that were taken are kept either way. If a step failed, the report line says why. Copy that line exactly into your notes: it is the evidence.

## The step file

One step per line. A line that starts with `#` is a comment, and blank lines are ignored. The file must be a plain file of at most 16 KB, with at most 20 steps. Waits add up to at most 30 seconds. A label is at most 80 characters, with no control characters. The whole file is checked before anything opens: a mistake stops the run with the line number, and nothing has touched the world.

## The verbs

There are ten, and no others.

### `press <key>`

Press one key, then wait 0.3 seconds. The key is one key, such as `Shift+/`, `P`, `Escape`, `F2`, `]`, `Slash` or `ArrowUp`. Only **Shift** and **Alt** may be combined with it (`Shift+3`, `Alt+P`). Anything else, such as `Control+w`, is refused before the run.

```
press ]
```

A failed press stops the run. A **toggle** key (one that opens a plate when it is shut and shuts it when it is open) is risky with a plain `press`, because the result depends on what the last run left behind. Prefer `press-to-show`.

### `press-to-show <key> <text>`

Make a plate visible. It checks whether `<text>` is on screen. If it is, it presses nothing. If it is not, it presses the key, waits 0.5 seconds, and checks again. The step fails if the text is still not visible.

```
press-to-show Shift+/ walk again
```

`<text>` is something only the **open** plate shows. A button that stays on screen when the plate is shut (a left-edge button with the plate's name, say) is a bad choice: it would look "already open". The report says `visible after the key` or `already visible, no key pressed`.

### `press-to-hide <key> <text>`

The reverse: it presses the key only if `<text>` is on screen, then checks that it is gone.

```
press-to-hide Shift+/ walk again
```

### `free-cursor`

Let go of the pointer lock, so that the next click reaches the page. A `click-text` does this by itself, so you rarely need it alone. It releases the lock with the page's own call and not with an Esc key press.

```
free-cursor
```

### `wait <seconds>`

Wait 0.1 to 10 seconds. At most 30 seconds in all.

```
wait 1
```

Use a short wait after a click that changes the plate, so the next check sees the change.

### `click-text <label or data-sdlca name>`

Click the one visible control that the label names. Where it looks, and how it decides, is in [Choosing what to click](#choosing-what-to-click). Before it clicks, it frees the cursor, and after it clicks it waits 0.4 seconds.

```
click-text tw-sort-oldest
click-text ✎ Needs work
```

It fails when no visible control matches, when several match and none is exact, or when the [click latch](#the-click-latch) refuses the control. A failed click stops the run.

### `expect-text <label>`

Check that the text is visible somewhere on the page, in any frame a player can see. It ignores case and extra spaces. A failed expect is **a result, not an error**: the run goes on, and the report says `not visible`.

```
expect-text prover
```

### `expect-gone <label>`

The reverse: check that the text is **not** visible.

```
expect-gone walk again
```

### `expect-name <name>`

Check that a visible control has that `data-sdlca` name. The match is exact, and it is stricter than text, so it survives a button being renamed.

```
expect-name tw-prover-row
```

### `shot`

Take a picture of the page now. It is saved as `<name>-<step number>.png`, where the step number counts every step in the file (not only the `shot` steps). A failed picture stops the run.

```
shot
```

### What stops a run

A failed `press`, `press-to-show`, `press-to-hide`, `free-cursor`, `click-text` or `shot` stops the run, because what follows would be about a page that did not do what the step said. A failed `expect-` does not stop it. Steps after a stop are reported as `not run`.

## Choosing what to click

`click-text` looks at every visible **button-like** control in every frame a player can see. Spawn draws its HUD inside a frame of the page, not in the top document, so a tool that looked only at the top document would find no buttons. It reads four things from each control: its visible text, its `title`, its `aria-label` and its `data-sdlca` name.

1. A control whose **whole** text, title, aria-label or name equals your label (ignoring case) wins over a control that only holds the words. So `tw-card-67` picks a control by its name, and `✎ Needs work` (with its icon) picks the button whose full text is that, and not the five other controls whose text merely mentions "needs work".
2. If there is no exact match, a control that holds the label is used, but only if it is the **only** one.
3. Several matches and none exact is an error (`5 visible controls match; say which: the exact full text of one (with its icon), or its data-sdlca name`). It does not guess. Use the exact full text, or better, a name.

**Names are the stable way.** A `data-sdlca` name is a short label that a world's builders put on a control on purpose, such as `tw-sort-oldest`. A renamed button keeps its name. Builders usually name only the controls that are safe to press and leave the risky ones unnamed.

A control that is hidden, or sits in a closed plate's frame, is not seen by any verb.

## The click latch

Some controls move a card, pay someone or post in someone's name. A script must not press those by accident, so every click goes through a **latch** that **only the account's env file can set**:

| Setting | Meaning |
| --- | --- |
| `SDLCA_PLAY_CLICKS` | `guarded` (the default), `any` (no latch) or `none` (no clicks at all, keys and pictures only) |
| `SDLCA_PLAY_NEVER_CLICK` | A comma-separated list that replaces the built-in never list: good, needs work, swap prover, add prover, remove prover, assign, reopen, send, pin here |
| `SDLCA_PLAY_ALLOW_CLICK` | Words to take off the never list for this account |
| `SDLCA_PLAY_NAMED` | `name` (the default): a control with a `data-sdlca` name is judged by its name alone. `text`: judge every control by all its text |

- **Quote values that have a space.** The env file is read as shell, so `SDLCA_PLAY_ALLOW_CLICK=good,needs work` runs `work` as a command and every event fails. Write `SDLCA_PLAY_ALLOW_CLICK='good,needs work'`.
- **The agent cannot change it.** The tool drops any of these settings that arrive in the command's environment, so only the env file counts.
- **It is checked twice:** on your label before anything opens, and again on the control that was really found. A control that the world named is judged by its name, so a safe row with a risky word in its own text (a card titled "assign the bench") can be pressed, and a name that itself holds a risky word (`tw-good-btn`) is still refused.
- **It cannot tell which card is open.** `SDLCA_PLAY_ALLOW_CLICK` lifts the latch for every card on the account. Use it only on a test card, only for the test, and take it out afterward.

`sdlca-doctor <account>` shows the mode.

## Examples

The kit ships four step files in `templates/steps/`. Copy one and change the key, the text and the names to your world's.

### Open a plate, check it, close it

`templates/steps/open-and-close-a-plate.steps`

```
press-to-show Shift+/ walk again
shot
press-to-hide Shift+/ walk again
expect-gone walk again
```

Report:

```
the page was drawing quickly after 2 s
step 1 press-to-show Shift+/ walk again: ok (visible after the key)
step 2 shot: ok
step 3 press-to-hide Shift+/ walk again: ok (gone after the key)
step 4 expect-gone walk again: ok (not visible)
saved /tmp/plate-2.png
```

Run it twice in a row and it passes both times: the first `press-to-show` finds the plate shut and opens it, the second run finds it shut again.

### Select a card and check a part

`templates/steps/select-a-card-and-check-a-part.steps`

```
press-to-show Shift+/ walk again
click-text tw-card-67
wait 1
expect-name tw-prover-row
expect-text prover
shot
press-to-hide Shift+/ walk again
```

This is how an agent proofs "the prover row shows on the details panel": it selects the card by its name, checks the row by name and by text, and takes a picture as evidence. If the row is missing, `expect-name` reports `no visible control has that name` and the run goes on to take the picture, so you can see what is there.

### Press a safe control and compare

`templates/steps/sort-the-list.steps`

```
press-to-show Shift+/ walk again
shot
click-text tw-sort-oldest
wait 1
shot
click-text tw-sort-nearest
wait 1
shot
press-to-hide Shift+/ walk again
```

Three pictures (`-2`, `-5` and `-8`) show the list in three states. Compare them and say what changed.

### Press a guarded control on a test card

`templates/steps/click-through-a-test-card.steps`

```
press-to-show Shift+/ walk again
click-text tw-card-73
wait 1
shot
click-text ✎ Needs work
wait 1
shot
press-to-hide Shift+/ walk again
```

Under the default latch this stops at the second click with `refused by the click latch: the control says "needs work"`. That is the latch working. To run it on a test card, the owner adds `SDLCA_PLAY_ALLOW_CLICK='needs work'` to the account env file for the test and takes it out afterward.

### Patterns

- **Start with `press-to-show`, end with `press-to-hide`.** The next run then starts from a known state.
- **Check before you click.** `expect-name` or `expect-text` right after opening tells you the plate is the right one, so a failure says what was missing and not only that a click failed.
- **One picture per state.** A `shot` after each change makes the report something a person can read.
- **Keep it short.** Twenty steps is the limit, and a long script is a script that is hard to read.

## Reading the report and the pictures

1. Read the report lines first. Copy a failed line exactly.
2. Open the pictures with the Read tool, at their exact `/tmp` paths.
3. Report as a look does: what you saw, what you could not tell, what you did not look at. A picture shows one moment. A passing `expect-` step says the text was there; it does not say the plate looks right.
4. A picture of the page may show other players' names, chat or cards. Treat it as private, and put it on a card only when the card asks for it ([Showing a look's picture on a Guild card](operations.md#showing-a-looks-picture-on-a-guild-card)).

## When something goes wrong

| What you see | Why | What to do |
| --- | --- | --- |
| `--steps needs the resident body ... send /spawn` | No body is in the world, or the client ended it | The owner sends `/spawn near me` and waits a minute |
| `step N ...: FAILED (the page refused the step: ...)` | The page did not accept the step; the line says why | Copy the line; if it says no frame was drawn, see "eye lost" below |
| `the page was still drawing slowly after 90 s` | The world was still loading, or the machine is busy | Wait, and run again; try a smaller frame (`SDLCA_LOOK_WIDTH=960`, `SDLCA_LOOK_HEIGHT=540`, then `/leave` and `/spawn` again) |
| The body is gone and the client said `eye lost: ... finished no frame in 2 s` | The client's watchdog ended the software-rendered page | The owner sends `/spawn near me` again; a smaller frame makes it rarer |
| `N visible controls match; say which` | Several controls hold the words | Use the exact full text (with its icon) or the control's `data-sdlca` name |
| `no visible control has that text, title or name` | The control is not on screen, or is in a closed plate, or the label is wrong | Check with `expect-text`; open the plate first with `press-to-show` |
| `refused by the click latch` | The control says a never-list word | That is the latch. Leave it, or, on a test card, the owner changes the env settings |
| `click-text ... is refused before anything is opened` | The label itself holds a never-list word | Use the control's `data-sdlca` name, or leave it |
| `expect-text` fails right after a key press | The key toggled the plate shut because it was already open, or the key was not delivered | Use `press-to-show`; check the key with the world's guide |
| `every event fails with "command not found"` | An env value with a space is not quoted | Quote it: `SDLCA_PLAY_ALLOW_CLICK='good,needs work'` |
| The agent cannot write its step file under `/tmp` | The allow rule is `Write(...)`, which Claude Code does not match for files | Use `Edit(//tmp/*.steps)` |
| A line number and `is not a step` | A mistyped verb | The ten verbs are listed above |

## What this does not do

- It does not type text, scroll, drag, hold a key, right-click or walk the body.
- It plays only on the resident body's page and only on this machine. It never joins a world by itself.
- It cannot see what is drawn on the 3D canvas, only the page's own controls and text. For the 3D view, take a `shot` and read the picture.
- A key press goes to the page as a whole, and the game may bind it to anything. The latch guards clicks, not keys.
- It has been run on one world's Try Walk plate, by hand and by an agent. A different plate may need its own text and names.

## Related

- [Looking at a world](looking-at-a-world.md): `sdlca-look`, the resident body, aiming and placing.
- [Configuration](configuration.md): every `SDLCA_PLAY_*` setting and the `SDLCA_LOOK_*` ones.
- [Security model](security-model.md#the-click-latch-for-plate-proofs): why the latch is the owner's.
- [The kit's skills](../templates/skills/README.md): `play-test-a-plate` is the skill that teaches an agent all this.
