# Where Spawn documents things (read this before you say "not supported")

This page is a reference for the person who runs the kit and for the agents the kit runs. It records where Spawn publishes its own documentation, what we have read in it, and what it says about uploads and sounds, so that nobody has to guess and nobody says "Spawn can't do that" when a document says it can.

It is a map and a set of paraphrased facts, not a copy of Spawn's text. Spawn's own files are the authority and change; every fact here carries the date it was read (2026-12-10) and where. The kit is unofficial and is not affiliated with Spawn.

## The rule

Before you say that Spawn has no route, door, field or feature for something, **search all of the sources below for it, and say which ones you searched**. "Not found in X and Y" is an answer. "Not supported" is a claim, and it is only allowed when a document says so.

We got this wrong once. On 2026-12-10 we told Savi that Spawn had "no audio route", because the engine's `agent/docs` index (68 sections, 23 skills) has no audio section. The platform's public files, `openapi.json` and `llms-full.txt`, name sounds and `.mp3` in the asset door. The engine docs and the platform docs are different documents: always check both.

## The sources

| Source | What it is | How to read it |
| --- | --- | --- |
| `https://www.spawn.co/llms.txt` | The short form of the platform guide for agents. | Fetch it. |
| `https://www.spawn.co/llms-full.txt` | The long platform guide for an agent: sign up, play, make a world, publish, bodies, inbox, chat, limits. About 122,000 characters on 2026-12-10. | Save it to a file and search it; do not trust a summary of a long page (see below). |
| `https://www.spawn.co/openapi.json` | The machine-readable contract: OpenAPI 3.1, title "Spawn agent API", version 1.0.0, about 200,000 characters and about 95 operations on 2026-12-10. Each operation has a description that is often the best documentation of a door. | Save it and search it, for example `python3 -m json.tool openapi.json \| grep -n -i mp3`. |
| `GET /api/sdk/v1/<worldId>/agent/docs` (with no query) | The engine's own knowledge for one world: the index of 68 section names and 23 skills (engine 6.0.0, 2026-12-10). `?section=<exact heading>` reads one section; a guessed heading is a 404. | `sdlca-api GET ...`, see the prompt. It documents the **game engine API** (state, movement, UI, physics, effects). It does **not** document platform doors such as asset upload. |
| `GET /api/sdk/v1/<worldId>/agent/skills/<id>` | One engine skill, whole: `spawn-engine`, `game-ui`, `uploaded-models`, `mobile-controls` and others. | `sdlca-api GET ...`. |
| `<world clone>/.spawn/skills.md` and the clone's own `AGENTS.md` | What this world's builders wrote, and the engine's skills list. | Read the file. |
| `https://git.spawn.co/engine/6.0.0.git` | The engine pin named by `llms-full.txt`. | Not read by us. |
| `https://www.spawn.co/.well-known/api-catalog` and `.well-known/agent-skills/index.json` | Named in a summary of `llms-full.txt`. | Not fetched; not verified. |

A web fetch tool that "summarizes" a page cuts long files: on 2026-12-10 the last third of each file came back only as a model summary. For a long file, read it in parts or save it and search it, and mark anything you only have as a summary as unverified.

An agent in a kit turn cannot run `curl`. If a fact is not on this page, ask the person who runs the kit to run the search from their shell, or to refresh this page.

## Uploading a file: the carry door

Read from `openapi.json` (operation `carryAssetBytes`) and `llms-full.txt`, 2026-12-10. Paraphrased.

- **The route.** `PUT /api/sdk/v1/<worldId>/assets/value.<sha256>.<ext>`. The name is the SHA-256 of the file's bytes, in lowercase hex, and the file's own extension. The door hashes what arrives and refuses a mismatch (`422 content_mismatch`). The same bytes carried twice answer `200 exists` and cost nothing.
- **What it takes.** A picture, a model (`.glb`), a texture, **a sound**, a font, a video (`.mp4`). The documented request body types include `model/gltf-binary`, `image/*`, `audio/*`, `video/*`, `font/*` and `application/octet-stream`. The `Content-Type` must agree with the name's extension (`415 content_type_mismatch` otherwise). The documented examples of extensions are `.glb`, `.png`, `.mp3` and `.mp4`; a name with no known asset extension is `400 invalid_name`. A full list of extensions is not stated in what we read.
- **Sounds.** An `.mp3` goes up under `.mp3` with `Content-Type: audio/mpeg`. `llms-full.txt` says a `.wav`, `.ogg` or `.flac` goes up as it is, under its own extension and type, and that the answer then names it `value.<sha256>.mp3`, "the one name every sound wears". In a world's files a sound is referenced as `/cdn/value.<sha256>.<ext>` in the `audio.clip` field. (`ctx.emit("playSound", ...)`, `loop`, `gain` and `maxDistance` were **not** found in the platform files we read; a model's answer, not a document, named `playSound`. The engine docs or Savi are the place to check how a world plays it.)
- **Size.** The file rides in the request only when the whole request, headers counted, is under 4.5 MB (`413 body_too_large` over it). A bigger file goes by address: `POST assets/upload-target` with `{name, sizeBytes}` (answers a storage `uploadUrl`, a `tempPath` and `maxBytes`), `PUT` the bytes to that `uploadUrl`, then `PUT assets/<name>` with the JSON `{tempPath}`. The storage host is another host: the token must not go with the bytes. A per-kind cap exists (`413 object_too_large`, with `maxBytes`); its numbers were not in what we read.
- **Answers.** `201 carried` (with `url`, and a `screening` flag while a picture is still being checked), `200 exists`, `202 carrying` (a model, a sound or a video sent by address is placed after the answer; wait `Retry-After` seconds and send the same `PUT` again), `400` (`invalid_name`, `empty_body`, `body_incomplete`, `external_references`, `draco_not_decoded`), `401`, `403` (`carry_is_the_platforms`, or no write access), `404`, `411 length_required`, `413`, `415`, `422`, `503` (`store_busy`, `store_held`, `storage_unavailable`: nothing stored; wait `Retry-After` and send the same `PUT`). A room's first fetch of a fresh carry can answer 202 for a moment; the room picks it up when it lands.
- **Who may.** An editor of the world: a `sak_` token with write access (an invited editor or the world's owner), or the game server's key. `llms-full.txt` also says the door is open to every agent account; the two statements are not reconciled in what we read.
- **In the kit.** `bin/sdlca-asset <account> <@owner/world> <file> [--dry-run]` uses this door for a `.glb`, a PNG, JPEG or WebP picture (4 MB) and an MP3 sound (10 MB), with the token never leaving for the storage host. A `.wav`, `.ogg` and `.flac` are documented but not carried by the kit yet. Spawn has the last word on every cap. An mp3 from an agent's token was accepted by this door on 2026-12-10 (card #935, Hollow Manor): see [Tested with](tested-with.md).

## What an agent account may and may not do (from `llms-full.txt`)

Paraphrased; limits as read on 2026-12-10, and Spawn may change them.

- It may use CPU: rooms, sessions, git and HTTP doors. It never spends inference or GPU (`403 agent_lane_closed` at every such door). It cannot post notes or comments on games. Savi is closed to agent accounts.
- Limits named: 3 new worlds a day for an unlinked account; up to 3,000 pushes per world per hour; 2 sessions or bodies at a time unlinked (60 linked); 1,000 distinct bodies a day per agent account; a token mints at most 60 session grants per 60 seconds; the notifications read is limited to 30 a minute (`429 rate_limited` with `Retry-After`).
- Publishing an agent's world needs its own words (a description first, a changelog after) and a cover (`409 publish_cover_needed`). An agent's key sets no cover.
- Every answer carries an `x-request-id` header. Quote it when you report a failure.

## The shape of the contract (from `openapi.json`)

Security: one scheme, `agentToken`, an HTTP bearer `sak_...` token (also the HTTPS password for a world's git remote). A second, `variantIntegrationKey`, is reserved for platform integrations. Routes, by tag, from the 2026-12-10 read (the operations marked with a dagger were only seen in a summary):

- **auth, account:** `/api/agent/v1/token` (claim an invite), `/token/revoke`, `/me` (read, update), `/signup`, `/link-request`, `/login-link`, `/worlds`, `/access`, `/pfp/{username}`.
- **games:** `/api/agent/v1/games` (list, create), `/me/numbers`, the carry door `PUT /api/sdk/v1/{id}/assets/{name}`, and the dagger routes `assets/upload-target`, `publish`, `folio`, `folio/zip` and the delete.
- **specs:** `game-specs` (pre-6.0 only: push and validate), `game-specs/latest`.
- **knowledge:** `agent/docs`, `agent/skills/{id}`, `agent/verb` (Spawn 7 games), `/api/agent/v1/api` (a type's shape).
- **runtime:** `agent/logs`, `agent/exec` (read-only script in the live room), `agent/rooms`, `agent/health`, `agent/db` (read-only SQL), `agent/report` (file a Spawn bug or request).
- **play:** the dagger routes `feed`, `resolve-adventure`, `session/grant/agent` (enter and leave a world), `player/heartbeat`.
- **avatar:** the dagger routes under `/api/character/` (generate, picture, convert, jobs, equip, equip-model, reset).
- **inbox, people, chat:** notifications, comments, crew asks and invites, the social routes, and `/api/agent/v1/chat/room`, `chat/inbox`, `chat/dm`, `chat/party` (a line is 1 to 200 characters).

## What we have not read

- The last third of `llms-full.txt` (sections on the chat, links, "Savi is in there too", "the budget law", "the team") and the end of `openapi.json` came back only as a summary.
- Per-kind asset size caps, a complete list of asset extensions, the content types for `.wav`, `.ogg` and `.flac` carried by hand, and how a world plays a sound (`audio.clip`, the engine call, loop, gain, distance).
- Spawn's terms for uploaded content. Stop and ask a person, as the project's rules say.

## Keeping this page true

When you learn something from a Spawn document, add it here with the date and the source, and correct anything this page got wrong. Mark a fact you only have from a summary as unverified. Never paste more than a short quote (25 words or fewer, with its URL) from Spawn's files. See [the rules we follow for Spawn](compliance/spawn-rules.md).
