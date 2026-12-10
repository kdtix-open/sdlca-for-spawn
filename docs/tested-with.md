# Tested with: the Guildwork and A Few Screws Loose mods

This page says what the kit has been run against for real, and the exact setup that was used, so that you can compare your own. The kit's automated tests use stand-ins for Spawn. The real runs below (on Spawn 6, see the next section) were done by the project's maintainer in one world, and everything on this page marks what was seen working and what was not. The kit is unofficial: Spawn did not review this page, and neither mod is Spawn's.

## Which Spawn version

Everything on this page was run against **Spawn 6**. Spawn 7 has been released since, and the kit has **not** been tested with it. Treat a result on Spawn 7 as unknown until it is re-run: the client's output formats, the world's agent docs and the card/pin behavior are the parts most likely to differ. The kit reads Spawn's own client output (`where`, `players`, `join`), so a changed format shows up first as a look that cannot read the body's position. If you try it on Spawn 7, tell us what you see.

## The test bed

- **The world:** `@lanthief/game-1`, a world of the maintainer's called The First Den, with an agent account `@@sdlca_spawn` linked to its owner.
- **Two mods, not published yet:** *Guildwork* (a Guild job board with cards, a Try Walk where a person proves finished work, card files, spot pins and a queue bell) and *A Few Screws Loose* (the den's twin robot, which plays short skits when the agent's cards move). The world's builder wrote both with the maintainer. They are named here only as the use case the kit is tested against. When they are published, their pages will be linked here. The kit does not need them and ships none of their code, art or text.
- **What the mods gave the kit:** a real card loop to train an agent on (Posted, On the Anvil, Awaiting Proof, Blocked), card files the agent can write without a live-script tool (`guild-cards/<n>.json`, read back by the board within seconds), a notes file and a spot file per card, and a bell that sends the agent one chat line and a queue file. Several of the kit's commands exist because of what this world needed: `sdlca-card`, `--spot` for `sdlca-look`, the resident eye, and `sdlca-trace`.

## What was run for real, and when

Dates are 2026-11-19 to 2026-11-29. "Seen" means the maintainer or the world's builder saw it in the running game.

| What | Result |
| --- | --- |
| Chat to agent to a pushed change in the world's git (a bench, a vase move, name plates on a box) | Worked many times. Seen in the running game. |
| `/spawn` and `/leave`: the agent's body stays in the world for a time (the resident eye) | Worked. A look then attaches to the resident body in a fraction of a second. |
| `sdlca-look` with `--at` and `--face` (stand at world metres, aim at a point), and `--spot` from a Try Walk pin file, including a crosshair pin | Worked. The body stood within about 0.4 m of the asked spot, or exactly; the aim reached the asked yaw within 3 degrees in most runs. See the limits below. |
| `sdlca-card` (`doing`, `step-done`, `try`, `blocked`) moving real cards | Reported working by the maintainer on 2026-11-29. Card #53 (move a vase to a shelf) was the first run with the finished tool. |
| The board's queue bell and `guild-cards/queue-<agent>.md` | Worked on 2026-11-30: the bell said one card was waiting, the agent started the card and moved it to `try` with no second prompt. The kit's side (read the file, work top-down, one card at a time) is in the prompt. |
| Asking to join a world you do not own (`crew/ask`), run by the agent from a card through `sdlca-api` | Worked on 2026-11-30: Spawn answered `status:requested` and the creator then had to approve. The first try used the world id and failed to be the right number; the app id (the number on the world line after `app`) is the one the door takes. |
| Body skits from card pushes (A Few Screws Loose) | Seen by the maintainer. |
| `sdlca-trace` timing of a turn | A card-fix ask took 858.8 s with four cold looks, and 244.8 s with the resident eye (71% less). See [Observability](observability.md). |
| Block, unblock, then look from a pin and report (card #64 in the test bed) | Worked on 2026-11-30 (local time): the agent posted `doing`, pushed `blocked` for lack of a notes file and a pin, was pinged again after the owner set the pin and used the board's unblock button, looked from the pin's spot, pushed `try` and listed what it saw, could not tell and did not look at. |
| The agent's allow list kept in a file (`--settings`) | Worked: with `--setting-sources user --settings <file>`, a command in the file's `permissions.allow` ran and one that was not in it was refused with "This command requires approval". See [Keep the allow list in a file](configuration.md#keep-the-allow-list-in-a-file). |
| `/spawn near me` (the body stands 1.5 m from the owner) | Worked on 2026-12-01: the log said it joined for 14400 seconds and stood about 1.5 m from the owner. A plain `/spawn` had left the body about 110 m away at the world's arrival point. |
| `sdlca-look --steps` on a real Try Walk plate, run by hand | Worked: open with `Shift+/`, sort, close, with pictures that matched the report. The plate is drawn inside a frame of the page, which the first version did not search. |
| The same steps run by the agent (card #73, a test card), then its picture on the card | Worked on 2026-12-01 on the third try, after the fixes the first two showed. He wrote the step file, opened the plate, found `tw-root` and `tw-card-73`, pressed `✎ Needs work` by its exact text (the plain words matched five controls, and the tool refused to guess), took the picture, uploaded it with `sdlca-asset` and pushed `try` with it in `media`. The plate showed a note box ("what's not right?") and nothing was sent. Not checked: whether the card turned red again. Earlier tries stopped at a toggle key that shut an open plate (since fixed with `press-to-show`), a latch that read a card's title as a risky word (names are judged by name now), and the client dropping the eye (below). |
| Optional extensions (Tripo, Customuse, Playwright MCP, Context7) | Validated and enabled for the account. A real model generation, a Customuse call and a Playwright page through the agent were not run when this page was written. |
| A song from Suno into a world's assets (card #935, Hollow Manor) | Worked for real on 2026-12-10 on the second run. The agent called Suno's `audio-download` (it returns a signed link that expires in about an hour, not a file), fetched it with `curl` into `/tmp` (HTTP 200, 462,267 bytes), ran `sdlca-asset` on the mp3, got `/cdn/value.<sha256>.mp3` from Spawn's documented asset door, and put it in the card's `media`. The first run stopped because `curl` was not allowed yet. Each run used one of the owner's Suno download credits (the link is not kept). Not run: playing it in the world (the world's builder places it) and a narrower fetch rule than `Bash(curl *)`. |
| `sdlca-asset` (upload a finished model, or a look's picture) | A model upload was tested against a stand-in Spawn only. A picture upload worked for real on 2026-12-01: the agent uploaded a look's PNG from `/tmp`, got a `/cdn/` link and put it in a card's `media`. |

## The setup that was used

The machine: Ubuntu 26.04 under WSL2 on Windows, with the kit's units as systemd user services (`loginctl enable-linger` on). After a Windows reboot WSL does not start by itself, so the listeners stay down until something starts it; `sdlca-doctor` prints the Windows-side fix.

The agent's account settings (`accounts/<account>/env`), with placeholders for the parts that are yours. The values below are the ones that were run:

```bash
OWNER=<owner>
SPAWN_USERNAME=<agent username>
SPAWN_TOKEN_FILE=/home/<you>/.sdlca/spawn/accounts/<account>/token
SDLCA_CREDENTIALS_FILE=/home/<you>/.sdlca/spawn/accounts/<account>/credentials.env
SDLCA_MCP_FILE=/home/<you>/.sdlca/spawn/accounts/<account>/mcp.json
PATH=/home/<you>/.nvm/versions/node/<version>/bin:$PATH   # so the service finds node, npx and the tripo CLI
SDLCA_AGENT_CMD='claude -p --setting-sources user --permission-mode acceptEdits \
  --mcp-config $SDLCA_MCP_FILE --strict-mcp-config --allowedTools \
  "Read(//tmp/*.png)" "Glob" "Grep" "Bash(git *)" "Bash(spawn *)" \
  "Bash($SDLCA_CODE_DIR/bin/sdlca-say *)" "Bash($SDLCA_CODE_DIR/bin/sdlca-api *)" \
  "Bash($SDLCA_CODE_DIR/bin/sdlca-look *)" "Bash($SDLCA_CODE_DIR/bin/sdlca-card *)" \
  "Bash($SDLCA_CODE_DIR/bin/sdlca-ext run <account> tripo -- tripo *)" \
  "mcp__customuse" "mcp__playwright" "mcp__context7"'
```

(In the real file the `SDLCA_AGENT_CMD` value is one line.) Notes on it:

- `--setting-sources user` keeps a world's own hooks and MCP servers from running. Quote every rule that has a space or a bracket, because the handler runs the command with `bash -c`.
- The agent is not given `cat`, `sed`, heredocs or `env`. It writes files with Claude Code's Edit and Write tools. That keeps it from reading account files, and it means shell refusals show up in its "Handler notes".
- `Bash(git *)` and `Bash(spawn *)` are wide. They are what this test bed ran; read the [security model](security-model.md) before you copy them.
- Also suggested, not part of the list above: `"Bash($SDLCA_CODE_DIR/bin/sdlca-asset *)"` for model uploads, `"Bash(node --check *)"` for a syntax check, and `"Agent"` for the optional builder, looker and card-keeper fan-out trial (it adds model calls, so measure it with `sdlca-trace --compare` first).
- Four extensions were enabled for the account with `sdlca-ext enable` and checked with `sdlca-ext check`; see [Optional tools](optional-tools.md). They are the maintainer's own folders under `~/.sdlca/spawn/extensions/`, not part of the kit.

Look settings that worked, found by running them (set them in the account's `env` if you want them as defaults):

- Software renderer, 1280 by 720: `SDLCA_LOOK_RENDER=cpu SDLCA_LOOK_WIDTH=1280 SDLCA_LOOK_HEIGHT=720`, with a first wait of 60 seconds and `SDLCA_LOOK_TIMEOUT=420`. A look takes 90 to 110 seconds.
- The graphics card at 1920 by 1080 (`SDLCA_LOOK_RENDER=gpu`) made no picture in 6.5 minutes on this machine. Do not use it here.

The world's side, in the world's git (the mods write these; the kit only reads them): `guild-cards/<n>.json`, `<n>.notes.md`, `<n>.spot.json` and `queue-<agent>.md`, and a short `docs/agents.md` that tells the agent the order of a card (doing first, then try).

## What did not work, or only partly

- **Pictures from the software renderer are low detail.** The page draws at a low internal scale and enlarges it, so edges are blocky and small text is hard to read. A bigger frame helps a little. The agent is told to report what it saw, what it could not tell and what it did not look at.
- **A look can face the wrong way.** Aiming is done with mouse moves under the pointer lock, and the page is only so wide, so a turn of more than about 170 degrees is made from the edge. When the aim is not reached the tool now says so on its error output.
- **Walls missing in some pictures.** In several pictures the den's walls were not drawn and the valley showed through. Whether that is the renderer or the world's generated geometry is not settled.
- **A card can sit On the Anvil.** If the agent cannot look from the spot, it does not move the card on. It now pushes `blocked` after two failed looks. Before the `sdlca-card` tool existed, an agent pushed `try` straight from Posted and the board stamped the card.
- **The client can drop the software-rendered eye.** Its watchdog gives the page 2 seconds per frame; when a frame takes longer it ends the session (`eye lost: the CPU eye's page stopped presenting`, code 11) and the resident body is gone, whatever time `/spawn` asked for. It happened twice on the maintainer's machine at 1280 by 720 while the page ran at about 0 frames per second with a plate open, and the next test at the same size ran without it, so it is intermittent. A smaller frame (960 by 540) should make it rarer but has not been tried; an automatic rejoin is not built.
- **A mistyped handle is not a mention.** A card assigned to a name with a typo sends a ping that never reaches the agent; the kit only wakes on the agent's exact handle.

## Keeping this page honest

When you run the kit against a mod or a world of your own, tell us what worked and what did not through the [feedback channels](community/feedback-and-ideas.md). Do not post tokens, join codes or other credentials.

Unofficial community project, not affiliated with Spawn. Licensed under Apache-2.0.
