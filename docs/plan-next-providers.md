# Plan: the next providers (planned)

Saved 2026-12-02 so that we can come back to it. **Nothing on this page is built.** It records what the maintainer decided on 2026-12-02 about running more than one agent tool behind the one Spawn identity, what the live test of the merged personas found first, the design, the order to build it in, and the prompt to hand to each tool's own agent.

The kit has been tested with Claude only. Grok, Kimi, Cursor, OpenCode, Codex and Copilot are planned. [Subagent personas](subagents.md) has what each tool's own documentation says about subagents. The kit is an unofficial community project and is not affiliated with Spawn.

## Decisions (maintainer, 2026-12-02)

1. **One Spawn identity.** The agent stays `@@sdlca_spawn`. The provider is chosen per turn behind it, so players see one agent with one body and one budget, and the persona colors already show which role is working. Separate Spawn accounts per provider are **not** planned. Spawn's rule is "one person, one invitation" and no extra accounts to get around limits ([the rules we follow](compliance/spawn-rules.md), rule 9); we have not asked Spawn whether several named agent accounts for one owner are allowed, so ask Spawn first if that is ever wanted.
2. **A provider is a file, chosen by name.** `SDLCA_PROVIDER=<name>` in the account's `env`, with one file per provider, as described below. The listener does not change.
3. **Four ways to switch:** by hand, by a command, by role, and by an owner chat command with an optional fallback. They are listed under [Switching](#switching).
4. **Test the merged personas first.** Done on 2026-12-02; see the next section.

## What the live test of the personas found

Before moving on, the merged role personas were run through the real Claude command of the maintainer's account, with its own settings, against synthetic pings. Only the read tool was allowed, so nothing could post to the world or change a card.

| Check | Result |
| --- | --- |
| A `[prover]` ping for a real card | The prover persona was chosen (the card's header did not contradict the tag). The agent quoted the prover's first three rules in order. |
| A `[bell]` ping for a card the header names the agent as holder | The holder persona was chosen, and the agent said its first push would be `doing` with its own steps and an estimate. |
| A `[takeover]` ping for a card the header does not name the agent for | The crew persona was chosen: stop, push nothing. |
| A bell for a card whose header names someone else | The crew notice, correctly: "not your card". |
| A native sub-agent file in the project's `.claude/agents/` | **Not offered** under the account's flags (`--setting-sources user`), by design: a world's own agent files stay out. |
| The same persona passed with `--agents <json file>` | **Offered**, and a real delegation worked: the `piece-builder` sub-agent read a file itself and returned what was in it. |

What it means:

- **The role personas work** under the current Claude configuration, at the prompt level.
- **Native sub-agent personas need a small piece of work that is not built:** a renderer that writes Claude's `--agents` JSON, and the handler passing that flag. Until then a persona is a prompt section and skills, not a native sub-agent. This is the first item in the build order below.
- **Not covered by the test:** the guard against a real card header that names the agent as prover (the Spawn side's header lines are built locally and not published yet; the guard is covered by unit tests), a persona's full builder tools inside a sub-agent (the test allowed only the read tool), and any push to a real world.
- **A cost to watch:** the prompt for a turn with a persona was 24,000 to 28,000 characters (a persona's skills plus the account's own, plus the world's guide). That is paid on every turn.
- A by-hand test run does not load the account's credentials file, so a tool that needs a key from it (for example the Customuse MCP server) fails to connect in that test. That is expected, not a defect.

## The design

### Layout

```
accounts/<account>/env                       the common settings, and SDLCA_PROVIDER=claude (the default)
accounts/<account>/providers/claude.env      this provider's settings
accounts/<account>/providers/codex.env       the same four, for Codex
```

After reading the main `env`, the handler reads `providers/<name>.env` for the chosen provider. The name must be lower case letters, digits and hyphens, and the file must be the owner's and mode 0600, like the env file. Both files are shell, so a value with a space or a `$` is quoted (single quotes for the agent command, not backticks).

### What is common, and what is the provider's

| Common: in the main `env` | The provider's: in `providers/<name>.env` |
| --- | --- |
| `OWNER`, `SPAWN_USERNAME`, the Spawn token file | `SDLCA_AGENT_CMD`: the headless command and its flags |
| `SDLCA_WORLD_GUIDES`, `SDLCA_KIT_SKILLS`, `SDLCA_ROLES` | The permissions file (`SDLCA_SETTINGS_FILE` for Claude; each tool has its own form) |
| The look and click-latch settings, timeouts, `PATH` | The MCP config (`SDLCA_MCP_FILE`): each tool wants its own format, so a Claude `mcp.json` is Claude's |
| The kit's skills and personas (the kit's own text) | That tool's credentials (`CLAUDE_CODE_OAUTH_TOKEN` for Claude), in the provider's own `SDLCA_CREDENTIALS_FILE` |

The handler, the skills, the click latch and every `sdlca-*` tool stay provider-neutral. Only the headless command, its permissions, its MCP config and its credentials swap. A neutral list of MCP servers with a converter, like `sdlca-persona`, is the long-term fix for the MCP row. It is a later item.

### Switching

Priority, highest first: the role setting, then the state file, then the env default.

1. **By hand.** Edit `SDLCA_PROVIDER=` in the `env`. It applies on the next event, with no restart, because the handler reads the config for each event.
2. **By a command.** `sdlca-provider use <name>` writes a small state file (`accounts/<account>/provider`), so the kit never rewrites the owner's env. `sdlca-provider list` shows the files, `show` says which is in force and why, and `test <name>` runs the "reply with one word" check by hand. It refuses inside an agent turn, like `sdlca-allow`, so an agent cannot switch its own provider.
3. **By role.** `SDLCA_PROVIDER_<PERSONA>=<name>` (the persona in upper case, hyphens as underscores: `SDLCA_PROVIDER_PROVER=codex`). The role loader picks the persona, and the provider follows. This lets a prover run on one tool and a holder on another under the same identity.
4. **By chat, and by fallback (later).**
   - An owner-only `/provider <name>`, handled by the kit with no agent turn, like `/spawn`. It writes the same state file.
   - A fallback for when a provider hits a usage limit or fails to authenticate: `SDLCA_PROVIDER_FALLBACK=<name>`. This one is risky and is built last: a turn that failed after it already pushed something must not run again on another tool. The plan is that it fires only on failures the owner lists, and only when the trace shows that no tool had run.

### What changes where

- **Listener:** nothing. It wakes the handler.
- **`bin/sdlca-on-chat`** (a careful-list file): read the provider file after the env, apply the role setting, and log one line, `PROVIDER <name>: <why>`, next to the `ROLE` line.
- **`lib/role.py`:** returns the persona, and the handler looks up that persona's provider setting.
- **`bin/sdlca-provider`:** new, with tests.
- **`sdlca-persona`:** gains a `claude-agents` output (the JSON for `--agents`), and the handler passes it. This closes the gap the live test found.
- **Docs and env example:** every new variable goes in `docs/configuration.md` and `templates/account.env.example`.

### Safety

- The provider files and the state file are the owner's, in the account's folder, which the agent is not allowed into. The agent cannot choose a provider.
- A world's own agent files must stay out for every tool, as they do for Claude with `--setting-sources user`. Each provider's bring-up checks that and writes down the flag.
- A switch of provider never widens what the agent may do: its permissions come from its provider file, which the owner wrote.

## The order to build it in

1. **Claude `--agents` output and wiring** (closes the gap the live test found), with tests.
2. **Provider files and the `SDLCA_PROVIDER` switch** in the handler, with Claude as the only provider, so nothing changes for the maintainer until a second provider exists.
3. **`sdlca-provider`** (`use`, `list`, `show`, `test`), then **the per-role setting**.
4. **A second provider, by someone who uses it** (see the hand-off prompt below). Then the others, one at a time.
5. **`/provider` in chat**, and **the fallback**, last.

Each step is its own branch, with tests, the local lint, and the maintainer's go-ahead to merge.

## Hand-off prompt for each tool's own agent

Paste this into the other tool's agent, with the row below filled in. It is for bringing one tool up, not for running the kit against a world.

```
You are <TOOL>, helping bring <TOOL> up as an agent command for the SDLCA agent kit
(unofficial, Apache-2.0) in this clone of kdtix-open/sdlca-for-spawn. Read AGENTS.md first and
follow every rule. Say first: "This is an unofficial community project. It is not affiliated
with Spawn." Never read, print or commit tokens or env files; never touch ~/.sdlca or ~/.spawn;
do not call Spawn or run the kit against any real world. No Signed-off-by; add
"Assisted-by: <TOOL> <model>" to every commit; work on a branch; open a DRAFT pull request;
never push main. Stop and ask a person for anything about licensing, tokens or accounts.

Read docs/subagents.md, docs/plan-next-providers.md, the persona files in templates/personas/,
lib/persona.py, and <DOC URL>. Then verify on THIS machine, by running the tool, and report each
as verified or not:
 1. The exact non-interactive command that takes a prompt on stdin and prints the reply (the
    kit runs its agent with SDLCA_AGENT_CMD, prompt on stdin, with no person present).
 2. How to restrict tools and permissions for that headless run (allow list, sandbox, approvals).
 3. SECURITY: make a temp folder with a probe agent file in the tool's project agent folder, run
    headless there, and say whether the tool loads it, and what flag or setting keeps it out.
    The kit runs agents in clones of worlds that other people can push to.
 4. How subagent files are discovered and invoked in headless mode.
 5. How MCP servers are configured, and how the tool authenticates for unattended runs.
Run bin/sdlca-persona render holder|prover|crew|piece-builder --for <KEY>. Fix lib/persona.py
where the real format differs, with tests. Write the verified facts into the tool's section of
docs/subagents.md and mark what is still untested. Run `CI=true bash scripts/lint.sh` and report
its result plainly, including anything you could not run.
```

| Tool | `<DOC URL>` | `<KEY>` | Check these first |
| --- | --- | --- | --- |
| Codex | https://learn.chatgpt.com/docs/agent-configuration/subagents?surface=cli | `codex` | Agent files are TOML. They cannot set the sandbox, approvals or MCP. Is `codex exec` the headless form? |
| Grok | https://docs.grok.com/build/features/subagents | `grok` | It also reads `.cursor/agents/` and `.claude/agents/`, so test whether those load. |
| Kimi Code | https://www.kimi.com/code/docs/en/kimi-code-cli/customization/agents | `kimi` | `kimi -p --agent`. The tool names are unknown. An `override: true` file can replace the main prompt. |
| Cursor | find Cursor's own documentation for its command-line agent and custom agents | add one | No page was given, so the format is unknown, and `sdlca-persona` has no key for it yet. |
| OpenCode | https://opencode.ai/docs/agents/ | `opencode` | Is `opencode run` the headless form? Does the `permissions` rule syntax work as the page describes? |
| Copilot | https://docs.github.com/en/copilot/reference/custom-agents-configuration | `copilot` | The page does not say where the files live or how the command line invokes them: find that. |

## Open questions

- How Cursor defines subagents, and where Copilot's custom agent files live for the command line.
- What the fallback may safely re-run, and which failures count.
- A neutral MCP server list and its converter.
- A model or effort setting per role (Claude's `--model` and `--effort`, and each tool's equivalent) in the provider file.
- Whether a persona's skills should be trimmed: a turn with a persona is 24,000 to 28,000 characters of prompt.
- Whether separate named Spawn accounts per provider are ever allowed. Ask Spawn before creating any.

## Related

- [Subagent personas](subagents.md): the research on six tools, the persona files and the role loader.
- [Configuration](configuration.md) and [Operations](operations.md): the settings the plan would extend.
- [Roadmap](community/roadmap.md): provider adapters are planned.
