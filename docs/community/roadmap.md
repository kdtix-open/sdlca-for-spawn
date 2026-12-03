# Roadmap

This page is for anyone who wants to know what the SDLCA agent kit does today, what we plan to build, and what we have decided not to build. It is honest about all three. It gives no dates, and it marks everything that is not built yet as planned.

**Last reviewed 2026-12-02.** We update this page in the same pull request whenever something moves from one list to another.

## How to read this page

- **Shipped** means it is in the repository today and works as described. The [testing guide](../contributing/testing.md#not-covered-yet) lists the parts the automated tests do not cover. Nothing has been released yet. The first release is planned as 0.1.0. See [CHANGELOG.md](../../CHANGELOG.md).
- **Next** means we intend to work on it first.
- **Later** means we want it, nobody has started, and it may depend on others.
- **Where it is tracked** links to a search for the open issues with that label. It can be short or empty; if it is empty, start a Discussion.
- **No dates.** Spawn changes fast, and we are a small team. Order on this page shows our current thinking and is not a promise. A planned item may change or be dropped. We will say so here when it does.

Our order of care is: first safety and Spawn's rules, then reliability, then new features.

## Shipped

These work today. They are described in [getting started](../getting-started.md) and in [the architecture](../architecture.md).

- A listener for each Spawn account, which watches the account's inbox and runs one agent turn for each message from the owner or an allowed sender.
- The agent command is whatever you choose. Any tool that reads a prompt on standard input works, and the kit has no default.
- A fail-closed sender gate, routing from structured fields only, one writer per world, and a cursor that only moves forward.
- Commands to set up accounts, accept the owner's friend requests, post replies in Spawn's 200-character chat lines, keep a registry of worlds and their clones, take one screenshot of a world (the tests cover the command's checks and its cleanup, not a real screenshot), and give an agent a body made from a picture (the tests use a stand-in Spawn).
- A systemd user service for the listeners, and an install script. The tests check that the install script renders the service file, not that the service runs.
- Looking: `sdlca-look` can aim the camera (`--yaw`, `--pitch`, `--at`, `--face`, `--spot`), and `/spawn` and `/leave` from the owner keep the agent's body in a world as a resident eye. See [Looking at a world](../looking-at-a-world.md).
- Timing and housekeeping: `sdlca-trace` shows where each turn spends its time, `sdlca-status`, `sdlca-maint` and `sdlca-replay` check, tidy and replay, `sdlca-asset` puts a finished model at a public address, and `sdlca-ext` runs optional extensions.
- World guides: files in a world's clone that go into the prompt (`SDLCA_WORLD_GUIDES`).
- Tests that use no network and no real accounts, and a continuous integration check that runs them.
- Community files: license, contributing guide, Code of Conduct, governance, security policy, issue forms and this documentation.

## Next

| Item | What it is | Where it is tracked |
| --- | --- | --- |
| Re-test on Spawn 7 (planned) | The real runs in [Tested with](../tested-with.md) were done on Spawn 6. Spawn 7 is out and untested: re-run the listener, `sdlca-look`, `sdlca-card` and the resident eye against it, and record what changed. | Start a Discussion |
| The first release, 0.1.0 | Tag and publish what is in the repository, following the release checklist. | [The release checklist](../contributing/releasing.md#release-checklist) |
| An automatic DCO check (planned) | A check that every commit carries a person's Developer Certificate of Origin sign-off. It must also understand commits from a project agent account, where a maintainer adds the sign-off at merge. Until it exists, maintainers check by hand. See the [AI policy](../contributing/ai-assisted-contributions.md). | [Open issues labeled `area:ci`](https://github.com/kdtix-open/sdlca-for-spawn/issues?q=label%3Aarea%3Aci) |
| Hook concurrency robustness (planned) | If Spawn's client runs several handler processes at once, a crash can skip an older unfinished event. We have not confirmed that the client ever does this. The cursor write is now locked, so two handlers that finish together cannot undo each other's write; what is still unconfirmed is whether the client ever runs handlers at the same time, and what a crash then skips. The plan is to find out. See [cursor and replay](../operations.md#cursor-and-replay). | [Open issues labeled `area:runtime`](https://github.com/kdtix-open/sdlca-for-spawn/issues?q=label%3Aarea%3Aruntime) |
| The Slack bridge (planned) | Directing agents from a Slack workspace: slash commands, reactions as status, file exchange and canvases. A design and an example Slack app manifest exist. Nothing connects to Slack yet. See [the Slack bridge page](../slack-bridge.md). | [Open issues labeled `area:slack`](https://github.com/kdtix-open/sdlca-for-spawn/issues?q=label%3Aarea%3Aslack) |

## Later

| Item | What it is | Where it is tracked |
| --- | --- | --- |
| One dry-run rule for every tool (planned, low priority) | `sdlca-body`, `sdlca-worlds`, `sdlca-onboard` and `sdlca-doctor` do nothing until you add `--apply`. `sdlca-asset` and `sdlca-crew` act at once and take `--dry-run`, and `sdlca-maint` acts by default because a timer runs it. The plan: make `sdlca-asset` and `sdlca-crew` follow the `--apply` rule, change the prompt and the card-loop skill to say it, and keep `--dry-run` as an accepted no-op. `sdlca-maint` stays as it is, with the reason written down. | Start a Discussion |
| Provider adapters (planned) | Ready-made agent commands for particular AI tools, and subagent personas that work across them. The kit has been tested with Claude only; Grok, Kimi, Cursor, OpenCode, Codex and Copilot are planned. [The subagents page](../subagents.md) records how each defines subagents, and [the plan for the next providers](../plan-next-providers.md) is the design and the build order, and the kit's persona files and converter are a first draft for them. Today the kit only shows examples, and you check them against your provider's own documentation. Adapters need people who use each tool, and tests that do not need real accounts. | [Open issues labeled `area:providers`](https://github.com/kdtix-open/sdlca-for-spawn/issues?q=label%3Aarea%3Aproviders) |
| macOS service support, launchd (planned) | Running the listeners as a macOS service. Today the kit has systemd user services only. People on macOS can run `sdlca-listen` under any supervisor. We need someone with a Mac to test. | [Open issues labeled `area:install`](https://github.com/kdtix-open/sdlca-for-spawn/issues?q=label%3Aarea%3Ainstall) |
| A face for the agent (planned) | A small picture of the agent, which Spawn's API lets an agent set. The body is shipped: `sdlca-body` makes one, and `/spawn` keeps it in a world. | [Open issues labeled `area:runtime`](https://github.com/kdtix-open/sdlca-for-spawn/issues?q=label%3Aarea%3Aruntime) |
| Translations (planned) | The docs in other languages. We have no translation workflow yet. If you want to help, open an idea in Discussions first, so we can agree how to organize it. | [Open issues labeled `area:docs`](https://github.com/kdtix-open/sdlca-for-spawn/issues?q=label%3Aarea%3Adocs) |

## Not on this roadmap

We will say no to these, and we would rather say it here than let anyone waste effort:

- **Anything Spawn's rules forbid.** Making an agent talk to Savi, running anything for Savi unattended, using Spawn as a free generator of assets for use elsewhere, porting Spawn games to other engines, and using anything but Spawn's published doors. See [the rules we follow](../compliance/spawn-rules.md).
- **Bundling Spawn's client** or any Spawn text, art or code. People install the client themselves.
- **A hosted service or a shared multi-user queue.** The kit runs on your own machine, for your own accounts.
- **Anything that suggests Spawn endorses the kit.**
- **A sandbox built into the kit.** A sandbox belongs to the operating system or your provider's tool. [The security model](../security-model.md#hardening-checklist) shows what to do.

[The architecture page](../architecture.md#what-is-deliberately-not-built-and-where-to-extend) has the longer list, with reasons.

## How to change this roadmap

The roadmap is shaped by what people tell us. If you want something added, moved or dropped:

1. Start a Discussion in the Ideas category. See [feedback and ideas](feedback-and-ideas.md).
2. If people want it, it becomes an issue and goes on the public [project board](project-board.md), where a "Target release" may be set. That is a goal and not a promise.
3. Pull requests are welcome for anything on this page. Comment on the issue first, so we can point you to the right place. [CONTRIBUTING.md](../../CONTRIBUTING.md) shows how.

---

Unofficial community project, not affiliated with Spawn. Licensed under Apache-2.0.
