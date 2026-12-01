#!/usr/bin/env -S python3 -I -B
# SPDX-License-Identifier: Apache-2.0
"""Stand the resident body next to the person who asked: the second half of /spawn near me (bin/sdlca-on-chat).

usage: near.py place <session> <sender>
  <session>  the name of the body's client session (sdlca-presence)
  <sender>   the Spawn user who asked, such as @alice
Prints one plain line that says what it did, and exits 0 when the body stands beside the sender and 1 when it could not be done.

A join puts a body at the world's arrival point, which can be far from where a person is playing. This reads the sender's position from the
client's own `players` list (the same list the client prints to anyone in the room: entity, name, position), then asks the client's `exec`
to stand the body's feet 1.5 m away, the way `sdlca-look --at` does (a run that saves nothing), and reads the position back with `where`.
If a wall or the world's own script keeps it from the first place, it tries the other three sides. It never prints what the client
prints, and it never touches the world's files.
"""
import math
import os
import re
import subprocess
import sys
import time

DISTANCE = 1.5
TOLERANCE = 1.0
SENDER = re.compile(r"^@{0,2}([A-Za-z0-9_.-]{1,64})$")
SESSION = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ROW = re.compile(r"^\s*(you\s+)?\((-?[0-9.]+), (-?[0-9.]+), (-?[0-9.]+)\)\s+player/\S+\s+“([^”]*)”(.*)$")
ROOM = re.compile(r"in the room with you:(.*)$", re.MULTILINE)
WITH_HANDLE = re.compile(r"([^,()]+?)\s*\(@{1,2}([A-Za-z0-9_.-]+)\)")
WHERE = re.compile(r"position: \((-?[0-9.]+), (-?[0-9.]+), (-?[0-9.]+)\)")


class NearError(Exception):
    pass


def display_names(text):
    """{handle (lower case): display name} from the line "in the room with you: Name (@handle), Name2 (@handle2), ..."."""
    names = {}
    found = ROOM.search(text)
    if found:
        for name, handle in WITH_HANDLE.findall(found.group(1)):
            names[handle.lower()] = name.strip()
    return names


def position_of(text, username):
    """The (x, y, z) of the player this user is. The body's own row, a builder's helper body (tagged helper) and a parked body are not people."""
    name = display_names(text).get(username.lower(), username)
    rows = []
    for line in text.splitlines():
        match = ROW.match(line)
        if not match:
            continue
        yours, x, y, z, shown, tail = match.groups()
        if yours or "tagged helper" in tail or "parked" in tail:
            continue
        if shown.strip().lower() == name.lower():
            try:
                rows.append((float(x), float(y), float(z)))
            except ValueError:
                continue
    if not rows:
        raise NearError("%s is not in the player list, so there is nobody to stand next to" % username)
    if len(rows) > 1:
        raise NearError("more than one player is called %s, so it cannot tell which one is meant" % name)
    return rows[0]


def candidates(pos, distance=DISTANCE):
    x, y, z = pos
    return [(x + distance, y, z), (x - distance, y, z), (x, y, z + distance), (x, y, z - distance)]


def source(target):
    x, y, z = target
    # The same run as sdlca-look --at: the body's feet, and the hold that a world can read to leave a body where it stands (state.lookHold).
    return ("ctx.self.feetPosition = { x: %.3f, y: %.3f, z: %.3f }; try { ctx.self.state.lookHold = ctx.now() } catch (e) {} return 1;" % (x, y, z))


def client(args, timeout):
    """One client call; its output is returned and never shown (it can hold credentials). None when it failed."""
    try:
        done = subprocess.run(["spawn", "client", *args], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def where(session):
    text = client(["where", "--name", session], 30)
    found = WHERE.search(text or "")
    return tuple(float(v) for v in found.groups()) if found else None


def place(session, sender, settle=1.5):
    """Returns (placed, line)."""
    match = SENDER.fullmatch(sender or "")
    if not match or not SESSION.fullmatch(session or ""):
        return False, "near me: the asker's name or the session name is not usable"
    username = match.group(1)
    text = client(["players", "--name", session], 30)
    if text is None:
        return False, "near me: could not read the player list (is the body still in the world?)"
    try:
        pos = position_of(text, username)
    except NearError as error:
        return False, "near me: " + str(error)
    for target in candidates(pos):
        for _ in range(2):
            if client(["exec", "--name", session, "-e", source(target)], 60) is None:
                continue
            time.sleep(settle)
            got = where(session)
            if got and math.dist(got, target) < TOLERANCE:
                return True, "near %s: stood at %.1f, %.1f, %.1f, about %.1f m from them" % (sender, got[0], got[1], got[2], math.dist(got, pos))
    return False, "near me: the body could not be stood next to %s (a wall or the world's own script kept moving it); it is at %s" % (
        sender, ("%.1f, %.1f, %.1f" % where(session)) if where(session) else "an unknown place")


def main(argv):
    if len(argv) != 4 or argv[1] != "place":
        sys.stderr.write("usage: near.py place <session> <sender>\n")
        return 2
    try:
        settle = min(10.0, max(0.0, float(os.environ.get("SDLCA_NEAR_SETTLE", "1.5"))))
    except ValueError:
        settle = 1.5
    ok, line = place(argv[2], argv[3], settle)
    print(line)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
