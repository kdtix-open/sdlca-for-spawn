# suno

Suno (suno.com) makes songs from ideas, lyrics or audio. It publishes an MCP server, so an agent can write, cover, extend and loop songs in your Suno account. This extension is a starter manifest for that server. It is not made by, or endorsed by, Suno, and nothing here is Suno's text.

## Set up (day zero)

1. Copy this folder: `cp -r <kit>/templates/extensions/suno ~/.sdlca/spawn/extensions/suno`, then `sdlca-ext validate ~/.sdlca/spawn/extensions/suno`.
2. `sdlca-ext enable <account> suno`, then `sdlca-ext mcp-config <account> --write` (it makes `accounts/<account>/mcp.json`; add `--force` to replace one).
3. Sign in once, from your own shell, against that same file: `claude --mcp-config ~/.sdlca/spawn/accounts/<account>/mcp.json`, then type `/mcp`, choose `suno`, and approve it in the browser. Suno's server asks for a browser sign-in, so there is no key to put in `credentials.d/`. An unattended agent turn reused that sign-in on 2026-12-10 (see below); how long it lasts is not known.
4. Allow it in the settings file your agent loads (`~/.claude/settings.json`, because the agent runs with `--setting-sources user`): add `"mcp__suno"` to `permissions.allow`, and keep any tool you do not want an agent to use in `permissions.deny`, as `mcp__suno__<tool>` (a deny rule beats an allow rule). The server lists about 60 tools. Some change a song's visibility or remix permissions (`audio-settings`, `audio-edit`), remove clips from playlists, start voices, or start a plan upgrade (`account-upgrade`). The broad rule allows them all unless you deny them, and the prompt's rules are only a soft guard. A narrower list is `account-me`, `account-usage`, `audio-create`, `audio-full-song`, `audio-covers-create`, `audio-extensions-create`, `sounds-create`, `audio-wait`, `audio-retrieve`, `audio-download`, `library-list` and `library-search`, each as `mcp__suno__<tool>`.
5. Test with one short request in chat, for example "make a 20 second lo-fi loop", then read `handler.log` and the Suno library.

## What leaves your machine

What the agent sends to Suno: prompts, lyrics, style words, and any audio you give it (a voice memo, a recording) or ask it to cover or extend. Songs are saved in your Suno library. Anyone who may chat with the agent can ask for songs in your account, so the prompt caps what one request may make. Suno's help center says an uploaded voice must be your own and uploaded audio must be yours to use: do not point the agent at other people's recordings.

## Costs

Creating music uses your Suno credits, on your plan, including Free. Check the balance at suno.com. Suno's help center says Free-plan songs are for personal, non-commercial use, and that songs made and downloaded while on a paid plan (Pro, Premier) carry commercial rights, with conditions: the terms ask that a song be downloaded through an approved channel, remixes are treated separately, and commercial rights are not a guarantee of copyright. Whether a song that an agent makes through the MCP server counts as downloaded is not verified: check Suno's terms and your plan's download rules before you distribute one, and keep your own record of what was made and when.

### What belongs to this extension

`parts.json` in this folder lists it: the skills `song-card`, `song-words` and `vibe-stems`, this folder's files, and the common parts it uses (the audit log and `sdlca-audit cost`, `place-a-sound`, `sdlca-asset`, `sdlca-mcp-help`), which belong to the kit and work for any extension. A test fails if a skill names a Suno tool and is not listed.

### Keeping track of the spend

`costs.json` in this folder holds the prices known on 2026-12-10, from suno.com's own screens and subject to change: the Pro plan ($10 a month, 2,500 song credits, 20 downloads), the packs you can buy ($4 for 500 credits up to $30 for 4,000, and $2.99 for 1 download up to $29.90 for 10), and what each tool is estimated to use (a make about 10 credits, a stem split 10 or 50, a download 1 of the allowance). You pay extra only when you go past the plan's credits or downloads. `sdlca-audit cost <account> --since 720` adds up the calls the audit log saw finish and prints an estimate against the plan; the agent quotes the real balance from `account-usage` in a `Suno budget:` line on the card and asks before a go that would pass what is left. Suno decides the real cost: Max Mode, covers and extends are not priced in the table.

## What it does not do

`audio-download` returns a signed link that expires in about an hour, not a file. To get a song into a Spawn world, the agent must fetch the link into `/tmp` (this needs a rule that allows `curl`, which is broad: narrow it to Suno's download host, or remove it when you are done) and then run `sdlca-asset` on the mp3, which uploads it through Spawn's documented asset door and prints a `/cdn/value.<sha256>.mp3` address. That worked on 2026-12-10 (see `docs/tested-with.md`). Playing it in the world is the world's builder's step. Each download uses one of the plan's small number of download credits, and the link is not kept, so a second try downloads again.

## Day n+1

Sign in again with `/mcp` if a turn reports that Suno needs authorization. Update nothing: the server is Suno's, at `https://api.suno.com/mcp`.

## Removing it

`sdlca-ext disable <account> suno`, remove the `mcp__suno` rules and the `--mcp-config` flags, and revoke the connection in your Suno account.
