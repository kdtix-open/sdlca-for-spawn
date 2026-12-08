# Subagent personas for several agent tools

This page records how six agent tools define subagents, and how the kit could keep one set of **personas** that works with Spawn tasks and with the mods the maintainers use. The kit has been tested with Claude only, and it is planned to grow to Grok, Kimi, Cursor, OpenCode, Codex and Copilot. **What is built:** the kit's neutral persona files (holder, prover, crew and a piece-builder helper), the checker and converter (`sdlca-persona`), a guard in `sdlca-card` that stops a prover from pushing a card's status, and a fan-out skill. **The role loader** is built too (`lib/role.py`): it picks the persona for a turn from the card's notes header and the role tag in the ping, and adds that persona's section and skills to the prompt. **What is not built:** any persona file run on a tool other than Claude. The rest of this page is research and a plan, so that building can start from facts.

The kit is an unofficial community project and is not affiliated with Spawn. Everything about the other tools comes from their own documentation pages, read on 2026-12-02 and summarized in our own words, with a link to each page. **No other tool has been run for this page.** Where a page did not say something, this page says "not on the page" and does not guess.

## Two layers, and why the difference matters

A word is used for two different things, so they are kept apart here.

- **A role is the setup of one agent turn.** The kit decides it: which prompt section, which skills, which allow list and which MCP servers the whole turn gets. A role is chosen before the agent starts, from the event that woke it (for example "you are the prover on card 67"). It is the layer where the kit can enforce least privilege, because the allow list is applied to the whole process. Roles are planned; see [the role plan](#how-to-build-it).
- **A subagent is a helper that the running agent hands part of its work to.** It has its own prompt and often its own tools, and it starts with a clean context. A subagent definition file is the tool's own way to describe one. Subagents are what this page compares.

The two work together: a role starts the turn, and the turn may delegate to subagents. But they are not equal for safety. As the tables below show, several tools let a subagent file narrow its tools, and several have subagents inherit what the parent has. So **a subagent file is a convenience for delegation, and the role's allow list is the portable limit.**

## How each tool defines a subagent

Read on 2026-12-02. Each name is a link to the page.

| | [Claude Code](https://code.claude.com/docs/en/sub-agents) | [Grok](https://docs.grok.com/build/features/subagents) | [Codex](https://learn.chatgpt.com/docs/agent-configuration/subagents?surface=cli) | [OpenCode](https://opencode.ai/docs/agents/) | [Kimi Code](https://www.kimi.com/code/docs/en/kimi-code-cli/customization/agents) | [Copilot](https://docs.github.com/en/copilot/reference/custom-agents-configuration) |
| --- | --- | --- | --- | --- | --- | --- |
| Project folder | `.claude/agents/` | `.grok/agents/` | `.codex/agents/` | `.opencode/agents/` | `.kimi-code/agents/` and `.agents/agents/` | not on the page |
| User folder | `~/.claude/agents/` | `~/.grok/agents/` | `~/.codex/agents/` | `~/.config/opencode/agents/` | `~/.kimi-code/agents/` and `~/.agents/agents/` | not on the page |
| File format | Markdown with YAML frontmatter | Markdown with YAML frontmatter | TOML, one agent per file (from a summary) | Markdown with frontmatter, or JSON config | Markdown with YAML frontmatter | Markdown with YAML frontmatter |
| Required fields | `name`, `description` | none (all optional) | `name`, `description`, `developer_instructions` | none stated (a description is advised) | `description` | `description` |
| Prompt | the body | the body | `developer_instructions` | the body (`system`) | the body (a template) | the body, at most 30,000 characters |
| Limit its tools | `tools`, `disallowedTools`, `permissionMode` | only `readonly` (true or false) | not in the file: inherits the parent's sandbox and approvals | `permissions` rules (allow, ask, deny) | `tools`, `disallowedTools` | `tools` (aliases such as `read`, `edit`, `execute`) |
| MCP servers | `mcpServers` | inherits the parent's | not in the file: set in the parent | not on the page | on a separate page | `mcp-servers` |
| Model | `model` (and `effort`) | `model` | `model`, `model_reasoning_effort` | `model` | not on the page | `model` |
| Skills | `skills` | not on the page | `skills.*` can turn them off | `skill` as a permission action | not on the page | not on the page |
| Chosen how | automatic from `description`; by name; `@agent-<name>`; `--agent <name>` for a whole session | automatic from `description`; `/name`; by mention | asked for directly, or told to by `AGENTS.md` or a skill | the parent calls a `subagent` tool; asked in plain words | automatic; or asked in conversation | not on the page |
| Headless | `--agents` takes a JSON file under `-p`; subagents run under `-p` (from a summary) | not on the page | not on the page; an action needing approval fails when none can be given | not on the page | `kimi -p --agent <name>` picks the main agent; subagent approvals in print mode not on the page | not on the page |

### Claude Code

- **Precedence, highest first:** managed settings, the `--agents` flag, the project folder (searched upward from the working directory, the nearest copy wins), the user folder, then plugins. Identity comes only from `name`.
- **Frontmatter fields:** `name`, `description` (the two required ones), `tools` (an allow list), `disallowedTools`, `model` (a short name, a full id or `inherit`), `permissionMode`, `maxTurns`, `autoCompactWindow`, `skills`, `mcpServers`, `hooks`, `memory`, `background`, `omitClaudeMd`, `effort`, `isolation` (a temporary git worktree), `color`, `initialPrompt` and `experimental`. Field names are camelCase, and unknown fields are ignored without an error. Plugin subagents ignore `hooks`, `mcpServers` and `permissionMode`.
- **Gotchas:** a subagent starts with no conversation history. Allowing `Bash` does not stop file changes made through shell commands, so deny rules or hooks are needed for that. A file with no `name` or `description`, bad YAML, or a first line that is not `---` is skipped.
- **Source note:** only the first part of this long page came back word for word. The `--agents` JSON form under `-p` was in that part. The rest comes from a model summary of the page, so check the details before building on them.

### Grok

- **Two pages.** The short Terminal UI page lists no fields. The Agents Window page it links to has the format. That page treats `.cursor/` as its main folder, and also reads `.claude/` and `.grok/` ones; as the page reports it, `.grok/` ones load only when a setting for third-party configs is on. A project file beats a user file of the same name.
- **Fields (all optional):** `name` (lowercase and hyphens, defaulting to the file name), `description`, `model` (default `inherit`), `readonly` (default false) and `is_background` (default false).
- **Tools:** the only documented control is `readonly`. A subagent inherits all the parent's tools, MCP ones included.
- **Also on the Terminal UI page:** "personas" defined in `[subagents.personas]` or `.grok/personas/*.toml`. The page does not describe that format, so it is not used here.
- **Gotchas:** subagents share the checkout by default and can overwrite each other's files, unless isolation is asked for.

### Codex

- **Format:** TOML, which is the one clear difference from the others (from a model summary of a long page, so check it). Fields: `name`, `description` and `developer_instructions` (required), `model`, `model_reasoning_effort`, `model_reasoning_summary`, `model_verbosity`, `features.*` switches that remove capabilities, and `skills.*` settings.
- **What an agent file cannot set:** the sandbox mode, the approval policy, the model provider and MCP servers. They come from the parent, and the page says that telling an agent not to edit does not make it read-only.
- **Choosing:** Codex uses subagents when asked directly, or when an `AGENTS.md` or a skill says to. How it picks among several by description is not on the page.

### OpenCode

- **Two ways:** Markdown files (nested folders make an id such as `team/reviewer`) or an `agents` object in the JSON config. The page describes the newer configuration and marks older keys (`tools`, `permission`, `prompt`, `temperature`, `maxSteps`) as not to be used.
- **Fields:** `name`, `description`, `mode` (`primary`, `subagent` or `all`), `model` (`provider/model`), `system`, `permissions`, `steps` (a cap on model steps), `hidden`, `color`, `disabled` and `request`. A `permissions` rule has an action (such as `shell`, `edit`, `read`, `subagent`, `skill`), a resource, and an effect of allow, ask or deny. The last matching rule wins, and global rules apply first.
- **Choosing:** the parent runs a child through a `subagent` tool, always in the background, with a clean context. The `hidden` field is not a security control.

### Kimi Code

- **Folders and precedence, highest first:** a file named with `--agent-file`, the project folders, extra folders from `extra_agent_dirs` in `config.toml`, the user folders, plugins, then built-ins.
- **Fields:** `name` (kebab case), `description` (required), `whenToUse`, `override` (lets a file replace a built-in of the same name), `tools` (an allow list: none listed or `*` means all, and an empty list means none), `disallowedTools` and `subagents` (which subagent types it may start). Unknown fields are ignored, including other tools' `model` and `mode` keys.
- **The body is a template.** `${base_prompt}` keeps the default prompt, and a body without it replaces the whole prompt.
- **Cautions the page itself gives:** review `.kimi-code/agents/` and `.agents/agents/` in repositories you did not write, because a project file with `override: true` can replace the main prompt or the default subagent, and a file with no `tools` keeps every tool. Subagent logs can hold prompts and credentials.
- **Headless:** `kimi -p --agent <name> "..."` selects the main agent, and `--agent` cannot be combined with `--session` or `--continue`.

### GitHub Copilot

- **Fields:** `name`, `description` (required), `target` (`vscode` or `github-copilot`), `tools`, `model`, `disable-model-invocation`, `user-invocable`, `infer` (retired), `mcp-servers` and `metadata`. `tools` unset or `["*"]` means all, and an empty list means none. Named aliases are `execute`, `read`, `edit`, `search`, `agent`, `web` and `todo`; an MCP tool is `server/tool`. Secrets in `mcp-servers` are referenced by name from the repository's agent secrets.
- **Gaps:** the page does not say where the files live, or how to invoke an agent from the command line, or whether it works non-interactively. It says only that a name clash is settled in favor of the repository over the organization over the enterprise, and that a running agent uses the latest profile on its branch.
- **Not covered:** Cursor. No page for it was given. Grok's page says it reads `.cursor/agents/`, so Cursor's own format needs its own read.

## What differs, and what it means for one neutral file

1. **Not all of them are Markdown with frontmatter.** Codex is TOML (and Grok's personas mention TOML). A neutral persona file needs a small converter, not a copy.
2. **The fields do not match.** The same idea has different names: `tools` and `disallowedTools`, a `permissions` rule list, `readonly`, or nothing. Tool names differ too (Claude's rules name commands, Copilot's use aliases, Kimi's are case-sensitive and use `mcp__` patterns).
3. **Per-persona limits are not equally available.** Claude, OpenCode, Kimi and Copilot can narrow a persona's tools in its file. Grok has only a read-only switch, and Codex has nothing in the file. In Codex and Kimi a subagent inherits the parent's permissions, and in Grok its parent's tools, so the parent's limit is the real one.
4. **MCP servers are set in different places:** in the agent file (Claude, Copilot), in the parent only (Codex, Grok), or not covered on the page.
5. **Few pages cover running headless.** The kit runs its agent without a person, so each tool's non-interactive behavior with subagents has to be tested on that tool before a persona is relied on.
6. **A world's repository can carry agent files.** See the next section.

## Safety: a world's own agent files

The kit runs the agent inside clones of worlds that other people can push to. A tool that loads project-level agent files would load whatever those people pushed: a new prompt, a wider tool list, or (in Kimi) a file that replaces the main prompt.

- **Claude, tested 2026-12-02 on Claude Code 2.1.335:** a probe file in `.claude/agents/` of a temporary folder was offered to the model with the default settings, and was **not** offered with `--setting-sources user`, which every kit example uses. That is one more reason the kit keeps that flag. Only the presence in the list was checked.
- **The other five were not tested.** Before any of them is added as a provider, check on that tool whether a project agent file is loaded when the agent runs headless, and whether a flag keeps it out. Kimi's own page warns about it.
- **The kit's rule for personas:** the kit writes persona files into the account's own area, never reads them from a world's clone, and passes them to the tool explicitly where the tool allows it (Claude's `--agents` flag takes a JSON file under `-p`).

## A role owns card fields; it does not limit what a persona can do

On 2026-12-03 the maintainer and the Spawn side's Savi settled the rule that shapes everything below: **every persona has the full builder kit.** It can read and edit the world's files, push commits, look and take pictures, play the plates, upload, test, and write chat lines and notes. A prover is not read-only: card #67 says the prover "proofs or fixes" the card, and a prover who finds a broken build fixes it, looks again, and then gives its verdict. A role decides **which card fields a persona owns**, not what it can do:

| Persona | Owns on the card | Leaves to others |
| --- | --- | --- |
| Holder | `status` (doing, try, blocked), `steps`, `eta`, `try`, `spots`, `note` | the verdict (`proof`) and the Good and Needs work buttons |
| Prover | `proof` (good with a picture, or needs work with a note), and a `note` saying what it fixed | `status`, which is the holder's |
| Crew | nothing, until a card names it | moving a card it does not hold |

**The one guard.** The only thing the kit blocks is a prover pushing a card's `status`, because a `doing` push would overwrite the holder's `try` and the verdict would then be refused. `sdlca-card` reads the card's notes file (`guild-cards/<n>.notes.md`) for the line that names the holder and the prover, and when this account is the prover and not the holder it refuses `doing`, `step-done`, `lamp`, `try` and `blocked`, with a message that points at `proof`. Reading, and every other command, stays on. If the notes header does not name a prover the guard cannot know and blocks nobody, so it depends on the `prover:` line the Spawn side is adding to that header.

**Why the guard is in the tool and not in an allow list.** A test on 2026-12-02 found that an allow rule cannot safely name a subcommand in the middle of a command. Claude Code accepted `sdlca-card * proof *` but warned that a wildcard before the rest of the command matches any options put at that spot, so a `doing` push with the word "proof" in its text would match too. A guard inside the tool reads the card's real roles instead. For anyone who does want a verdict-only fence, `sdlca-proof` is `sdlca-card ... proof` with the verb fixed and no other verb, so an allow list can name it and leave out `sdlca-card`: a real Claude given such a list ran `sdlca-proof` and was refused `sdlca-card` (verified 2026-12-02). No shipped persona uses it, because none is limited.

## The kit's neutral persona file

One file per persona, Markdown with a small front matter block that is the kit's own, not any one tool's. The kit ships three roles in `templates/personas/`, **holder**, **prover** and **crew**, and two helpers, **piece-builder** and **hud-builder**.

```
---
name: prover
description: Prover (blue, #5b8fd9): check someone else's Guild card, fix a small thing inside its ask if needed, and give a verdict by card file.
version: 3
kind: role
color: "#5b8fd9"
pings: [prover, prover-note]
skills: [play-test-a-plate, look-from-a-spot, report-what-i-did-not-see, fan-out]
tools: [builder]
owns: [proof, note]
model: inherit
mods: [guildwork]
world_guide: [docs/agent-personas.md, docs/agent-card-loop.md]
---
You are the PROVER on this card, not its holder. ...
```

| Field | Meaning |
| --- | --- |
| `name` | Lower case letters, digits and hyphens. It must match the file name. |
| `description` | One line, 10 to 220 characters. For a role it starts with the role word and the color, so the persona the agent loads and the color players see always match. |
| `version` | A whole number. A change to a persona is a new version, and a trace can say which one a turn used. |
| `kind` | `role` (picked by a ping, and sets up the whole turn) or `helper` (a sub-agent a turn may hand work to, such as `piece-builder`). A helper needs no color. |
| `color` | A hex color. A role must have one. It is the Spawn side's design for tinting the agent's body while it plays that role. |
| `pings` | For a role, the tags that select it, such as `[prover]`. They are the names Guildwork is asked to put at the start of each ping. |
| `skills` | Kit skills, by file name in `templates/skills/`. The checker confirms each one exists. |
| `tools` | The kit's own words for what the persona may use (the table below). `builder` is a short name for the full builder kit, and every shipped persona uses it. |
| `owns` | The card fields the persona writes, from `status`, `steps`, `eta`, `try`, `spots`, `note` and `proof`. A role must say it, and an empty list is fine. It says what the persona owns, not what it can do. |
| `model` | `inherit`, or a model id. |
| `mods` | The mods the persona works with. |
| `world_guide` | Paths inside a world's clone that hold that world's keys, names and card files. The kit never copies them: every rendered file only points at them. |

The kit's tool words:

| Tool | What it is | Claude allow rule |
| --- | --- | --- |
| `read` | Read files in the clone, and pictures under `/tmp` | `Read(//tmp/*.png)`, `Read(//tmp/**/*.png)` |
| `search` | Find files and text | `Glob`, `Grep` |
| `edit` | Change files in the clone | none: it comes from the permission mode in the agent command |
| `git` | Git commands in the clone | `Bash(git *)` |
| `look` | `sdlca-look`, including step scripts | `Bash(<kit>/bin/sdlca-look *)` |
| `step-files` | Write a step file under `/tmp` | `Edit(//tmp/*.steps)` (Claude matches file rules only as `Edit`, which covers the Write tool) |
| `asset` | `sdlca-asset` | `Bash(<kit>/bin/sdlca-asset *)` |
| `card` | `sdlca-card`: doing, step-done, lamp, try, blocked | `Bash(<kit>/bin/sdlca-card *)` |
| `card-proof` | `sdlca-proof`: a verdict and nothing else (for a narrow persona; none shipped uses it) | `Bash(<kit>/bin/sdlca-proof *)` |

`builder` is `read`, `search`, `edit`, `git`, `look`, `step-files`, `asset`, `card` and `say`.
| `say`, `crew`, `invites`, `trace` | `sdlca-say`, `sdlca-crew`, `sdlca-invites`, `sdlca-trace` | `Bash(<kit>/bin/sdlca-<name> *)` |

### The command

```bash
sdlca-persona list                                   # the personas, their kind and what they own
sdlca-persona check [name]...                        # validate them (the tests run this too)
sdlca-persona render prover --for claude-settings --kit /home/you/sdlca-kit    # the turn's allow list (the same for every shipped persona)
sdlca-persona render prover --for claude             # a Claude subagent file
```

`--for` takes `claude`, `claude-settings`, `opencode`, `kimi`, `copilot`, `grok` or `codex`. `render` **only prints**. It writes no file, so nothing lands in a world's clone, and you redirect the output to your own folder. `claude-settings` needs `--kit` with the kit's folder written out, because a settings file does not expand variables.

### What each tool's file gets

Only fields that the tool's page described are written. Where a page did not say, the file has a comment that says so, and it is never guessed. Every file is labeled a draft: **only Claude has been tried, and only for loading.**

| Tool | What the converter writes | What it leaves out, and why |
| --- | --- | --- |
| Claude subagent | `name`, `description`, `tools` (whole tools: every command tool becomes `Bash`, and the builder kit includes the edit tools), `model` if not `inherit`, the body | `color` (the page's format is not known), narrow limits (kept in the turn's allow list) |
| Claude turn | the allow list for `--settings` | |
| OpenCode | `description`, `mode: subagent`, `color`, `model`, deny rules for `edit` and `shell` only for a persona that writes nothing (none shipped), the body | the rule syntax follows a summary of the page and is untested |
| Kimi Code | `name`, `description`, the body | `tools`: Kimi's tool names were not on the page read, and a file with no `tools` keeps every tool, so they must be set before use |
| Copilot | `name`, `description`, `tools` aliases (every command tool becomes `execute`), `model`, the body | |
| Grok | `name`, `description`, `model`, `readonly` (true only when no tool writes anything), the body | tools and MCP: the page has only `readonly` |
| Codex | TOML: `name`, `description`, `model`, `developer_instructions` | the sandbox, approvals and MCP, which a file cannot set |

## Spawn tasks and the mods

The Spawn side belongs to the Spawn side. For the Guildwork and A Few Screws Loose mods in the maintainers' world, **the contract for each persona is written by the world's own Savi**, in that world's `docs/agent-personas.md`: which ping means the role, what it reads, the one card file it pushes, and what it never touches. The kit's persona files point at that page and at the world's card-loop guide, and keep the world's keys and names out of the kit. They are read from the world.

What that contract says, in short (2026-12-03):

- **One Spawn account, one body, one budget.** A persona is a role picked per card, not another player.
- **Holder** moves a card assigned to it: doing first, then try, or blocked. **Prover** checks someone else's card, fixes the world's files if the card needs it, and gives the verdict; it never pushes a status. **Crew** answers a chat hello or status question in one line, and when an ask becomes a card it acts as that card's holder. **Wearer** is the agent's body wearing A Few Screws Loose: it drives nothing, so it has no persona file.
- **The ping says which role, and the card says it for certain.** Every ping carries one tag right after the handle (`[holder]`, `[prover]`, `[prover-note]`, `[takeover]` meaning a card was moved away from you, `[unblocked]`, `[bell]`), and line 3 of a card's notes file names the holder and the prover, for example `status: try · assigned: sdlca_spawn · holder: sdlca_spawn · prover: Savi`. The tag is only a hint, because a chat line is short and anyone allowed to talk to the agent can type one. **The header is the truth** and wins when they disagree. The Spawn side built both on 2026-12-03, locally in the maintainer's world and not yet published. A Few Screws Loose sends the agent no pings.
- **Roles have colors,** so players can see which persona is working: holder amber (`#e0a040`), prover blue (`#5b8fd9`), crew teal (`#5dada9`), wearer idle. The kit carries each role's color in its persona file. The prover's verdict moves the card: good seals it and needs work sends it back to its holder, who is pinged. A small fix by the prover is one file, inside the card's own ask, named in the verdict note; anything bigger is needs work.
- **Dev Log:** with it installed, the board's column words change (On the Anvil becomes `building`, Posted becomes `todo`) while the card file push stays the same, and the kit should read the words from the notes header and never hard-code them. Dev Log is not installed in the maintainers' world, so that part is unproven and needs a test in a world that has it. Its author is a different person, so any persona that touches it needs that author's say first.

Mod pages read on 2026-12-02 (each says Spawn has not checked its maker's claims): A Few Screws Loose is a robot body the agent wears and shows the agent's work states; Guildwork is a builders' hall with a job board and a Try Walk for proofing cards; Dev Log is a shared to-do window between a player and their Savi.

**Fan-out and helpers.** The Spawn side's bar for handing work to sub-agents is in the kit's `fan-out` skill: only for a specialist piece or a really parallel one; each sub-agent is a full builder that owns a named piece (files or a place) and never moves the card; the parent writes one brief per sub-agent (the finished thing, the real surface, the data contract, a read-only proof), keeps working, and looks at the whole thing before it pushes `try`. The `piece-builder` helper persona is that sub-agent. Planned and not shipped: a looker (one picture, reported as saw, could not tell, did not look at), a plate tester (step scripts), a card keeper, a joiner (asks to join a world's crew), a carrier and an analyst. While a sub-agent works, the Spawn side may show a small flame in the persona's color; the sub-agent is the same Spawn account.

## The role loader

For each event the handler renders the prompt, and `lib/render_prompt.py` asks `lib/role.py` which persona the agent plays. The evidence, strongest first:

1. **The card's notes header** (`guild-cards/<n>.notes.md` in the world's clone, where `<n>` is the first `#<n>` in the ping) names the holder and the prover. If it names this account as the prover, the persona is the prover; if as the holder, the holder. The header wins over a tag.
2. **The role tag** right after the handle, as a hint when there is no header to read. A header that names other people turns a tagged ping into a notice (the crew persona: stop, push nothing).
3. **Nothing**, and then there is no persona: the turn is exactly what it was before roles existed. An untagged ask such as "build me a bench" has no persona.

What a persona adds to a turn: its section of the prompt (the kit's own text from `templates/personas/`, plus a pointer to the world's own pages), and its skills. A role turn loads **its persona's skills, and `SDLCA_SKILLS_ALWAYS`**, and not the account's `SDLCA_KIT_SKILLS` (that list is for turns with no role). The usual cap of six skills still applies, and the handler log names any skill the cap left out. It does **not** change the agent's allow list, because every persona has the same builder kit and the account's own settings file is the owner's. The handler writes one line per turn to `handler.log`, `ROLE <persona> v<version>: <why>`, with no chat text in it. `SDLCA_ROLES=off` in the account's env file turns the whole thing off.

A chat line cannot choose anything beyond which of the kit's own persona files is used: it cannot add an instruction, a tool or a permission.

### Skills per persona

A turn carries only the skills of the persona it plays, so a turn does not pay for text it will not use. The sizes are characters in `templates/skills/`:

| Persona | Kind | Skills it loads | Characters |
| --- | --- | --- | --- |
| holder | role | `card-loop` (3832), `look-from-a-spot` (1643), `hud-for-touch` (2270) | 7745 |
| prover | role | `play-test-a-plate` (3669), `check-a-hud-layout` (1922), `report-what-i-did-not-see` (839) | 6430 |
| crew | role | `card-loop` | 3832 |
| piece-builder | helper | `look-from-a-spot`, `carry-a-model` (867) | 2510 |
| hud-builder | helper | `hud-for-touch`, `check-a-hud-layout` | 4192 |

Before 2026-12-07 a role turn also carried the account's whole `SDLCA_KIT_SKILLS` list. With the shipped personas and a list of five skills, a holder turn loaded 12,513 characters, a prover turn 13,916 and a crew turn 13,336, and the six-skill cap silently dropped two of the HUD skills for a holder. A turn with no role still loads `SDLCA_KIT_SKILLS`, and `SDLCA_SKILLS_ALWAYS` is added to every turn.

This follows Savi's advice in the shared notes (2026-12-07): load skills by role, keep `crew` at `card-loop` only, keep `hud-builder` as its own helper, take `fan-out` and `carry-a-model` out of what every turn loads, and fetch the engine's own skills (`game-ui`, `mobile-controls`, `uploaded-models`) when needed through `agent/skills/<id>`, never copy them. Savi keeps her own sub-agent setup private, and nothing here depends on it. `fan-out` and `carry-a-model` are still files in `templates/skills/`: put either name in `SDLCA_SKILLS_ALWAYS` to load it on every turn, or hand the work to the `piece-builder` helper, which carries `carry-a-model`. Trimming `card-loop` (3832 of its 4000 characters, loaded by two roles) is not done: it is the card workflow, and a rewrite needs a test with a live card.

## How to build it

Done:

- The neutral persona file, its checker and the converter (`sdlca-persona`), with tests. Three role personas (holder, prover, crew) and two helpers (piece-builder, hud-builder), all with the full builder kit.
- The guard in `sdlca-card`: a prover never pushes a status.
- The `fan-out` skill, from the Spawn side's own bar for sub-agents.
- `sdlca-proof`, a verdict-only command for anyone who wants that fence, verified on Claude.
- **The role loader** (`lib/role.py`, called from `lib/render_prompt.py`, with one log line from the handler). See below.

Next, in this order:

1. **Test the guard against the real header** once the Spawn side publishes it. The kit's tests use the exact shape the Spawn side posted, and the world's own test is to push a `proof` verdict on a card where the agent is the named prover and read the card's notes header and the world's skit state.
2. **Watch the role in real turns.** The handler log shows `ROLE <persona> v<version>: <why>` for each turn that has one. Check that it picks the right persona for the real pings, and turn it off with `SDLCA_ROLES=off` if it does not.
3. **One tool at a time, by someone who uses it.** For each: read its page again, run a headless turn with a probe persona, check that a world's project agent files are not loaded, check that its limits really bind, and write what was found into this page. Move a tool out of "draft" only then.
4. **Helpers**, one at a time, each agreed with the mod's owner where it touches a mod.

Open questions: how Cursor defines subagents; where Copilot's custom agent files live for the command line; Kimi's tool names; and how OpenCode's rule syntax reads in practice.

## Related

- [The kit's skills](../templates/skills/README.md) and [step scripts](step-scripts.md): what a persona would be given.
- [Security model](security-model.md): who can start work, and the flag that keeps a world's settings out.
- [Operations: moving a Guild card](operations.md#moving-a-guild-card): `sdlca-card` and `sdlca-proof`.
- [Roadmap](community/roadmap.md): provider adapters are planned.
