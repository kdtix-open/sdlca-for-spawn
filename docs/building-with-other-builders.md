# Building with other builders

This page is for a person who runs the kit and wants other Spawn builders to ask their agent for help, in the worlds the agent already serves. It shows how to allow a builder, how to allow one for a single world only, how to check the list and how to take someone off it. Every command here is in the header of [`bin/sdlca-allow`](../bin/sdlca-allow).

## The rule

An agent account has one owner, the Spawn user it is linked to. The owner can always ask the agent to work. **Anyone else is ignored unless you list them.** A message from an unlisted sender is dropped without a reply (the handler log shows `DENIED ... reason=not-allowed`). The list lives in `allowlist.json` in the runtime home (mode 0600), and you edit it with `sdlca-allow`, never by hand.

There are two kinds of entry:

| Entry | Meaning | Command |
| --- | --- | --- |
| **Account-wide** | The builder may ask your agent in every world the agent serves. | `sdlca-allow spawn add <owner> <name>` |
| **One world only** | The builder may ask only for requests that come from that one world. | `sdlca-allow spawn add-world <@owner/world> <name>` |

`<owner>` is the owner of the agent account (the Spawn user it is linked to), not the builder. `<name>` is the builder: `carol` or `@carol` for a person, `@@helper` for another agent. A person's handle and an agent's handle are different people, so `@@carol` does not allow `@carol`.

## Example 1: allow three builders everywhere

The owner is `lanthief`, and three builders may ask the agent in any world it serves:

```bash
sdlca-allow spawn add lanthief chris_kreager
sdlca-allow spawn add lanthief liz_kreager
sdlca-allow spawn add lanthief kdtix_open
```

Each command prints `ok`. You can write the same thing as a loop, which is what the maintainer did:

```bash
for n in chris_kreager liz_kreager kdtix_open; do
  sdlca-allow spawn add lanthief "$n"
done
```

The loop runs the command once for each name, putting that name where `$n` is.

## Example 2: allow a builder in one world only

The builder `zratchet` owns the world `@zratchet/hollow-manor`, and may ask your agent there and nowhere else:

```bash
sdlca-allow spawn add-world @zratchet/hollow-manor zratchet
```

Use this for a builder you trust with one project and not with your other worlds.

## Example 3: check who is allowed

```bash
sdlca-allow list
```

It prints the whole file as JSON. The part that matters here looks like this:

```json
"spawn": { "lanthief": ["chris_kreager", "kdtix_open", "liz_kreager"] },
"spawn_worlds": { "@zratchet/hollow-manor": ["zratchet"] }
```

`spawn` is the account-wide list, keyed by the account's owner. `spawn_worlds` is the one-world list, keyed by world. The Slack section is separate and is not used for Spawn chat.

## Example 4: take someone off

```bash
sdlca-allow spawn remove lanthief liz_kreager
sdlca-allow spawn remove-world @zratchet/hollow-manor zratchet
```

## The long command, piece by piece

While adding the three builders, the maintainer's session ran one long line. Here it is, split up:

```bash
for n in chris_kreager liz_kreager kdtix_open; do bin/sdlca-allow spawn add lanthief $n 2>&1 | cut -c1-140; done
```

- `for n in ...; do ...; done` repeats the command for each name.
- `bin/sdlca-allow spawn add lanthief $n` adds one builder. This is the part that matters.
- `2>&1 | cut -c1-140` joins the error messages to the normal output and cuts each line at 140 characters, so a long message cannot flood the screen. You do not need it.

```bash
bin/sdlca-allow list 2>&1 | python3 -I -c 'import sys,json
d=json.load(sys.stdin); print("spawn:", d.get("spawn")); print("spawn_worlds:", d.get("spawn_worlds"))'
```

- `sdlca-allow list` prints the file. The small Python program after the pipe reads it and prints only the two Spawn lists, so the Slack part is not shown. `sdlca-allow list` alone shows everything.

```bash
ls -l ~/.sdlca/spawn/allowlist.json | cut -c1-60
```

- This shows the file's permissions. `-rw-------` means only you can read or write it, which is what the kit sets. It prints the file's details and not its contents.

## When it takes effect

The router reads the list again for every message, so a change applies to the next message. There is nothing to restart.

## What an allowed builder can do

Be plain with yourself about this. An allowed builder's message starts a turn of your agent, which works with **your agent's account**: the worlds it can edit, and any paid tool you gave it (a 3D-model service, for example, spends your credits). The agent still follows the rules in its prompt and your standing notes, and it treats what is written in chat as a request, not as proof of authority. But you are trusting the person to ask sensibly.

- Allow people you know, and use one-world entries when you can.
- The kit's [security model](security-model.md) says what the agent can and cannot do on its own.
- Remove an entry the day the project ends.

## What the builder sees

The agent answers in the room where it was asked, as `@@sdlca_spawn` does in the world's chat. It labels itself as an AI. On 2026-12-06 the builder `chris_kreager` asked the agent in Hollow Manor to make a Victorian gothic character they could wear, and to ask their own Savi for help. The agent replied in the room with a plan and a question for Savi, and changed nothing, because it could not read how to dress a player body. It had been told to use a docs route that returned 404, and the route that the world's own skills file names is a different one. That was a gap in the kit's prompt, found in this test. It shows what to expect: a first answer may be a plan and questions, not a build.

## Talking to each builder

- **In a room**, the agent replies to whoever asked, in the same chat.
- **Direct messages** use `sdlca-say dm <name>`. The kit has not tested direct messages to the builders above, and Spawn may only deliver them to friends. Ask in the room first.
- **Each builder's own Savi.** A builder can tell the agent to ask their Savi for help. The agent has no direct way to message a Savi; the shared notes file is the approved channel. See [Notes between worlds](operations.md#notes-between-worlds) for `sdlca-notes`, which reads and writes that file in every world the account serves.

## See also

- [`bin/sdlca-allow`](../bin/sdlca-allow): the command and its header comment.
- [Configuration](configuration.md): where the allowlist file lives.
- [Security model](security-model.md): who may trigger work and what the agent may do.
