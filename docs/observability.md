# Observability: finding out where a turn spent its time

This page is for the person who runs the SDLCA agent kit and wants to know why an agent's turn was slow, or what it did while it was quiet. The kit writes a small trace of every turn, and `sdlca-trace` turns it into a timeline with hints. Everything here ran against real turns on 2026-11-22 unless the page says otherwise.

## The first finding, so you know what this is for

A simple "check the text on the plate and fix it" turn took about 12 minutes. The agent's own session file showed where it went:

| Turn | Wall time | Inside `sdlca-look` | Model and every other tool |
| --- | --- | --- | --- |
| The slow card turn | 676 s | 624 s (5 looks, 176 to 267 s each) | 52 s (the 11 s that no step claims is the handler's own work before and after the agent) |
| An earlier turn with one look | 203 s | 172 s | 22 s |
| A turn with no look | 30 s | none | 30 s |

So 92% of the slow turn was waiting for looks, and each look pays for a cold join of the world and for the software renderer to draw it. Editing a file took 0.1 s. Chat took 4 to 8 s a reply, and most of that is a deliberate 2.2-second pause between lines, because Spawn rate-limits chat.

## What is recorded

One line of JSON per event, in `~/.sdlca/spawn/accounts/<account>/trace.jsonl` (the file starts again at 4 MB, and the two older ones are kept as `trace.jsonl.1` and `trace.jsonl.2`; the file is created private, mode 0600, because it holds world names and sender handles). Each line has `ts` (milliseconds since 1970), `turn` (the id of the turn, which the handler hands to the agent's tools as `SDLCA_TURN_ID`), `ev` (what happened) and the facts for that event.

| Event | Written by | Facts |
| --- | --- | --- |
| `turn.start`, `turn.end` | the handler | kind of event, world, sender handle, event id; total time and status |
| `lock.acquired` | the handler | `wait_ms`: how long the turn queued for the world's lock |
| `refresh` | the handler | `dur_ms`, `status`: the clone update before the agent runs |
| `agent.start`, `agent.end` | the handler | `cwd_key` (the agent's folder, named as Claude Code names its project folders); `dur_ms`, `rc` (124 or 137 means it ran out of time) |
| `look.start`, `look.join`, `look.shot`, `look.end` | `sdlca-look` | render, size, the two points, `lock_wait_ms` (the wait for the account's look lock); the join's own time; each picture attempt (`dur_ms`, `rc`, `bytes`, `blank` 1 or 0, `cap`); the whole look |
| `look.attach`, `look.attach_failed`, `look.attach_lost` | `sdlca-look` | attaching to the resident body (`dur_ms`); a refusal with `reason` (`unreadable`, `world`, `expiring`, `expired`, `render_or_size`, `no_answer`) before a cold join; a resident page that went away in the middle of a look |
| `shot.begin`, `shot.wait`, `shot.place`, `shot.aim`, `shot.screenshot` | the screenshot tool | `shot.begin` (with `step`) when a step starts; the step's own event when it ends, with its time and where the body ended. A `shot.begin` with no end before the attempt's `look.shot` is the step that was killed |
| `presence.join` | the handler | the `/spawn` join: `dur_ms`, `rc`, `render`, `ttl` |
| `guides` | the handler | the time to read the world's guides for the prompt, and their size in characters |
| `say.line`, `say.total` | `sdlca-say` | each chat line's time; lines, total time and the deliberate pauses |
| `api.call` | `sdlca-api` | method, path without its query, time, status |
| `asset.upload` | `sdlca-asset` | time, status, bytes, `dry_run` (1 or 0) |
| `body.run` | `sdlca-body` | time and exit status of one run; no address, file name or text |
| `worlds.run` | `sdlca-worlds` | `apply` (1 or 0), and the counts of worlds listed and selected |
| `ext.run` | `sdlca-ext run` | the extension name and the command name, written just before the command replaces the process (so no status) |

The trace says where a turn spent its time. What the agent's *tools did* (which extension tools, programs and download hosts) is the separate [audit log](audit-log.md).

Never in the file: chat text, a token, a file's contents. The names `ts`, `turn` and `ev` are the event's own: a fact with one of those names is dropped in all three writers (the handler's bash, the Python tools and the screenshot tool). The file is started again under a lock (`trace.jsonl.lock`) that is checked a second time inside, so two writers that both saw a large file do not lose the older lines. A value that is not a whole number is cut to 200 characters and every character outside letters, digits and `. _ : @ / -` and space becomes an underscore. `SDLCA_TRACE=0` in the account's `env` turns the trace off. Tracing never fails the thing it watches.

## Reading it

```bash
bin/sdlca-trace alice                  # the last 5 turns, with hints
bin/sdlca-trace alice --last 20 --json # one JSON object per turn, for a script
bin/sdlca-trace alice --turn t1700000000000-4242
bin/sdlca-trace alice --transcripts    # adds the agent's own steps, from Claude Code's session files
bin/sdlca-trace alice --check          # one line per limit a finished turn went over; exit 1 if any, 0 if none
bin/sdlca-trace alice --save-baseline good-card-ask   # keep the numbers of the newest finished turn
bin/sdlca-trace alice --against good-card-ask         # exit 1 if the newest finished turn is worse than that baseline
```

A turn looks like this (the numbers are from a test, not from your machine):

```
turn t1700000000000-100   2023-11-14 22:13:20   chat_mention @alice/game-1
  total 180.5 s: lock wait 15.0 s, clone update 0.8 s, agent 179.0 s (status 0)
    look (whole)                         1 x   158.0 s  (88% of the agent's time)
      look: join the world               1 x    17.0 s
      look: picture attempts             2 x   140.0 s
    chat (sdlca-say)                     1 x     7.8 s  (4% of the agent's time)
    pictures: 2 attempts, 1 blank, 0 failed
  hint: looks are 88% of the agent's time (1 look). ...
```

The hints are rules of thumb that say where to look: looks taking most of the time, more than one look in a turn, blank pictures, a long wait for the world's lock, a slow clone update (or one that did not end `current` or `updated`), a clone that lags the world, the chat pause, an agent that ran out of time or used most of its limit, pictures that failed, a placing that could not be read, a look that could not attach to the resident body (and why), a turn that gave up waiting for the lock, and time that no step claims. A turn with no `turn.end` is shown with `-` for its total (not 0) and a hint that it is running or was killed. The limits can be changed with `SDLCA_TRACE_LOOK_PCT` (50), `SDLCA_TRACE_LOCK_S` (10), `SDLCA_TRACE_REFRESH_S` (5), `SDLCA_TRACE_PAUSE_S` (4), `SDLCA_TRACE_OTHER_S` (10), `SDLCA_TRACE_MODEL_PCT` (60) and `SDLCA_TRACE_TIMEOUT_PCT` (80, of `SDLCA_AGENT_TIMEOUT` when that is set). When a picture attempt was killed, the turn says which step it was in (`killed or gave up while aim`).

`--transcripts` reads Claude Code's own session files (`~/.claude/projects`, or the folder in `SDLCA_AGENT_TRANSCRIPTS`), finds the session that overlaps the turn, and adds the time inside each tool and the time left for the model. It reads only timestamps, tool names and token counts, and prints nothing from the conversation. It only works when the agent command is Claude Code. When the turn recorded its folder (`cwd_key`) only that folder's sessions count, a session's subagent files are included, and if several sessions still overlap the turn it says so. Tools that ran at the same time are counted once in "inside tools" (the per-tool lines are each tool's own time and may add up to more), and it lists the slowest model calls (from the last tool result to the call's last entry) and the largest single output.

## Limits, baselines and an on-demand check

`--check` is for a person's own shell or cron. It looks at the newest turns (`--last`, default 5) and prints one line per limit that a finished turn went over: the agent ran longer than `SDLCA_TRACE_AGENT_S` (600 s), looks took `SDLCA_TRACE_LOOK_PCT` percent of the agent's time, a status of 75, 124 or 137, more than one blank picture, or a wait for the world's lock over `SDLCA_TRACE_LOCK_S`. It exits 1 when it printed a line. It posts nothing and starts nothing: the kit has no scheduler of its own, and where an alert goes is the owner's decision.

`--save-baseline <name>` keeps the numbers of one turn in `accounts/<account>/baselines/<name>.json` (mode 0600, numbers only, replaced whole and never written through a link), so the first good turn is not lost when the trace file rotates. `--against <name>` compares the newest finished turn (or `--turn`) with it and exits 1 when a figure is worse by more than `--tolerance` percent (default 25) and by more than 1 second or 1 count. Names are lowercase letters, digits, `_` and `-`.

## A root-cause routine

1. `sdlca-trace <account>`. Is the time in the lock wait, the clone update, the agent, or after it?
2. If it is the agent, the span lines say which tool. Add `--transcripts` to see the model's own share.
3. If it is a look, the sub-lines say which part: the join, a wait for the world to draw, placing or aiming. More than one blank picture means the first wait was too short.
4. Change one thing, run the same ask again, and compare the two turns.

## The baseline, and comparing a change with it

The first measured turn (2026-11-22, a card-fix ask with four looks) took 858.8 s: the agent 857 s, of which 781 s was looks (91%). The trace showed why. Each look paid about 14 s to join and 8 s of first wait, and its first picture attempt always timed out (status 124, 53 s) while the world loaded. Fifteen picture attempts made six pictures: four timed out, four hit "page too busy" (status 3, about 41 s each), and one failed. Placing the body ran 15 times for 4 looks. The model's own share was 56 s.

To see what a change does, run the same kind of ask before and after it and compare:

```bash
bin/sdlca-trace alice --compare --transcripts   # the last two turns: A, B and B - A
bin/sdlca-trace alice --compare <turn A> <turn B> --transcripts --json
```

The table has the whole turn, lock wait, clone update, agent time, looks (count and time), joining versus attaching to a resident body, picture attempts (failed, blank), chat, and, with `--transcripts`, model-and-other time, model calls and tokens.

## The first run with the resident eye (2026-11-22)

Compared with the baseline above, the same kind of card ask took 244.8 s, 71% less: looks went from 4 to 2 and from 780.9 s to 199.3 s, joining the world went from 55.8 s to nothing (attaching took 0.13 to 0.18 s), picture attempts from 15 to 4 (failed from 9 to 2), model calls from 17 to 11, output tokens from 7,098 to 4,120. The trace showed what was still slow. One look took only 39.6 s (one attempt: wait 2 s, place 6 s, aim 19 s, picture 11 s). The other took 159.7 s: its first attempt was killed by the 47-second cap while the aim was still running (a placed and aimed attempt took about 36 s in that turn plus the wait: place 6 s, aim 19 s, picture 11 s), the second made the picture in 42.5 s, and then a "settling" third attempt, meant for a world that is still loading, hit the 30-second screenshot limit and was thrown away. The follow-up change raised the cap, the screenshot limit and removed the settling step for a resident body.

## The resident eye

`/spawn` keeps the body in the world with a software-rendered page and writes where that page is to `accounts/<account>/eye.json` (mode 0600; the world, the page's local address, and when the body ends). A look that finds that record, in the same world, not about to expire, with its page answering, attaches to it. Its trace shows `look.attach` (milliseconds) where it used to show `look.join` and a long wait. If anything about the record is wrong the look joins cold, as before, and the trace says `look.attach_failed`. The cost: a software-rendered page runs for as long as the body stays (the time you gave `/spawn`, 3600 s by default, or until `/leave`). `SDLCA_PRESENCE_RENDER=none` goes back to a body with no page, and `SDLCA_LOOK_RESIDENT=0` makes looks ignore the record.

## Not built yet (planned)

- A state-change log for a world's own board (a card's status over time) next to the kit's trace.
- Posting an alert, or a timer that runs `--check`: needs the owner's decision (planned, not built).
- Time from the chat event's arrival to `turn.start` (queue and edge time), which needs a timestamp on the event (planned).

Unofficial community project, not affiliated with Spawn. Licensed under Apache-2.0.
