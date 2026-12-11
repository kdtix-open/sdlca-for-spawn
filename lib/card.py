#!/usr/bin/env -S python3 -I -B
# SPDX-License-Identifier: Apache-2.0
"""sdlca-card: write a Guild card file (guild-cards/<n>.json) with checked fields. Run through bin/sdlca-card (see its header).

Environment (set by bin/sdlca-card after load_account): OWNER, ACCOUNT, SPAWN_USERNAME, SDLCA_SPAWN_HOME.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route  # noqa: E402
from home import spawn_home  # noqa: E402

LIMITS = {"stem_song": 120, "step": 120, "eta": 40, "line": 200, "note": 600, "by": 80, "reason": 400, "unblock": 300, "spot_name": 28, "spot_do": 160}
MAX_STEPS, MAX_MEDIA, MAX_SPOTS = 12, 8, 8
MAX_PARTS, MAX_SONGS = 24, 3
STEM_PARTS = {"vocals", "backing vocals", "drums", "bass", "guitar", "keyboard", "percussion", "strings", "synth", "fx", "brass", "woodwinds", "instrumental"}
STEM_CLIP = re.compile(r"^/cdn/value\.[0-9a-f]{64}\.mp3$")
PIN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._'-]{0,39}$")
VERDICTS = {"good": "good", "pass": "good", "ok": "good", "sealed": "good", "needs-work": "needs work", "needs": "needs work", "bad": "needs work", "fail": "needs work"}
WORLD = re.compile(r"^@{1,2}[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
POINT = re.compile(r"^-?[0-9]{1,3}(\.[0-9]{1,3})?(,-?[0-9]{1,3}(\.[0-9]{1,3})?){2}$")
MEDIA = re.compile(r"^(/cdn/[A-Za-z0-9._/-]{1,280}|https://[A-Za-z0-9._~:/?#@!$&()*+,;=%-]{4,280})$")


class CardError(Exception):
    pass


def text(value, key, limit=None, required=False):
    limit = limit or LIMITS[key]
    value = (value or "").strip()
    if required and not value:
        raise CardError("%s is required" % key)
    if len(value) > limit:
        raise CardError("%s is %d characters; the board cuts it at %d, so say it in less" % (key, len(value), limit))
    if CONTROL.search(value):
        raise CardError("%s has a control character" % key)
    return value


def point(raw, key):
    if not POINT.fullmatch(raw or ""):
        raise CardError("%s must be x,y,z in world metres with no spaces, for example 0.6,24,-1.5" % key)
    x, y, z = (float(v) for v in raw.split(","))
    return {"x": x, "y": y, "z": z}


def parse(args, flags, repeat=()):
    """Options of the form --name value; a name in repeat may appear many times. Returns (options, positionals)."""
    opts, rest, i = {}, [], 0
    while i < len(args):
        a = args[i]
        if a in ("--push", "--all-done"):
            opts[a[2:]] = True
            i += 1
        elif a.startswith("--"):
            name = a[2:]
            if name not in flags and name not in repeat:
                raise CardError("unknown option %s" % a)
            if i + 1 >= len(args):
                raise CardError("%s needs a value" % a)
            if name in repeat:
                opts.setdefault(name, []).append(args[i + 1])
            elif name in opts:
                raise CardError("%s was given twice" % a)
            else:
                opts[name] = args[i + 1]
            i += 2
        else:
            rest.append(a)
            i += 1
    return opts, rest


def find_clone(address):
    owner, account = os.environ["OWNER"], os.environ.get("ACCOUNT") or os.environ["OWNER"]
    registry = route.read_registry(os.path.join(spawn_home(), "worlds.json"))
    world = route.world_by_address(address, owner, registry, account)
    if not world or not world.get("clone_path"):
        raise CardError("this account does not serve %s (or has no clone for it)" % address)
    clone = world["clone_path"]
    if not os.path.isdir(clone):
        raise CardError("the clone %s does not exist" % clone)
    return clone


def card_path(clone, n, make=False):
    folder = os.path.join(clone, "guild-cards")
    if os.path.islink(folder):
        raise CardError("guild-cards is a link; refusing")
    if make:
        os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "%s.json" % n)


def read_card(path):
    if os.path.islink(path):
        raise CardError("%s is a link; refusing" % path)
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as err:
        raise CardError("%s cannot be read as JSON (%s); fix or delete it first" % (path, err))
    return data if isinstance(data, dict) else {}


def write_card(path, card):
    temp = path + ".tmp"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(card, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(temp, path)


def steps_of(card):
    out = []
    for item in card.get("steps") or []:
        if isinstance(item, str):
            out.append({"t": item, "done": False})
        elif isinstance(item, dict) and isinstance(item.get("t"), str):
            out.append({"t": item["t"], "done": bool(item.get("done"))})
    return out


def need_doing(card, verb):
    if card.get("status") != "doing":
        raise CardError("%s is refused: the card file says status %r, not 'doing'. Push `doing` first, with your steps and an eta "
                        "(sdlca-card ... doing --step ... --eta ...). A card that skips the anvil is stamped as such." % (verb, card.get("status")))


def stems_from_file(clone, rel):
    """One song's stems for the card file, from a JSON file inside the clone: {song, mode, parts: [{part, take, audible, clip?}]}. Only these keys are kept,
    so nothing else in the file reaches the card. A clip is the /cdn/value.<sha256>.mp3 address `sdlca-asset` printed; no other link is accepted."""
    full = os.path.realpath(os.path.join(clone, rel))
    if not full.startswith(os.path.realpath(clone) + os.sep) or not os.path.isfile(full):
        raise CardError("--stems-file must be a file inside the clone")
    try:
        with open(full, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as err:
        raise CardError("--stems-file is not readable JSON: %s" % err)
    if not isinstance(data, dict) or data.get("mode") not in ("two", "twelve") or not isinstance(data.get("parts"), list):
        raise CardError("--stems-file must be {\"song\": \"<title>\", \"mode\": \"two\"|\"twelve\", \"parts\": [...]}")
    parts = data["parts"]
    if not 1 <= len(parts) <= MAX_PARTS:
        raise CardError("--stems-file lists 1 to %d parts (two takes of twelve is 24)" % MAX_PARTS)
    out = []
    for item in parts:
        if not isinstance(item, dict) or item.get("part") not in STEM_PARTS or item.get("take") not in (1, 2) or isinstance(item.get("take"), bool):
            raise CardError("each stem part needs a part name from Suno's list (%s) and take 1 or 2" % ", ".join(sorted(STEM_PARTS)))
        row = {"part": item["part"], "take": item["take"], "audible": item.get("audible") is True}
        if item.get("clip") is not None:
            if not isinstance(item["clip"], str) or not STEM_CLIP.fullmatch(item["clip"]):
                raise CardError("a stem clip must be the /cdn/value.<sha256>.mp3 address sdlca-asset printed, never a Suno link")
            row["clip"] = item["clip"]
        out.append(row)
    return {"song": text(data.get("song"), "stem_song", required=True), "mode": data["mode"], "parts": out}


def merge_stems(card, entry):
    """Put one song's stems into the card's `stems`: an object for one song, a list for several. The same song is replaced, and the keys the
    world's own form wrote on it (such as the near-silent choice) are kept; another song's entry is left alone."""
    old = card.get("stems")
    songs = [s for s in (old if isinstance(old, list) else [old] if isinstance(old, dict) else []) if isinstance(s, dict)]
    for index, song in enumerate(songs):
        if song.get("song") == entry["song"]:
            songs[index] = dict(song, **entry)
            break
    else:
        if len(songs) >= MAX_SONGS:
            raise CardError("a card holds the stems of at most %d songs" % MAX_SONGS)
        songs.append(entry)
    card["stems"] = songs[0] if len(songs) == 1 else songs


def spot_from_file(clone, rel):
    full = os.path.realpath(os.path.join(clone, rel))
    if not full.startswith(os.path.realpath(clone) + os.sep) or not os.path.isfile(full):
        raise CardError("--spot-file must be a file inside the clone")
    data = read_card(full)

    def pt(v):
        return isinstance(v, dict) and all(isinstance(v.get(k), (int, float)) and not isinstance(v.get(k), bool) for k in "xyz")

    spot = {}
    if pt(data.get("stand")):  # a Try Walk pin: stand is the feet; the point to look at is face, aimAt, or a crosshair pin's own x, y, z
        feet = data["stand"]
        face = data["face"] if pt(data.get("face")) else data["aimAt"] if pt(data.get("aimAt")) else data if data.get("kind") == "crosshair" and pt(data) else None
        if face is None:
            raise CardError("%s has a place to stand but no point to look at" % rel)
        spot.update({k: feet[k] for k in "xyz"})
        spot["face"] = {k: face[k] for k in "xyz"}
    else:
        if not pt(data):
            raise CardError("%s has no x, y, z" % rel)
        spot.update({k: data[k] for k in "xyz"})
    for key in ("face", "stand", "eye"):
        v = data.get(key)
        if isinstance(v, dict) and all(isinstance(v.get(k), (int, float)) for k in "xyz"):
            spot[key] = {k: v[k] for k in "xyz"}
    if isinstance(data.get("look"), dict) and all(isinstance(data["look"].get(k), (int, float)) for k in ("yaw", "pitch")):
        spot["look"] = {"yaw": data["look"]["yaw"], "pitch": data["look"]["pitch"]}
    for key in ("target",):
        if isinstance(data.get(key), str) and data[key]:
            spot[key] = data[key][:200]
    if data.get("aim"):
        spot["aim"] = 1
    label = data.get("n") if isinstance(data.get("n"), str) else data.get("name") if isinstance(data.get("name"), str) else "spot"
    spot["n"] = text(label[:28], "spot_name")
    spot["do"] = text(data.get("do") if isinstance(data.get("do"), str) else "", "spot_do")
    return spot


STATUS_VERBS = ("doing", "step-done", "lamp", "try", "blocked")  # the pushes that move or describe the card's status: the holder's


def person(name):
    """A Spawn name as the board writes it, compared the same way everywhere: no leading @, lower case."""
    return re.sub(r"^@+", "", (name or "").strip().split(" ")[0]).lower() if (name or "").strip() else ""


def card_roles(clone, n):
    """{"holder": name, "prover": name} read from the header of the card's notes file (guild-cards/<n>.notes.md), where the board writes
    `status: ... · assigned: <holder> · prover: <name>`. A role the header does not name is missing: then nobody is blocked, because the
    tool cannot know."""
    try:
        with open(os.path.join(clone, "guild-cards", "%s.notes.md" % n), encoding="utf-8", errors="replace") as handle:
            head = handle.read(3000)
    except OSError:
        return {}
    roles = {}
    for line in head.splitlines()[:8]:
        for part in line.split("\u00b7"):
            key, sep, value = part.partition(":")
            key = key.strip().lower()
            if not sep or key not in ("assigned", "holder", "prover") or not person(value):
                continue
            if key == "prover":
                roles["prover"] = person(value)
            elif key == "holder" or "holder" not in roles:
                roles["holder"] = person(value)  # an explicit holder line beats assigned
    return roles


def guard_role(clone, n, verb):
    """The one guard the Spawn side asks for: a prover never pushes the card's status. Everything else a prover can do stays on."""
    if verb not in STATUS_VERBS:
        return
    roles = card_roles(clone, n)
    me = person(os.environ.get("SPAWN_USERNAME", ""))
    if me and roles.get("prover") == me and roles.get("holder") != me:
        raise CardError("you're the prover on #%s: status pushes go to the holder (%s). Your own push on this card is the verdict: use proof, or write what you fixed in its note"
                        % (n, roles.get("holder") or "its holder"))


def run(argv):
    if len(argv) < 3:
        raise CardError("usage: <@owner/world> <n> <verb> ...")
    address, n, verb, rest = argv[0], argv[1], argv[2], argv[3:]
    if not WORLD.fullmatch(address):
        raise CardError("the world must look like @owner/world")
    if not re.fullmatch(r"[1-9][0-9]{0,5}", n):
        raise CardError("the card number must be a whole number, for example 45")
    clone = find_clone(address)
    path = card_path(clone, n)
    card = read_card(path)
    by = "@@" + os.environ.get("SPAWN_USERNAME", "agent")
    guard_role(clone, n, verb)
    push = False
    if verb == "show":
        print(json.dumps(card, indent=2, ensure_ascii=False) if card else "(no card file yet for #%s)" % n)
        return 0
    if verb == "doing":
        o, extra = parse(rest, {"eta"}, {"step"})
        push = bool(o.get("push"))
        if extra:
            raise CardError("unexpected %s" % extra)
        wanted = [text(s, "step", required=True) for s in o.get("step", [])]
        if len(wanted) > MAX_STEPS:
            raise CardError("%d steps; the board keeps %d, so group them" % (len(wanted), MAX_STEPS))
        old = {s["t"]: s["done"] for s in steps_of(card)}
        steps = [{"t": t, "done": old.get(t, False)} for t in wanted] if wanted else steps_of(card)
        if not steps:
            raise CardError("doing needs at least one --step: your own to-do for this card (the board draws it as a progress bar)")
        eta = text(o["eta"], "eta") if "eta" in o else card.get("eta", "")
        stems = card.get("stems")
        card = {"status": "doing", "by": by, "steps": steps}
        if eta:
            card["eta"] = eta
        if stems:
            card["stems"] = stems  # the stems of a song card are state the world's form and the agent share: starting work again must not drop them
    elif verb == "step-done":
        o, extra = parse(rest, set())
        push = bool(o.get("push"))
        if len(extra) != 1:
            raise CardError("usage: step-done \"<step text or its number>\"")
        need_doing(card, "step-done")
        steps = steps_of(card)
        which = extra[0].strip()
        hit = [i for i, s in enumerate(steps) if s["t"] == which] or ([int(which) - 1] if which.isdigit() and 1 <= int(which) <= len(steps) else [])
        if not hit:
            raise CardError("no step %r; the steps are: %s" % (which, "; ".join("%d. %s" % (i + 1, s["t"]) for i, s in enumerate(steps))))
        steps[hit[0]]["done"] = True
        card["steps"], card["by"] = steps, by
    elif verb == "try":
        o, extra = parse(rest, {"line", "note", "spot-file", "spot", "face", "spot-name", "spot-do", "stems-file"}, {"media"})
        push = bool(o.get("push"))
        if extra:
            raise CardError("unexpected %s" % extra)
        need_doing(card, "try")
        card["try"] = text(o.get("line"), "line", required=True)
        if o.get("note"):
            card["note"] = text(o["note"], "note")
        media = o.get("media", [])
        if len(media) > MAX_MEDIA or any(not MEDIA.fullmatch(m) for m in media):
            raise CardError("--media takes at most %d links, each /cdn/... or https://..." % MAX_MEDIA)
        if media:
            card["media"] = media
        spots = []
        if "spot-file" in o:
            spots.append(spot_from_file(clone, o["spot-file"]))
        elif "spot" in o:
            spot = dict(point(o["spot"], "--spot"), n=text(o.get("spot-name", "spot"), "spot_name"), do=text(o.get("spot-do", ""), "spot_do"))
            if "face" in o:
                spot["face"] = point(o["face"], "--face")
            spots.append(spot)
        if spots:
            card["spots"] = spots[:MAX_SPOTS]
        if "stems-file" in o:
            merge_stems(card, stems_from_file(clone, o["stems-file"]))
        steps = steps_of(card)
        open_steps = [s["t"] for s in steps if not s["done"]]
        if open_steps and not o.get("all-done"):
            raise CardError("%d step(s) are not marked done (%s). The board flags a card sent to proof with unticked steps. Tick each with "
                            "`step-done`, or pass --all-done if every one is really finished." % (len(open_steps), "; ".join(open_steps)))
        if steps:
            card["steps"] = [{"t": s["t"], "done": True} for s in steps]  # the whole list, every step done, in the same push as try
        if card.pop("lamp", None) is not None and "lamp" not in (card.get("note") or "").lower():
            raise CardError("the lamp was lit for this look, so the note must say it was in the shot (the lamp is evidence gear, not the build); "
                            "add it to --note, for example \"the lamp was lit for this shot\"")
        card["status"], card["by"] = "try", by
        card.pop("blockedBy", None), card.pop("reason", None), card.pop("unblock", None)
    elif verb == "blocked":
        o, extra = parse(rest, {"reason", "by", "unblock"})
        push = bool(o.get("push"))
        if extra:
            raise CardError("unexpected %s" % extra)
        need_doing(card, "blocked")
        card["status"], card["by"] = "blocked", by
        card.pop("lamp", None)
        card["reason"] = text(o.get("reason"), "reason", required=True)
        card["blockedBy"] = text(o.get("by", ""), "by")
        card["unblock"] = text(o.get("unblock", ""), "unblock")
    elif verb == "lamp":
        # Savi's lamp for a look at an unlit target: a "lamp" in a card push lights a lantern at the pin's aimed point (the board reads it on any
        # push, whatever the status; the try push puts it away). true, a pin name (read from the card's pins) or a point with a time.
        o, extra = parse(rest, {"for"})
        push = bool(o.get("push"))
        if len(extra) != 1:
            raise CardError("usage: lamp <pin name | on | x,y,z> [--for <20-600 seconds, with x,y,z>] [--push]")
        need_doing(card, "lamp")
        what = extra[0].strip()
        seconds = None
        if "for" in o:
            if not re.fullmatch(r"[0-9]{2,3}", o["for"]) or not 20 <= int(o["for"]) <= 600:
                raise CardError("--for is a whole number of seconds from 20 to 600")
            seconds = int(o["for"])
        if what.lower() in ("on", "true"):
            lamp = True
        elif POINT.fullmatch(what):
            x, y, z = (float(v) for v in what.split(","))
            lamp = {"x": x, "y": y, "z": z}
            if seconds:
                lamp["for"] = seconds
            seconds = None
        elif PIN.fullmatch(what):
            lamp = what
        else:
            raise CardError("lamp takes on, the name of one of the card's pins, or a point x,y,z in world metres")
        if seconds:
            raise CardError("--for goes with an x,y,z point; on and a pin name use the board's own time")
        card["lamp"], card["by"] = lamp, by
    elif verb == "proof":
        # A verdict from the card's named prover. The board takes ONLY by, proof, note and media in this file and applies it once, only while
        # the card is Awaiting Proof (try); it must not carry a status. Good needs a picture (media); needs work needs a note.
        o, extra = parse(rest, {"note"}, {"media"})
        push = bool(o.get("push"))
        if len(extra) != 1 or extra[0].strip().lower() not in VERDICTS:
            raise CardError("usage: proof good|needs-work [--note \"<text>\"] [--media <url>]... [--push]")
        proof = VERDICTS[extra[0].strip().lower()]
        if card.get("status") != "try":
            raise CardError("the board takes a verdict only while the card is Awaiting Proof (status try); this card file says %r" % card.get("status"))
        note = text(o.get("note"), "note", required=(proof == "needs work"))
        media = o.get("media", [])
        if len(media) > MAX_MEDIA or any(not MEDIA.fullmatch(m) for m in media):
            raise CardError("--media takes at most %d links, each /cdn/... or https://..." % MAX_MEDIA)
        if proof == "good" and not media:
            raise CardError("a good verdict needs a picture: upload it (sdlca-asset) and pass --media <link>")
        card = {"by": by, "proof": proof}
        if note:
            card["note"] = note
        if media:
            card["media"] = media
    else:
        raise CardError("unknown verb %r (doing, step-done, lamp, try, blocked, proof, show)" % verb)
    write_card(card_path(clone, n, make=True), card)
    label = card["status"] if "status" in card else "proof " + card["proof"]
    print("wrote guild-cards/%s.json: %s" % (n, label))
    if verb == "lamp":
        print("note: the lantern lights about 6 seconds after the push lands: wait, then look from the pin's stand. Say in the note of your try that the lamp was in the shot.")
    if push:
        git = ["git", "-C", clone]
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        rel = "guild-cards/%s.json" % n
        for cmd in (git + ["add", "--", rel], git + ["commit", "-q", "--only", "-m", "card #%s: %s (sdlca-card)" % (n, label), "--", rel], git + ["push", "-q", "origin", "HEAD"]):
            done = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=120)
            if done.returncode != 0 and cmd[3] != "commit":
                raise CardError("git %s failed: %s" % (cmd[3], (done.stderr or done.stdout).strip()[:300]))
            if done.returncode != 0:
                print("note: nothing new to commit (the file is the same as the last push)")
        print("pushed")
    return 0


def main():
    try:
        return run(sys.argv[1:])
    except CardError as err:
        sys.stderr.write("sdlca-card: %s\n" % err)
        return 1
    except (OSError, subprocess.TimeoutExpired) as err:
        sys.stderr.write("sdlca-card: %s\n" % err)
        return 1


if __name__ == "__main__":
    sys.exit(main())
