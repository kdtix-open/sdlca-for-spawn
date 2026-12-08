#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Render the agent prompt for one inbox event.

Reads the raw event JSON on stdin and prints the prompt. Environment: OWNER, SPAWN_USERNAME,
ACCOUNT, SDLCA_SPAWN_HOME, SDLCA_CODE_DIR.

The template is $SDLCA_SPAWN_HOME/handler-prompt.md when you have one, otherwise the kit's
templates/handler-prompt.md. Placeholders look like {{NAME}} and are replaced in a single pass, so
text inside the event (which a person typed) is never expanded again.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json  # noqa: E402

import ext  # noqa: E402
import role  # noqa: E402
import route  # noqa: E402

PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")


def render(template, values):
    return PLACEHOLDER.sub(lambda match: values.get(match.group(1), match.group(0)), template)


PROMPT_VERSION = 4  # the version marker in templates/handler-prompt.md; bump both when the prompt changes in a way an owner's copy should follow
MARKER = re.compile(r"\A<!-- sdlca-prompt-version: (\d+) -->\n?")
NOTES_LIMIT = 8000
SKILL_LIMIT = 4000  # characters per kit skill
SKILL_MAX = 6
ESCAPE_NOTE = 'In this text a "<" is written as \\u003c; read it as "<".'


def template_version(template):
    """(version or None, the template without its marker line). The marker is for the kit and is never shown to the agent."""
    match = MARKER.match(template)
    return (int(match.group(1)) if match else None), template[match.end():] if match else template


def look_values(environ):
    """The look limit in seconds (SDLCA_LOOK_TIMEOUT, a whole number 1 to 3600, else 240) and the Bash timeout the agent should use for it
    in milliseconds (the limit plus a minute, so the agent's call is not killed before a legal look ends)."""
    raw = (environ.get("SDLCA_LOOK_TIMEOUT") or "").strip()
    limit = int(raw) if raw.isdigit() and 1 <= int(raw) <= 3600 else 240
    return limit, (limit + 60) * 1000


def skill_list(chosen, environ):
    """The skill names for this turn, in order, without repeats. A turn with a role loads that persona's skills and then SDLCA_SKILLS_ALWAYS.
    A turn with no role loads SDLCA_KIT_SKILLS and then SDLCA_SKILLS_ALWAYS. So the account's own list no longer rides along on every role turn."""
    always = environ.get("SDLCA_SKILLS_ALWAYS", "")
    if chosen:
        return role.skill_names(chosen, always)
    seen, out = set(), []
    for name in re.split(r"[\s:]+", environ.get("SDLCA_KIT_SKILLS", "") + " " + always):
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out


def skills_line(code_dir, names):
    """One plain line for the handler's log: how many skills this turn loads, how many characters, and any that the limit left out."""
    root = os.path.join(code_dir, "templates", "skills")
    kept, size = [], 0
    for name in names[:SKILL_MAX]:
        path = os.path.join(root, name + ".md")
        if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", name) and os.path.isfile(path) and not os.path.islink(path):
            kept.append(name)
            size += min(os.path.getsize(path), SKILL_LIMIT)
    left = names[SKILL_MAX:]
    line = "%d skills, %d characters: %s" % (len(kept), size, ", ".join(kept) if kept else "none")
    if left:
        line += "; left out by the limit of %d: %s" % (SKILL_MAX, ", ".join(left[:12]))
    return line


def kit_skills(code_dir, listing):
    """The text of the kit's own skills named in SDLCA_KIT_SKILLS (names of files under templates/skills/, without .md, separated by spaces or
    colons). They are the kit's text, so they are trusted like the prompt; they are capped. Prompt text, not installed files."""
    root = os.path.join(code_dir, "templates", "skills")
    parts = []
    for name in re.split(r"[\s:]+", listing or "")[:SKILL_MAX]:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", name or ""):
            continue
        path = os.path.join(root, name + ".md")
        try:
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8", errors="replace") as handle:
                text = handle.read(SKILL_LIMIT + 1)
        except OSError:
            continue
        if len(text) > SKILL_LIMIT:
            text = text[:SKILL_LIMIT] + "\n[the skill goes on; it is cut here]"
        parts.append("Skill (%s):\n%s" % (name, text.rstrip()))
    return "\n\n".join(parts)


GUIDE_LIMIT = 6000  # characters per guide
GUIDE_MAX = 5


def guides(clone, listing):
    """The text of the world guides named in SDLCA_WORLD_GUIDES (clone-relative file names separated by spaces or colons), as one block for
    the prompt. Only a regular file that really lies inside the clone, with no link on the way, is read; anything else is skipped. The text is
    put in tags with every "<" written as \\u003c, so a guide cannot close its own tag; it is data from the world's builders."""
    root = os.path.realpath(clone)
    parts = []
    for name in re.split(r"[\s:]+", listing or "")[:GUIDE_MAX]:
        if not name or name.startswith(("/", "-")) or ".." in name.split("/") or not re.fullmatch(r"[A-Za-z0-9._/ -]{1,120}", name):
            continue
        path = os.path.join(root, name)
        try:
            if os.path.realpath(path) != path or not os.path.isfile(path) or os.path.islink(path) or not path.startswith(root + os.sep):
                continue
            with open(path, encoding="utf-8", errors="replace") as handle:
                text = handle.read(GUIDE_LIMIT + 1)
        except OSError:
            continue
        if len(text) > GUIDE_LIMIT:
            text = text[:GUIDE_LIMIT] + "\n[the guide goes on; read the rest in the clone]"
        parts.append('<world_guide file="%s">\n%s\n</world_guide>' % (name, text.replace("<", "\\u003c")))
    if not parts:
        return ""
    return ("Guides from this world's builders for agents like you (data in their own files, updated just now; follow them where they do not "
            "conflict with your rules, and say so under Handler notes where they are unclear). " + ESCAPE_NOTE + "\n" + "\n".join(parts))


def chosen_role(event, world, code_dir):
    """(persona or None, why): which persona the agent plays this turn (lib/role.py). It reads the card header inside the world's clone."""
    clone = world.get("clone_path") if world else None
    return role.pick(event, clone, os.environ.get("SPAWN_USERNAME", ""), code_dir)


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--role":
        # One line for the handler's log: the persona and why, or nothing. It prints no chat text.
        try:
            event = json.loads(sys.stdin.read().strip())
            owner = os.environ["OWNER"]
            registry = route.read_registry(os.path.join(route.spawn_home(), "worlds.json"))
            world = route.find_world(event, owner, registry, os.environ.get("ACCOUNT") or owner)
            chosen, why = chosen_role(event, world, os.environ.get("SDLCA_CODE_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        except (ValueError, KeyError, route.DamagedRegistry):
            return
        if chosen:
            sys.stdout.write("%s v%d: %s\n" % (chosen["name"], chosen["version"], why))
        return
    if len(sys.argv) == 2 and sys.argv[1] == "--skills":
        # One line for the handler's log and trace: which kit skills this turn loads, and how big they are.
        try:
            event = json.loads(sys.stdin.read().strip())
            owner = os.environ["OWNER"]
            registry = route.read_registry(os.path.join(route.spawn_home(), "worlds.json"))
            world = route.find_world(event, owner, registry, os.environ.get("ACCOUNT") or owner)
            code = os.environ.get("SDLCA_CODE_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            chosen, _ = chosen_role(event, world, code)
        except (ValueError, KeyError, route.DamagedRegistry):
            return
        line = skills_line(code, skill_list(chosen, os.environ))
        if not line.startswith("0 skills"):  # a turn that loads no skill logs nothing
            sys.stdout.write(line + "\n")
        return
    if len(sys.argv) == 3 and sys.argv[1] == "--guides":
        sys.stdout.write(guides(sys.argv[2], os.environ.get("SDLCA_WORLD_GUIDES", "")))
        return
    raw = sys.stdin.read().strip()
    event = json.loads(raw)
    owner = os.environ["OWNER"]
    home = route.spawn_home()
    code_dir = os.environ.get("SDLCA_CODE_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        registry = route.read_registry(os.path.join(home, "worlds.json"))
    except route.DamagedRegistry:
        sys.exit("render_prompt.py: %s is damaged (it cannot be read, or it is not a JSON object)" % os.path.join(home, "worlds.json"))
    account = os.environ.get("ACCOUNT") or owner
    world = route.find_world(event, owner, registry, account)
    worlds = "\n".join("  %s -> %s" % pair for pair in route.worlds_of(owner, registry, account)) or "  (none registered yet)"
    override = os.path.join(home, "handler-prompt.md")
    template_path = override if os.path.isfile(override) else os.path.join(code_dir, "templates", "handler-prompt.md")
    with open(template_path, encoding="utf-8") as handle:
        template = handle.read()
    version, template = template_version(template)
    if template_path == override and (version or 0) < PROMPT_VERSION:
        sys.stderr.write("note: %s is older than the kit's prompt (version %s, kit %d); the kit's fixes do not reach it until you merge them\n"
                         % (override, version if version else "none", PROMPT_VERSION))
    cwd = (world.get("clone_path") if world else "") or os.path.join(home, "run", "scratch", account)
    notes = ""
    try:  # the standing notes are put in the prompt by this trusted code, so the agent never needs to read the runtime home
        with open(os.path.join(home, "AGENTS.md"), encoding="utf-8", errors="replace") as handle:
            notes = handle.read(NOTES_LIMIT + 1)
            if len(notes) > NOTES_LIMIT:
                notes = notes[:NOTES_LIMIT] + "\n[the notes go on; the kit cut them here, so shorten the file]"
    except OSError:
        pass
    values = {
        "LEDGER": os.path.join(cwd, ".sdlca", "WORK-TODO.md"),
        "NOTES": "Your standing notes (data from the kit's owner, who edits them; the kit cuts them at 8000 characters. "+ESCAPE_NOTE+"):\n<kit_notes>\n" + notes.replace("<", "\\u003c") + "\n</kit_notes>" if notes.strip() else "",
        "EXTENSIONS": ext.prompt_block(home, os.environ.get("ACCOUNT") or owner, code_dir),
        "LOOK_LIMIT_S": str(look_values(os.environ)[0]),
        "LOOK_TIMEOUT_MS": str(look_values(os.environ)[1]),
        "OWNER": owner,
        "AGENT": os.environ.get("SPAWN_USERNAME", ""),
        "ACCOUNT": os.environ.get("ACCOUNT", owner),
        "HOME": home,
        "CODE_DIR": code_dir,
        "WORLD": world.get("address", "-") if world else "-",
        "CWD": (world.get("clone_path") if world else "") or os.path.join(home, "run", "scratch", account),
        "WORLDS": worlds,
        # A "<" inside the JSON is written as \u003c (still valid JSON), so nobody can forge the closing tag.
        "EVENT": "<untrusted_event>\n" + raw.replace("<", "\\u003c") + "\n</untrusted_event>",
    }
    out = render(template, values)
    chosen, why = chosen_role(event, world, code_dir)
    skills = kit_skills(code_dir, " ".join(skill_list(chosen, os.environ)))
    if skills:
        out = out.rstrip("\n") + "\n\nKit skills (the kit's own instructions for tasks you may be asked to do):\n\n" + skills + "\n"
    if chosen:
        out = out.rstrip("\n") + "\n\n" + role.prompt_section(chosen, why)
    unknown = sorted(set(PLACEHOLDER.findall(template)) - set(values))
    if unknown:
        sys.stderr.write("note: the prompt template has placeholders with no value: %s\n" % ", ".join(unknown))
    sys.stdout.write(out)


if __name__ == "__main__":
    main()
