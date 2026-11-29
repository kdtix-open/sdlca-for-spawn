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

## What is not built yet

A face for the agent (a small picture, which Spawn's API lets an agent set) is planned. See the [roadmap](community/roadmap.md).

Unofficial community project, not affiliated with Spawn. Licensed under Apache-2.0.
