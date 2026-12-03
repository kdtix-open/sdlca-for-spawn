#!/usr/bin/env -S python3 -I -B
# SPDX-License-Identifier: Apache-2.0
"""Which persona the agent plays this turn: holder, prover or crew. Called by lib/render_prompt.py, which adds that persona's section to the prompt.

The evidence, strongest first:
  1. The header of the card's notes file (guild-cards/<n>.notes.md in the world's clone), which names the card's holder and prover. It is the
     truth: the Spawn side writes it, and it wins over a tag. The card number is the first #<n> in the ping.
  2. The role tag at the start of a ping, right after the handle: [holder], [prover], [prover-note], [takeover], [unblocked] or [bell]. It is
     only a hint: a chat line is short, and anyone allowed to talk to the agent can type one.
  3. Nothing: then there is no persona, and the turn is exactly what it was before roles existed.

A persona can only SELECT among the kit's own persona files (templates/personas/). Nothing a chat line says can add an instruction, a tool or a
permission. The switch SDLCA_ROLES=off in the account's env file turns it off.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import card  # noqa: E402
import persona  # noqa: E402

# Right after the handle(s): "@@sdlca_spawn [prover] you're the prover ...". The mention still works, because the handle comes first.
TAG = re.compile(r"^\s*(?:@{1,2}[A-Za-z0-9_.-]+[\s,:]+)*\[([a-z][a-z-]{0,20})\]")
CARD = re.compile(r"#([1-9][0-9]{0,5})(?![0-9])")
# What each tag means for the agent. A [takeover] says a card was moved AWAY from the agent: it is a notice, so it is the crew persona's.
TAGS = {"holder": "holder", "bell": "holder", "unblocked": "holder", "prover": "prover", "prover-note": "prover", "takeover": "crew"}


def decide(event, clone, me, env=None):
    """(persona name or None, why). Never raises: anything it cannot read is no evidence."""
    env = os.environ if env is None else env
    if (env.get("SDLCA_ROLES") or "on").strip().lower() == "off":
        return None, "roles are off (SDLCA_ROLES=off)"
    chat = (event or {}).get("chat") if isinstance((event or {}).get("chat"), dict) else {}
    text = str(chat.get("text") or "")
    found = TAG.match(text)
    tag = found.group(1) if found else None
    hint = TAGS.get(tag) if tag else None
    number = CARD.search(text[found.end():] if found else text)
    roles = {}
    if clone and number:
        try:
            roles = card.card_roles(clone, number.group(1))
        except (OSError, ValueError):
            roles = {}
    who = card.person(me)
    card_label = "#" + number.group(1) if number else "no card"
    # The header can only CONTRADICT a tag about a role it actually names: a header with no prover line says nothing about the prover, and an
    # old-format header (no holder or prover line) must never turn a tagged ping into a notice.
    if who and roles.get("prover") == who and roles.get("holder") != who:
        return "prover", "the header of %s names you its prover%s" % (card_label, "" if hint in (None, "prover") else " (the tag said %s; the header wins)" % tag)
    if who and roles.get("holder") == who:
        if hint == "crew":
            return "holder", "the header of %s names you its holder, so a [takeover] tag is only a hint (the header wins)" % card_label
        return "holder", "the header of %s names you its holder%s" % (card_label, "" if hint in (None, "holder") else " (the tag said %s; the header wins)" % tag)
    if not hint:
        return None, "no tag, and the header of %s does not name you" % card_label if number else "no tag and no card header"
    if hint == "prover" and "prover" in roles:  # the header names a prover, and it is not you
        return "crew", "the header of %s names %s as its prover, not you, so this ping is a notice and not your card" % (card_label, roles["prover"])
    if hint == "holder" and "holder" in roles:  # the header names a holder, and it is not you
        return "crew", "the header of %s names %s as its holder, not you, so this ping is a notice and not your card" % (card_label, roles["holder"])
    if hint == "crew":  # [takeover]: a card was moved away from you, and the header does not name you its holder
        return "crew", "the [%s] tag says a card was moved away from you, and the header of %s does not name you its holder" % (tag, card_label)
    return hint, "the tag [%s] only (a hint: the header of %s does not say otherwise)" % (tag, card_label)


def load(name, code_dir):
    return persona.load(os.path.join(persona.folder(code_dir), name + ".md"), os.path.join(code_dir, "templates", "skills"))


def pick(event, clone, me, code_dir, env=None):
    """(persona dict or None, why)."""
    name, why = decide(event, clone, me, env)
    if not name:
        return None, why
    try:
        return load(name, code_dir), why
    except persona.PersonaError as error:
        return None, "the %s persona file could not be used (%s)" % (name, error)


def prompt_section(chosen, why):
    """The text added to the prompt: the persona's own body (the kit's text) and why it was chosen."""
    return ("Your role this turn: %s (persona version %d; chosen because %s).\n%s" % (chosen["name"], chosen["version"], why, persona.full_body(chosen))).rstrip("\n") + "\n"


def skill_names(chosen, account_listing):
    """The persona's skills first, then the account's own list, without repeats. The account's choices are never dropped silently."""
    seen, out = set(), []
    for name in list(chosen["skills"]) + [n for n in re.split(r"[\s:]+", account_listing or "") if n]:
        if name not in seen:
            seen.add(name)
            out.append(name)
    return out
