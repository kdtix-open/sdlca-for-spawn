# Looking at a world: day zero and day n+1

This page is for someone who runs the SDLCA agent kit and wants the agent to see a Spawn world, not only read its files. It tells two stories about `sdlca-look`, the command that takes a screenshot. The first is day zero, the day you run your first look. The second is day n+1, every day after: aiming the camera, keeping the agent's body in the world, reading a slow look, and putting a finished model in a world.

The reference text is the header of each command (run `bin/sdlca-look --help`, `bin/sdlca-asset --help`, `bin/sdlca-trace --help`). Settings are in [Configuration](configuration.md). The fixes for each error message are in [Operations](operations.md#a-look-does-not-work). Most of what is described here was run on a real machine on 2026-11-22. The tests use a stand-in Spawn client and browser, so they cover the checks, the time limits and the cleanup, not the picture itself (see [the testing guide](contributing/testing.md#not-covered-yet)).

A face for the agent is not built yet (planned).

## Before day zero

- The listener works and the agent has answered a message (see [Getting started](getting-started.md)).
- The world is one the account serves: it is listed for the account in `worlds.json`.
- The agent's command allows `sdlca-look`. The read-only with sight example in `templates/account.env.example` does.
- Know what it costs. While a look runs, the agent's body is in the world and every player in the room can see it. The picture goes to your model provider when the agent reads it. [What allowing sdlca-look means](security-model.md#what-allowing-sdlca-look-means) lists the rest.

## Day zero: the first look

### 1. Check

```bash
bin/sdlca-look --check alice
```

It joins nothing and uses no network. It says `ok` or `MISSING` with a fix for each thing a look needs, and exits 1 when something is missing. Fix each `MISSING` line and run it again.

### 2. One look, by hand

```bash
bin/sdlca-look alice @alice/game-1 /tmp/look-test-1.png 8
```

`alice` is your account, `@alice/game-1` is a world it serves, and the picture must be a new `.png` under `/tmp`. The tool never replaces a file, so use a new name for every look. It prints `saved <path>` and then the body leaves. The software renderer draws nothing until the world has loaded, so expect a minute or more the first time; the look waits and tries again.

### 3. Read the picture yourself

Open it. Trust what the agent says about a look only after you have seen one. The first picture of a world shows the world's own arrival view, which may point away from what you care about.

### 4. Keep the body in the world

In the world's chat, as the owner, send the agent a message that is exactly `/spawn`. The kit does it itself: no agent turn and no model. The body joins the world the message came from and stays for `SDLCA_PRESENCE_TTL` seconds (3600 by default). `/spawn ttl 600` sets 600 seconds (10 to 14400), and `/leave` ends it. Later looks attach to this body and no longer wait for the world to load.

A plain `/spawn` puts the body at the world's arrival point, which can be a hundred metres from the den, so you will not see it. **`/spawn near me`** joins and then stands the body 1.5 m from you: the kit reads your position from the client's own list of the players in the room (`spawn client players`), asks the client to stand the body's feet there, and reads the position back. It also takes a time (`/spawn ttl 600 near me`) and a request (`/spawn near me then look at the lamp`). If it cannot find you in the list, or finds two players with your name, it leaves the body at the arrival point and says why in the handler log (`PRESENCE near me: ...`); if a wall or the world's own script keeps moving the body, it tries the other three sides first. Tested against a stand-in client; the first real run is the maintainer's.

## Day n+1

### Aim and place

- `--yaw <degrees> --pitch <degrees>` turns the camera. Yaw 0 faces -z, positive pitch looks up. Treat the aim as close, not exact. When the camera ends more than 6 degrees from the asked yaw or pitch (the six aiming rounds ran out, or the mouse reached the edge of the page), the tool still takes the picture but prints `WARNING the aim was NOT reached` with the wanted and reached angles on standard error. Do not describe such a picture as what stood in the asked direction; say the aim was missed, and look again from another spot.
- `--at <x,y,z> --face <x,y,z>` stands the body's feet at a world position and turns the camera toward a world point. The eye is 1.6 m above the feet.
- `--spot <card.json>` takes both points from a Try Walk spot in a card file.
- `--stand-off <metres>` moves the stand point back from the face point, for a picture of a wall.

After the picture the tool says on standard error where the body really stood. The details, with measured numbers, are in [Operations](operations.md#looking-from-a-place).

### The resident eye

`/spawn` joins with a software-rendered page and records it in `accounts/<account>/eye.json`. A look attaches to it when it is the same world, not about to end, and made with the same render and size. Otherwise the look says so and joins cold. The cost is a page that keeps running for as long as the body stays. See [Observability](observability.md#the-resident-eye) and [the security model](security-model.md#the-resident-eye). `SDLCA_LOOK_RESIDENT=0` ignores the eye, and `SDLCA_PRESENCE_RENDER=none` makes `/spawn` join without a page.

### Sharper pictures

The client draws 640 x 360 unless told otherwise. Set `SDLCA_LOOK_WIDTH` and `SDLCA_LOOK_HEIGHT` together (for example 1280 and 720) and raise `SDLCA_LOOK_TIMEOUT`. Then send `/leave` and `/spawn` so the eye is made again at that size.

For one look at another size, add `--size <width>x<height>` to the command, for example `--size 390x844` (a phone held upright), `844x390` (sideways), `820x1180` (an iPad) or `412x915` (an Android phone). It wins over the env file for that look only. The resident body was joined at the env size, so a look at another size joins cold, once, and says so; it takes longer. `--size` cannot be combined with `--steps`, because a step run plays on the resident body's page. It changes the frame size and nothing else: no touch, no rotation and no device safe area.

### World guides

`SDLCA_WORLD_GUIDES` names files in the world's clone that go into the agent's prompt, for rules the world's builders wrote for agents. They are untrusted text: see [the security model](security-model.md#world-guides-are-untrusted-text) and the limits in [Configuration](configuration.md).

### A slow look

When a turn was slow, read where it spent its time:

```bash
bin/sdlca-trace alice --last 5
```

Run the same ask before and after a change and use `bin/sdlca-trace alice --compare` to see the difference. [Observability](observability.md) has the root-cause routine.

### Putting a finished model in a world

```bash
bin/sdlca-asset alice @alice/game-1 model.glb --dry-run
bin/sdlca-asset alice @alice/game-1 model.glb
```

The dry run only reads from Spawn and says what it would do. The real run uploads one finished `.glb` through Spawn's documented asset door and prints a `/cdn/` address that a scene points at. Know these before you allow it:

- The agent must be an editor of the world, and the world must be one the account serves.
- The file is public by its hash address (anyone who knows it can fetch it), and Spawn screens it. Upload only a model you have looked at and may upload.
- Uploading the same bytes again answers `exists` and changes nothing.
- An agent may run it for its own account only. It never changes a body: `sdlca-body` stays closed to agents.
- To let the agent run it, add `"Bash($SDLCA_CODE_DIR/bin/sdlca-asset *)"` to `SDLCA_AGENT_CMD`.

### Proofing a plate like a player

This is the short version. The full guide, with every verb, examples and troubleshooting, is [Step scripts](step-scripts.md), and four ready step files are in `templates/steps/`.

A HUD plate is plain HTML over the 3D view, opened with a key and used with clicks. `sdlca-look <account> <@owner/world> /tmp/<name>.png --steps <file>` plays a short script on the resident body's page the way a player would, and reports what happened with pictures. It needs the resident body (send `/spawn` first), never joins cold, and does not combine with `--at`, `--spot` or the aim options. The step file is one step per line, and `#` starts a comment:

```
# open Try Walk, find the prover row, sort, close it again
press Shift+/
wait 1
expect-text Try Walk
expect-name tw-prover-row
shot
click-text oldest
expect-text oldest
shot
press Shift+/
expect-gone Try Walk
```

- **The verbs, and nothing else:** `press <key>`, `press-to-show <key> <text>`, `press-to-hide <key> <text>`, `free-cursor`, `wait <seconds>`, `click-text <label>`, `expect-text <label>`, `expect-gone <label>`, `expect-name <name>` and `shot`. A key is one key such as `Shift+/`, `P`, `Escape` or `F2`; only Shift and Alt may be combined with it. There is no step that types text, so nothing can be written into a chat box.
- **A toggle key depends on what the last run left behind.** `Shift+/` opens Try Walk when it is shut and shuts it when it is open, so a script that starts with `press Shift+/` fails the second time. `press-to-show Shift+/ walk again` presses the key only if the text `walk again` is not on screen, then checks that it is; `press-to-hide` is the reverse. Start a proof with `press-to-show`.
- **It waits for the page to settle first.** The software-rendered page draws slowly while the world loads, and the client ends a page that finishes no frame in 2 seconds (`eye lost`). Before the first step the runner waits until frames come quickly (three in a row under 0.7 s), for at most 90 seconds, and the first report line says whether it did. If it says the page was still slow, a picture may fail. Run steps a minute or two after `/spawn`.
- **Pictures** are `<name>-<step number>.png` (for `/tmp/p.png`, step 5 is `/tmp/p-5.png`), each a new file under the same rules as a look. The report prints one line per step, and the exit status is 6 when a step failed. A failed `expect-` is a result: the run goes on. A failed `press`, `click-text` or `shot` stops the run, because what follows would be about a page that did not do what the step said.
- **A click needs a free cursor.** Under the pointer lock a click is the game's click, so a click step lets go of the lock first (`free-cursor` does it alone). Esc is Spawn's own key and releases the lock in a real browser, but this tool uses the lock call directly.
- **The plate is in a frame, and the tool searches every frame.** Spawn draws its HUD plates inside a frame of the page, not in the top document, so a lookup in the top document alone finds no buttons and no text. The steps search every frame a player can see (a closed plate's frame is hidden and shows nothing). Keys go to the page as a whole.
- **`click-text` finds one visible control** whose text, title, aria-label or `data-sdlca` name is the label (an exact match first). Two controls that match are an error, and the step must say which. A world's builders can add stable `data-sdlca` names to the controls a proof uses, so a renamed label does not break it.
- **To press one control among several, name it exactly.** `click-text <label>` takes a `data-sdlca` name (an exact match, such as `click-text tw-card-73`) or a visible text. Several controls that hold the words are an error ("5 visible controls match"), but an exact full text beats partial ones, so `click-text ✎ Needs work`, with its icon, picks that button alone. A control the world named is judged by its name for the latch (`SDLCA_PLAY_NAMED=name`, the default), so a safe row that carries a risky word in its own text, such as a card titled "assign the bench", can be pressed; a name that holds a never-list word is still refused.
- **The click latch is the owner's switch.** By default (`SDLCA_PLAY_CLICKS=guarded`) the tool will not click a control that says Good, Needs work, swap, add or remove prover, assign, reopen, send or pin here: those seal or send back a card, pay someone or post in someone's name. It checks the label before it opens anything, and again against the control it really found. The three settings are in [the account env table](configuration.md#environment-variables) and only the account's env file can set them: a value placed in front of the command is dropped. `any` turns the latch off, `none` forbids every click, and `SDLCA_PLAY_ALLOW_CLICK='good,needs work'` (quoted: the env file is shell) takes words off the list for one account (for a test card). The tool cannot tell which card is open, so the setting lifts the latch for every card: set it only while you test. `sdlca-doctor` shows the mode.
- **Tested** against a small local page with its plate in an iframe, in a real Chromium (`bun tests/browser/run.mjs`, by hand, not in CI), against stand-ins in the shell tests, and on a real Try Walk plate in the maintainer's den (open, sort, close, and pictures of each). A step file that the agent writes under `/tmp` needs `"Edit(//tmp/*.steps)"` in its allow list: Claude Code matches file permissions only with `Edit(path)` rules, which cover the Write tool too, and a `Write(...)` rule is reported as not matched (found on the first real run, when the agent's writes under `/tmp` were denied).

## What is not built yet

A face for the agent (a small picture, which Spawn's API lets an agent set) is planned. See the [roadmap](community/roadmap.md).

Unofficial community project, not affiliated with Spawn. Licensed under Apache-2.0.
