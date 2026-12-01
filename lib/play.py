#!/usr/bin/env -S python3 -I -B
# SPDX-License-Identifier: Apache-2.0
"""Steps for proofing a HUD plate like a player: the step file, and the click latch the owner switches in the account's env file.

Run through bin/sdlca-look --steps (see its header). Nothing here opens a browser or the network.

usage: play.py prepare <steps-file>     (environment: the SDLCA_PLAY_* settings, read from the account's env file by the caller)
           prints the checked plan as JSON ({"steps": [...], "policy": {...}}), or says why not and exits 1
       play.py policy
           prints the click latch as set now: one line, "<mode>; never: <words>" (sdlca-doctor shows it)
       play.py report <plan.json> <report.json> <picture-prefix>
           prints one plain line per step from the runner's report (lib/steps.mjs), and exits 6 when a step failed

A step file is one step per line, `#` starts a comment. The verbs, and nothing else:
  press <key>             a key such as Shift+/ , P , Escape , F2 (only Shift and Alt may be combined with it)
  press-to-show <key> <text>   press the key only if the text is NOT on screen, then check that it is (opens a plate whatever state the
                          last run left it in: a toggle key pressed on an open plate would shut it)
  press-to-hide <key> <text>   the reverse: press only if the text is on screen, then check that it is gone
  free-cursor             let go of the pointer lock, so that the next click reaches the page
  wait <seconds>          0.1 to 10 seconds, at most 30 seconds in all
  click-text <label>      click the one visible control whose text, title or data-sdlca name is that label
  expect-text <label>     the label is visible somewhere on the page (a failed expect is a result, not an error)
  expect-gone <label>     the label is NOT visible on the page
  expect-name <name>      a visible control has that data-sdlca name
  shot                    a picture of the page now
There is no verb that types text, so nothing can be written into a chat box or a form.

The click latch (the owner's switch, in accounts/<account>/env; nothing else can set it):
  SDLCA_PLAY_CLICKS      guarded (the default) | any | none
                         guarded: a click is refused when the control's text, title, aria-label or data-sdlca name holds a word of the
                         never list. any: no latch, every click is allowed. none: no click at all (keys and pictures only).
                         Anything else counts as guarded.
  SDLCA_PLAY_NEVER_CLICK a comma-separated list that REPLACES the built-in never list (empty or unset: the built-in one)
  SDLCA_PLAY_ALLOW_CLICK a comma-separated list of never-list words to take off it for this account
  SDLCA_PLAY_NAMED       name (the default) | text. A control that the world gave a data-sdlca name is judged by that name alone (hyphens and
                         underscores read as spaces), because a world's builders name the controls that are safe to press and leave the risky
                         ones unnamed, and a safe row can carry any words of its own (a card's title). text: judge every control by all its text.
A word matches inside a longer one and is not case sensitive, so the latch errs on the side of refusing.
"""
import json
import os
import re
import stat
import sys

MAX_STEPS = 20
MAX_WAIT_EACH, MAX_WAIT_ALL = 10.0, 30.0
MAX_LABEL = 80
MAX_WORDS = 40
MODES = ("guarded", "any", "none")
# Savi's never-list for the Guildwork plates: a click on any of these moves a card, pays someone or posts in someone's name.
DEFAULT_NEVER = ("good", "needs work", "swap prover", "add prover", "remove prover", "assign", "reopen", "send", "pin here")
KEY = re.compile(r"^(?:(?:Shift|Alt)\+)*(?:[A-Za-z0-9]|[/\[\],.;'\-=`\\]|Escape|Enter|Tab|Space|Slash|BracketLeft|BracketRight|Backquote|Minus|Equal|Comma|Period|"
                 r"Digit[0-9]|Key[A-Z]|F(?:[1-9]|1[0-2])|Arrow(?:Up|Down|Left|Right))$")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class PlayError(Exception):
    pass


def words(raw):
    """The words of a comma-separated setting: trimmed, lower case, no empty ones, none longer than MAX_LABEL."""
    out = []
    for part in (raw or "").split(","):
        part = " ".join(part.split()).lower()
        if part and len(part) <= MAX_LABEL and not CONTROL.search(part) and part not in out:
            out.append(part)
    return out[:MAX_WORDS]


def policy_from_env(env):
    """The click latch from the account's settings: {"mode", "never"}. Never raises: a value it does not know is the safe one."""
    mode = (env.get("SDLCA_PLAY_CLICKS") or "guarded").strip().lower()
    if mode not in MODES:
        mode = "guarded"
    never = words(env.get("SDLCA_PLAY_NEVER_CLICK")) or list(DEFAULT_NEVER)
    allowed = set(words(env.get("SDLCA_PLAY_ALLOW_CLICK")))
    named = "text" if (env.get("SDLCA_PLAY_NAMED") or "name").strip().lower() == "text" else "name"
    return {"mode": mode, "never": [w for w in never if w not in allowed], "named": named}


def refused_by_latch(policy, *texts, name=""):
    """The never-list word that a control's text holds, or None when the click may go ahead. A control with a data-sdlca name is judged by the
    name alone unless the owner asked for text (SDLCA_PLAY_NAMED=text)."""
    if policy["mode"] == "any":
        return None
    if policy["mode"] == "none":
        return "SDLCA_PLAY_CLICKS=none (no clicks)"
    if name and policy.get("named", "name") == "name":
        texts = (re.sub(r"[-_]+", " ", name),)
    low = [" ".join(str(t).split()).lower() for t in texts if t]
    for word in policy["never"]:
        if any(word in t for t in low):
            return word
    return None


def label(raw, verb, number):
    value = " ".join(raw.split())
    if not value:
        raise PlayError("step %d: %s needs a label" % (number, verb))
    if len(value) > MAX_LABEL or CONTROL.search(value):
        raise PlayError("step %d: the label is longer than %d characters or has a control character" % (number, MAX_LABEL))
    return value


def parse_steps(text, policy):
    steps, waited = [], 0.0
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        verb, _, arg = line.partition(" ")
        arg = arg.strip()
        step = {"verb": verb, "n": len(steps) + 1, "line": number}
        if verb in ("free-cursor", "shot"):
            if arg:
                raise PlayError("line %d: %s takes nothing after it" % (number, verb))
        elif verb == "press":
            if not KEY.fullmatch(arg):
                raise PlayError("line %d: press takes one key such as Shift+/ , P , Escape or F2 (only Shift and Alt may be combined), not %r" % (number, arg[:40]))
            step["arg"] = arg
        elif verb in ("press-to-show", "press-to-hide"):
            key, _, text = arg.partition(" ")
            if not KEY.fullmatch(key):
                raise PlayError("line %d: %s takes a key such as Shift+/ and then the text that shows the plate is open, not %r" % (number, verb, arg[:40]))
            step["arg"] = arg
            step["key"], step["label"] = key, label(text, verb, number)
        elif verb == "wait":
            try:
                seconds = float(arg)
            except ValueError:
                raise PlayError("line %d: wait takes a number of seconds" % number)
            if not 0.1 <= seconds <= MAX_WAIT_EACH:
                raise PlayError("line %d: wait takes 0.1 to %g seconds" % (number, MAX_WAIT_EACH))
            waited += seconds
            if waited > MAX_WAIT_ALL:
                raise PlayError("line %d: the waits add up to more than %g seconds" % (number, MAX_WAIT_ALL))
            step["arg"] = seconds
        elif verb in ("click-text", "expect-text", "expect-gone", "expect-name"):
            step["arg"] = label(arg, verb, number)
            if verb == "click-text":
                hit = refused_by_latch(policy, step["arg"])
                if hit:
                    raise PlayError("line %d: click-text %r is refused before anything is opened: it holds %r (SDLCA_PLAY_CLICKS=%s; the owner changes this in the account's env file)"
                                    % (number, step["arg"], hit, policy["mode"]))
        else:
            raise PlayError("line %d: %r is not a step (press, press-to-show, press-to-hide, free-cursor, wait, click-text, expect-text, expect-gone, expect-name, shot)" % (number, verb[:30]))
        steps.append(step)
        if len(steps) > MAX_STEPS:
            raise PlayError("more than %d steps; split the proof in two" % MAX_STEPS)
    if not steps:
        raise PlayError("the step file has no steps")
    return steps


def read_plain(path):
    try:
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode) or info.st_size > 16384:
            raise PlayError("the step file must be a plain file of at most 16 KB")
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as error:
        raise PlayError("cannot read the step file: %s" % (getattr(error, "strerror", None) or type(error).__name__))


def prepare(path, env):
    policy = policy_from_env(env)
    return {"steps": parse_steps(read_plain(path), policy), "policy": policy}


def report_lines(plan, report, prefix):
    """(lines, ok): one line per step. (The caller places the pictures, as <prefix>-<step number>.png.)"""
    by_n = {r.get("n"): r for r in report.get("steps", []) if isinstance(r, dict)}
    lines, ok = [], True
    for step in plan["steps"]:
        got = by_n.get(step["n"])
        arg = (" " + str(step["arg"])) if "arg" in step else ""
        if got is None:
            lines.append("step %d %s%s: not run" % (step["n"], step["verb"], arg))
            ok = False
            continue
        detail = " ".join(str(got.get("detail", "")).split())[:200]
        lines.append("step %d %s%s: %s%s" % (step["n"], step["verb"], arg, "ok" if got.get("ok") else "FAILED", (" (" + detail + ")") if detail else ""))
        ok = ok and bool(got.get("ok"))
    return lines, ok


def main(argv):
    try:
        if len(argv) == 3 and argv[1] == "prepare":
            print(json.dumps(prepare(argv[2], os.environ)))
            return 0
        if len(argv) == 2 and argv[1] == "policy":
            policy = policy_from_env(os.environ)
            print("%s; never: %s; controls with a data-sdlca name are judged by %s" % (policy["mode"], ", ".join(policy["never"]) or "(nothing)", "their name" if policy["named"] == "name" else "all their text"))
            return 0
        if len(argv) == 5 and argv[1] == "report":
            with open(argv[2], encoding="utf-8") as handle:
                plan = json.load(handle)
            with open(argv[3], encoding="utf-8") as handle:
                report = json.load(handle)
            lines, ok = report_lines(plan, report, argv[4])
            settle = report.get("settle") if isinstance(report.get("settle"), dict) else None
            if settle:
                seconds = float(settle.get("ms", 0)) / 1000.0 if isinstance(settle.get("ms"), (int, float)) else 0.0
                lines.insert(0, ("the page was drawing quickly after %.0f s" % seconds) if settle.get("settled") else
                             ("the page was still drawing slowly after %.0f s: a picture now may fail, and the client may drop the eye (it gives a frame 2 s)" % seconds))
            print("\n".join(lines))
            return 0 if ok else 6
        sys.stderr.write("usage: play.py prepare <steps-file> | play.py policy | play.py report <plan.json> <report.json> <picture-prefix>\n")
        return 2
    except PlayError as error:
        sys.stderr.write("sdlca-look: %s\n" % error)
        return 1
    except (OSError, ValueError) as error:
        sys.stderr.write("sdlca-look: %s\n" % error)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
