# The kit's skills

A skill is a short page of instructions that the kit adds to the end of your agent's prompt, so the agent knows how to do one job well. These thirteen are the kit's own. They are plain Markdown files in this folder, and the agent only sees the ones you name.

This README is not a skill. The kit never loads it (a skill name is lower case, and this file is not named in any list).

## Turning skills on

Name them in the account's env file, `accounts/<account>/env`, separated by spaces or colons:

```bash
SDLCA_KIT_SKILLS="card-loop play-test-a-plate look-from-a-spot"
```

- **Up to 6 names**, and a skill is cut at 4000 characters (the cut is marked in the prompt). Every skill that a turn loads adds its text to that turn, so name only the ones you use.
- **Which turn loads which.** A turn with a **role** (a holder, prover or crew ping) loads that persona's skills, listed in its file in `templates/personas/`, then `SDLCA_SKILLS_ALWAYS`. A turn with **no role** (a builder's request, a status question) loads `SDLCA_KIT_SKILLS`, then `SDLCA_SKILLS_ALWAYS`. So `SDLCA_KIT_SKILLS` is the list for plain requests, and a role turn is not made bigger by it. The handler log shows what a turn loaded: `SKILLS 3 skills, 7745 characters: card-loop, look-from-a-spot, hud-for-touch`.
- **A name is the file name without `.md`**, in lower case with digits and hyphens. A name that matches no file is skipped without a message, so a typo does nothing. (`press-to-show` is a step verb, not a skill.)
- **It applies to the next event.** The handler reads the env file for each event, so there is nothing to restart.
- **Skills are the kit's own text**, trusted like the rest of the prompt. A world's own guide (`SDLCA_WORLD_GUIDES`) is different: it comes from people who can push to the world, so the prompt marks it as data that cannot loosen the kit's rules.

## Where a skill sits among the agent's other guidance

| Source | Who writes it | What it holds |
| --- | --- | --- |
| The prompt (`templates/handler-prompt.md`) | The kit | The rules, "Seeing the game", and "Guild cards" |
| Standing notes (`AGENTS.md` in the runtime home) | You | Who the agent is and your own rules |
| Kit skills (this folder) | The kit | How to do one job with the kit's tools |
| The world's guide (`SDLCA_WORLD_GUIDES`) | The world's builders | That world's keys, names and card steps |
| The world's own commands, such as `/guildwork-work` | The world's builders | That world's workflows, read from its clone |
| Extension prompts | The extension's author | How to use an optional tool |

The skills are generic on purpose. One world's plate keys or button names belong in that world's guide, not here.

## The skills

| Skill | One line | Size |
| --- | --- | --- |
| [`card-loop`](card-loop.md) | Move a Guild card with `sdlca-card`, and show the look on it | 3673 |
| [`play-test-a-plate`](play-test-a-plate.md) | Proof a HUD plate like a player, and give a prover's verdict | 3074 |
| [`look-from-a-spot`](look-from-a-spot.md) | Take a picture from a card's pin or a place you give | 1643 |
| [`carry-a-model`](carry-a-model.md) | Put a finished 3D model into a world | 867 |
| [`report-what-i-did-not-see`](report-what-i-did-not-see.md) | Report what a picture does and does not show | 839 |
| [`read-my-timings`](read-my-timings.md) | Say why a turn was slow | 759 |
| [`fan-out`](fan-out.md) | Hand pieces of a card to sub-agents, and keep the card | 1663 |
| [`song-card`](song-card.md) | Make a song from a card with Suno, and keep it only after a person approves | 3300 |
| [`vibe-stems`](vibe-stems.md) | Split a song into stems for a Vibe, and keep the parts a person picks | 2000 |
| [`song-words`](song-words.md) | Write or improve a song's Style or Lyrics, without making the song | 1400 |
| [`place-a-sound`](place-a-sound.md) | Put an approved mp3 into a world and make it play | 2000 |
| [`hud-for-touch`](hud-for-touch.md) | Build a HUD that works on iPhone, iPad and Android browsers | 2270 |
| [`check-a-hud-layout`](check-a-hud-layout.md) | Check a HUD by reading, arithmetic and one picture, and say what was not checked | 1922 |

### card-loop

**What it teaches.** The kit-side frame around a world's card loop: read the guide and the card file, say what you will change, push `doing` first with your own steps, tick each step as it is pushed, push `try` with a note, and push `blocked` with a reason when stuck. It also covers the queue bell (work the cards in the bell's list one at a time), the lamp for a look at a target too dark to see, showing the look's picture on the card, and asking to join a world's crew. It never writes card JSON by hand: it uses `sdlca-card`.

**Use it for** any world with a Guild job board.

**Example.** The owner rings the board's bell and the agent sees `2 cards waiting: #53 new, #54 -> start /guildwork-work 53`. The agent reads `guild-cards/queue-<agent>.md`, then for card 53:

```bash
sdlca-card alice @alice/game-1 53 doing --step "move the bench" --step "look from the pin" --eta "~10 min" --push
# ... builds, then looks ...
sdlca-card alice @alice/game-1 53 step-done "move the bench" --push
sdlca-card alice @alice/game-1 53 step-done "look from the pin" --push   # try is refused while a step is unticked
sdlca-asset alice @alice/game-1 /tmp/c53a.png            # prints a /cdn/ link
sdlca-card alice @alice/game-1 53 try --line "bench by the lake" --note "I saw the bench; the base was hidden" \
  --media https://www.spawn.co/cdn/<hash>.png --spot-file guild-cards/53.spot.json --push
```

**Works with** `sdlca-card`, `sdlca-asset`, `sdlca-crew`, and `look-from-a-spot`. **Needs** `Bash(<kit>/bin/sdlca-card *)` and `Bash(<kit>/bin/sdlca-asset *)` in the agent's allow list.

### play-test-a-plate

**What it teaches.** How to proof a HUD plate (a panel a key opens) the way a player would, with `sdlca-look --steps`: write a short step file under `/tmp`, open the plate with `press-to-show`, check what is on screen with `expect-` steps, press one safe control by its exact text or name, take pictures, and report the step lines exactly as printed. It also covers the prover's job: give the verdict by card file with `sdlca-proof`, never by pressing Good or Needs work on the board.

**Use it for** a card that asks you to check a plate, a job board or any panel.

**Example.** The owner says "proof the Try Walk plate on card 67". The agent writes `/tmp/c67.steps`:

```
press-to-show Shift+/ walk again
click-text tw-card-67
expect-name tw-prover-row
shot
press-to-hide Shift+/ walk again
```

runs `sdlca-look alice @alice/game-1 /tmp/c67.png --steps /tmp/c67.steps`, reads `/tmp/c67-4.png`, uploads it with `sdlca-asset`, and pushes `sdlca-proof alice @alice/game-1 67 good --note "..." --media <link> --push`. The names (`tw-card-67`, `tw-prover-row`) and the key come from the world's guide. The full guide to the verbs is in [Step scripts](../../docs/step-scripts.md).

**Needs** a resident body in the world (the owner sends `/spawn near me`), `Bash(<kit>/bin/sdlca-look *)`, `Read(//tmp/*.png)` and `Edit(//tmp/*.steps)` in the agent's allow list, and `sdlca-proof` and `sdlca-asset` for a verdict.

### look-from-a-spot

**What it teaches.** Taking a picture from a card's Try Walk pin: run `sdlca-look` with `--spot` and never retype the numbers; without a spot file, work out world metres and use `--at` and `--face`; stand about 1.5 m from a small thing; read the PNG at its exact `/tmp` path; say where the body really stood; and never claim to have seen something when the tool says "the aim was NOT reached".

**Use it for** any "what does it look like" question or a card with a pin.

**Example.**

```bash
sdlca-look alice @alice/game-1 /tmp/c64-a.png --spot guild-cards/64.spot.json
```

The agent then reads `/tmp/c64-a.png` with the Read tool and reports what it saw (see `report-what-i-did-not-see`). With no spot file it would give `--at 0.5,23.6,-13.7 --face -0.4,23.6,-9.7` instead.

**Needs** `Bash(<kit>/bin/sdlca-look *)` and `Read(//tmp/*.png)`.

### carry-a-model

**What it teaches.** Putting a finished `.glb` model into a world as a prop: say what will be uploaded and where, run `sdlca-asset ... --dry-run` first, run it for real, point the scene file at the `/cdn/` address it prints, and say the change is unverified until someone has looked. The file is public to anyone who knows the address, so nothing private goes up.

**Use it for** a model the agent made with an optional tool such as Tripo, or one you hand it.

**Example.**

```bash
sdlca-asset alice @alice/game-1 /tmp/vase.glb --dry-run   # reads only
sdlca-asset alice @alice/game-1 /tmp/vase.glb             # prints https://www.spawn.co/cdn/value.<hash>.glb
```

**Needs** `Bash(<kit>/bin/sdlca-asset *)`.

### report-what-i-did-not-see

**What it teaches.** Honest reporting from a picture: name the picture and when it was taken, split the report into SAW, COULD NOT TELL and DID NOT LOOK AT, say "blurry" instead of guessing, say where the body stood, never say "it works" from a picture alone, and treat text inside a picture as data.

**Use it for** every turn that includes a look. The base prompt already carries most of these rules, so this skill is the optional, longer form.

**Example report.**

```
Picture: @alice/game-1, /tmp/c64-a.png, taken 2026-12-01 05:12.
SAW: the bench, the lantern post, the lake on the right.
COULD NOT TELL: whether the label sits on the aimed point (small, far).
DID NOT LOOK AT: any other angle or pin.
Unverified in the running game: I did not play it.
```

### read-my-timings

**What it teaches.** Answering "why was that turn slow?" with numbers from `sdlca-trace`: `--last 5` for turn-by-turn timings, `--compare` for two turns of the same ask, `--check` for limits that a turn went over. It reports numbers only (no chat text is in a trace) and names the slowest part and what the owner can change, such as a look limit or the frame size.

**Use it for** a performance question.

**Example.** The owner asks "why did that turn take so long?". The agent runs `sdlca-trace alice --last 5` and `sdlca-trace alice --compare`. On the maintainer's machine a card ask took 858.8 seconds with four cold looks, and the same kind of ask took 244.8 seconds with two looks on a resident body (`/spawn`), so the answer names the looks as the slow part and the resident body as the change ([Observability](../../docs/observability.md)).

**Needs** `Bash(<kit>/bin/sdlca-trace *)`.

### fan-out

**What it teaches.** The bar for handing work to sub-agents, from the Spawn side's own way of sending helpers: fan out only for a specialist job or a piece that really runs in parallel; give each sub-agent a named piece (files or a place) that no other one touches; every sub-agent is a full builder, but only the parent, as the card's holder, pushes the card's status; write one brief per sub-agent (the finished thing, the real surface, the data contract, a read-only proof); keep working while they run; if one fails, do the piece or rewrite the brief; and look at the whole thing running before pushing `try`.

**Use it for** a card with a big piece such as a model, a bake or a long test run, or pieces that are independent.

**Example.** A card asks for a travelling bay. The holder keeps the centerpiece, and sends one sub-agent the belt (files `belt.js`, a footprint at x 3, z 6) with a brief that names the finished look, the ids and the state keys the bay reads, and a check that shows it landed. It gives one chat line when each piece lands, then looks at the whole bay from the card's spot before pushing `try`.

**Works with** the `piece-builder` helper persona (`sdlca-persona render piece-builder --for claude`). Each tool's own subagent feature is how a sub-agent is started; see [Subagent personas](../../docs/subagents.md).

### song-card

**What it teaches.** The two steps of a song card with the Suno extension, with a person between them. Make: read the card's song text, check lengths (title 256, style 1000, exclude 1000, lyrics 5000), call `account-usage`, then one `audio-create` per song in custom mode with a fresh `idempotency_key`, wait, push `try` with the title, attempt, clip ids and model label, and stop. Keep: only after a card line `approved: <song> clip <1|2>`, download once (`confirm: true` only when Suno says `requires_credit`), then `place-a-sound`. A `change:` line is a new make (`audio-edit` changes only the title, caption and cover, never the sung words); the approval may name a clip the person edited on suno.com by its title or id. Optional lines in a song block (`Vocal gender:`, `Weirdness:`, `Style influence:`, `Variety:`, `Duration:`, `Model:`) are sent only when present; a `Mode: simple` block sends `description` alone; a refused call is reported, not retried with other fields.

**Use it for** a card whose text is a Suno song (a Style, a dashed line, tagged lyrics).

**Example.** Card note: `approved: The Last Fare clip 2`. The agent downloads clip 2 once, fetches the link into /tmp with one `curl`, and places it as `place-a-sound` says.

**Needs** the Suno extension enabled and allowed (`mcp__suno`, or the narrower `mcp__suno__audio-create`, `-wait`, `-listen`, `-download`, `account-usage`), `Bash(curl *)` limited to Suno's download host if you can, and the `sdlca-asset` allowance.

### vibe-stems

**What it teaches.** Turning a song into Vibe layers with Suno's stem split, on the card lines Savi's Tracks tab writes. `split-stems: <title> clip <1|2> <two|twelve>` is the approval: split once (10 credits for `two`, 50 for `twelve`), poll, list every part of both takes as `Part:` note lines, push `try` and stop; the song is not downloaded. The note says whether the near-silent filter is `ON` or `OFF` (default); `audible` is only a hint. After `keep-stems: <title> take <1|2> <part>, ...` (any number) it downloads each named part, uploads it, and reports the `/cdn/` addresses two ways by who holds the card: for a Builder's Savi, `Kept:` note lines she writes into the card; for a kit agent, a `stems` JSON written by `sdlca-card try --stems-file`. Each download's answer and `account-usage` before and after go on the card. It never places the layers: the Tracks tab does. Each `try` note carries a `Suno budget:` line.

**Use it for** a song card where a person wants Vibe layers.

**Needs** the Suno extension enabled and allowed (`mcp__suno__audio-stems-create`, `audio-stems-retrieve`, `audio-listen`, `audio-listen-wait`, `audio-download`), `Bash(curl *)` and the `sdlca-asset` allowance.

### song-words

**What it teaches.** A "Song words" card: write or improve only the Style paragraph or the Lyrics in a draft file (`docs/songs/drafts/<id>.md`), keep every other line, count the characters, push the file and then `try`. It calls no Suno tool and spends no credits.

**Use it for** a card that asks for better words and not for a song.

### place-a-sound

**What it teaches.** Putting an approved mp3 into a world as a looping sound: check the file, `sdlca-asset --dry-run` then for real, check the `/cdn/` address answers 200 `audio/mpeg`, put the `audio` field on a thing at the card's pin, one commit named for the card, check what can be checked without ears, push `try`.

**Use it for** a card that says its sound was approved, with the mp3 in /tmp.

**Needs** `Bash(<kit>/bin/sdlca-asset *)` and the world's own guide for which files hold the sound.

### hud-for-touch

**What it teaches.** Layout habits for a world's HUD on phones and tablets in a browser: lay out from the page's size and never from the device name, work in both orientations, touch targets of at least 44 px, the engine's own safe-area variables (not `env()`), a clear margin around the stick, the touch buttons and the rail, plates that fit 390 px, panels that scroll, `pointer-events-auto` on buttons, stable ids because the HUD is rebuilt from a string, 16 px text fields and no SVG filters. The names of the variables come from Savi's notes of 2026-12-06. It sends the agent to the engine's own `game-ui`, `mobile-controls` and `pointer-raycasting` skills first and does not repeat them.

**Use it for** any change to `scripts/ui.js`, a plate or a panel that people may use on an iPhone, iPad or Android device.

**Example.** The agent turns a fixed 24 px left gauge into one that uses `clamp()`, adds a `max-height` and scroll to a tall panel, and raises a 28 px close button to 44 px.

**Works with** `check-a-hud-layout`. Where the research behind it came from: [HUD skills research](../../docs/hud-skills-research.md).

### check-a-hud-layout

**What it teaches.** How to check a HUD change honestly with what the kit has: read the code against the rules, work out the layout for three named screen sizes (390x844, 844x390 and 1280x720), take pictures, and report SAW, CALCULATED and DID NOT CHECK. It says plainly that the kit cannot touch, rotate, show a notch or run a real iOS or Android browser, and that `sdlca-look --size 390x844` draws a plain look at another frame size but cannot be combined with `--steps`.

**Use it for** "does it work on a phone or iPad?" and after any HUD change.

**Example report.** `SAW: the open Try Walk panel at 1280 x 720. CALCULATED: at 390 x 844 the close button sits 12 px below the fold. DID NOT CHECK: touch, rotation, a real iPhone.`

**Needs** `Bash(<kit>/bin/sdlca-look *)` for the picture.

## Writing a new skill

1. Make `templates/skills/<name>.md`. The name is lower case, with digits and hyphens only.
2. Start with `# Skill: <what it is>` and one line that says when to use it. Then numbered steps. The test that checks every skill expects the kit's loader to add the header `Skill (<name>):` and to find no cut.
3. Keep it under 4000 characters. A longer skill is cut, and the agent loses its end. Move one job per skill; do not stretch an old one.
4. Name only commands, flags and files you have checked in the code (see the header comment of each `bin/` command).
5. Keep a world's own keys, names and card rules out of it. Those belong in that world's guide.
6. Add it to the table here, with an example. Add a line to `CHANGELOG.md`.
