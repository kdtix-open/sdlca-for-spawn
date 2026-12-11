# The audit log: what an agent's tools really did

This page is for the person who runs the kit. A builder should not have to remember to ask the agent "tell me what you ran". The audit log records every tool call an agent turn makes, with the secrets and the signed parts of links taken out, so that you can see which extension tools, programs and download hosts the agent really used, and then tighten its permissions from evidence.

It is a **record, not a guard**. It blocks and changes nothing. The guard is the allow list in the agent's settings file; the log tells you what to put in it.

## What it keeps

One line of JSON per event in `~/.sdlca/spawn/accounts/<account>/audit.jsonl` (mode 0600; when it passes `SDLCA_AUDIT_MAX_KB`, default 8192, it moves to `audit.jsonl.1`). Each call writes an `attempt` line before it (so a call that a permission rule refused is still on record) and a `done` line after it.

| Tool | What is kept | What is never kept |
| --- | --- | --- |
| Shell (`Bash`) | The command, with each link cut to `scheme://host/path-shape` (no user name, no query, no fragment, ids and hashes as `<id>`), each header, body, user and cookie argument as `<arg>`, and anything shaped like a token as `<secret>`; the programs it ran; the hosts it named | A signature, a token, a header value, a body |
| An extension (MCP) tool | The server, the tool, and the **names** of its arguments; of the values only the plain switches `mode`, `confirm` and `max_mode` (true or false, or a one-word mode such as `twelve`) | Any other value (a prompt, lyrics, a voice, an id) |
| A file tool (Read, Write, Edit, Glob, Grep) | The path | The content |
| A web tool | The host | The address's query, the question |
| Any tool, after the call | Finished, error or interrupted; how many bytes came back; how long it took | The text of the result |

Also the time, the turn id (the same `SDLCA_TURN_ID` the trace uses), the account and the last two parts of the working folder (`owner/world`). Flags mark `signed_url` (a link had a query), `secret_redacted` and `unparsed` (a command with an unbalanced quote, kept as scrubbed text).

Example, from the Suno test on 2026-12-10, as it would be written: `curl -sS -o /tmp/black-water.mp3 'https://<host>/<path>/<id>.mp3'`, program `curl`, host `<host>`, flag `signed_url`, done, ok, 462,267 bytes.

## Turning it on

The hook runs inside the agent's own settings, which are the owner's. The kit prints the block and you merge it:

```bash
~/sdlca-kit/bin/sdlca-audit settings
```

Add the printed `hooks` block to the settings file that your `SDLCA_AGENT_CMD` loads (for the lanthief account that is `accounts/lanthief/claude-settings.json`). The next turn writes to the log; nothing restarts. `SDLCA_AUDIT=0` in the account env turns it off. The hook always exits 0 and prints nothing, so it cannot fail or steer a tool call.

What was checked: on 2026-12-10 a throwaway settings file with hooks ran under `claude -p --setting-sources user --settings <file>` (Claude Code 2.1.341). Both `PreToolUse` and `PostToolUse` ran, with `tool_name`, `tool_input` and `tool_use_id` (and, after, `tool_response` and `duration_ms`), and the turn's `ACC` and `SDLCA_TURN_ID` reached the hook. Not checked: an MCP tool's `tool_response` shape (the log keeps only its size and an error flag), and whether a refused call writes a `done` line (it should not, which is how a refusal shows up).

## Reading it

```bash
~/sdlca-kit/bin/sdlca-audit report lanthief --since 24     # tools, extension tools, programs, hosts, calls with no result
~/sdlca-kit/bin/sdlca-audit suggest lanthief --since 168   # candidate allow rules for exactly what was used
~/sdlca-kit/bin/sdlca-audit report lanthief --json         # the same numbers for a script
```

`suggest` prints, and edits nothing:
- one `mcp__<server>__<tool>` rule for each extension tool that was used (a narrower allow list than `mcp__<server>`);
- a `Bash(<program> *)` rule for each program, with the broad ones marked (`curl`, `python3`, `git`, `bash`, `node` and others can run other programs or reach any host);
- for `curl` and `wget`, a rule limited to each host that was used (`Bash(curl * https://<host>/*)`) in place of the broad rule;
- the calls that were attempted and have no result: a call that a permission rule refused is listed here, so you can see what the agent wanted and decide, rather than guess.

## What it cost

```bash
~/sdlca-kit/bin/sdlca-audit cost lanthief --since 720     # about the last month; the extension is suno unless you name another
```

It adds up the extension calls that finished and prices them from `templates/extensions/<name>/costs.json` (known prices, dated, subject to change): song credits, downloads, the share of the plan's monthly allowance, and what it would cost at list price if you had to buy it (inside the plan you pay nothing extra). It is an **estimate**: a retried call can count twice, Max Mode costs more than the table says, a stem download is counted though Suno does not charge a second download for it, and calls the table has no price for (covers, extends, edits) are listed as unpriced, never guessed. The real balance is Suno's `account-usage`, which the agent quotes on the card.

`report`, `suggest` and `cost` are for you, not for an agent turn: they refuse when `SDLCA_TURN_ACCOUNT` is set.

## A way to work with it

1. Turn the hook on, with a rule as broad as the test needs.
2. Run the cards. Read `report` after each one.
3. Replace the broad rules by the ones `suggest` offers, and run again. A call that now shows up under "no result" is something the agent needs and the new rules lack, or something it should not do.
4. Teach the agent skills from the tool names and hosts that really occurred, instead of from what we guess.

## Limits you should know

- **An agent that may write any file may write this one.** If your agent's rules allow `Write` or `Edit` with no path, it can edit `audit.jsonl` and its own settings file. Limit those rules to the clone and `/tmp` (for example `Write(//tmp/**)` and the clone's folder) before you rely on the log.
- **Commands with an unbalanced quote** are kept as scrubbed text only, flagged `unparsed`.
- **It cannot see inside a program.** `python3 -c '...'` is one call; what the program does on the network is not in the log. That is one more reason to keep `python3`, `node` and `bash` off the allow list.
- **Scrubbing is a pattern.** It removes links' queries, headers, bodies and things shaped like `sak_`, `sbk_`, `xoxb-`, `xapp-`, `sk-`, `Bearer ...` and `NAME=value` with a secret-like name. A secret in another shape, written into a plain command word, would stay. Treat the file as private (it is mode 0600, inside `~/.sdlca`).
- It does not record a chat line, a result's text or a file's content.

## Related

[Observability](observability.md) (the trace: where a turn spent its time), [Extensions](extensions.md) and [Optional tools](optional-tools.md), [Where Spawn documents things](spawn-docs-map.md), [Security model](security-model.md).
