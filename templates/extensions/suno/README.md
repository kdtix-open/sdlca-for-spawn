# suno

Suno (suno.com) makes songs from ideas, lyrics or audio. It publishes an MCP server, so an agent can write, cover, extend and loop songs in your Suno account. This extension is a starter manifest for that server. It is not made by, or endorsed by, Suno, and nothing here is Suno's text.

## Set up (day zero)

1. Copy this folder: `cp -r <kit>/templates/extensions/suno ~/.sdlca/spawn/extensions/suno`, then `sdlca-ext validate ~/.sdlca/spawn/extensions/suno`.
2. `sdlca-ext enable <account> suno`, then `sdlca-ext mcp-config <account> --write` (it makes `accounts/<account>/mcp.json`; add `--force` to replace one).
3. Sign in once, from your own shell, against that same file: `claude --mcp-config ~/.sdlca/spawn/accounts/<account>/mcp.json`, then type `/mcp`, choose `suno`, and approve it in the browser. Suno's server asks for a browser sign-in, so there is no key to put in `credentials.d/`. Whether an unattended agent turn reuses that sign-in, and for how long, is not verified: test it (below).
4. List the server's real tool names (in the same session, `/mcp` then `suno`), then allow only the ones you want, as `mcp__suno__<tool>` rules in your `SDLCA_AGENT_CMD` next to `--mcp-config <file> --strict-mcp-config`. `sdlca-ext allow <account>` prints the broad rule `mcp__suno`, which allows every tool, including ones that change song visibility, remix permissions, and plan or credit settings. Do not use the broad rule.
5. Test with one short request in chat, for example "make a 20 second lo-fi loop", then read `handler.log` and the Suno library.

## What leaves your machine

What the agent sends to Suno: prompts, lyrics, style words, and any audio you give it (a voice memo, a recording) or ask it to cover or extend. Songs are saved in your Suno library. Anyone who may chat with the agent can ask for songs in your account, so the prompt caps what one request may make. Suno's help center says an uploaded voice must be your own and uploaded audio must be yours to use: do not point the agent at other people's recordings.

## Costs

Creating music uses your Suno credits, on your plan, including Free. Check the balance at suno.com. Suno's help center says Free-plan songs are for personal, non-commercial use, and that songs made and downloaded while on a paid plan (Pro, Premier) carry commercial rights, with conditions: the terms ask that a song be downloaded through an approved channel, remixes are treated separately, and commercial rights are not a guarantee of copyright. Whether a song that an agent makes through the MCP server counts as downloaded is not verified: check Suno's terms and your plan's download rules before you distribute one, and keep your own record of what was made and when.

## Day n+1

Sign in again with `/mcp` if a turn reports that Suno needs authorization. Update nothing: the server is Suno's, at `https://api.suno.com/mcp`.

## Removing it

`sdlca-ext disable <account> suno`, remove the `mcp__suno` rules and the `--mcp-config` flags, and revoke the connection in your Suno account.
