# SPDX-License-Identifier: Apache-2.0
"""lib/near.py: find the asker in the client's player list and stand the resident body next to them. A fake `spawn` stands in for the client."""
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest

import helpers

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
import near  # noqa: E402

# What the real client printed for a room with the asker, the agent's own body and a builder's helper (the numbers are the real ones).
PLAYERS = """       (-0.6, 23.6, -9.2)      player/c_actor:pa_3c0436e789a938ed1878c0910fd9b383  “lanthief”
  you  (104.5, 21.5, 30.7)     player/c_actor:pa_9d779eedd647019f61525ae14f10cb50  “sdlca”
       (3.6, 23.6, 6.4)        player/c_actor:pa_b38fc353f7f17fab7cf5e2300e2a5ebf  “lanthief's Savi”  (tagged helper: a builder's body, not in world.players)  (parked: no socket drives this body)
  Spawn's server runs this room's programs on the places no person's tab runs: it has no body and is no player
around you:
  in the room with you: lanthief (@lanthief), lanthief's Savi
  said here before you came:
    lanthief (@lanthief) said "@@sdlca_spawn /spawn" to you  [line 248]
"""

FAKE = r'''#!/usr/bin/env python3
import json, os, re, sys
state = os.environ["FAKE_STATE"]
args = sys.argv[1:]
with open(state + ".log", "a") as log:
    log.write(" ".join(args[:3]) + "\n")
if args[:2] == ["client", "players"]:
    if os.environ.get("FAKE_NO_PLAYERS"):
        sys.exit(1)
    sys.stdout.write(open(os.environ["FAKE_PLAYERS"], encoding="utf-8").read())
elif args[:2] == ["client", "exec"]:
    src = args[args.index("-e") + 1]
    m = re.search(r"x: (-?[0-9.]+), y: (-?[0-9.]+), z: (-?[0-9.]+)", src)
    target = [float(v) for v in m.groups()]
    blocked = [float(v) for v in os.environ.get("FAKE_BLOCK", "").split(",") if v]  # a wall: the body is put back at the arrival point
    pos = [104.5, 21.5, 30.7] if os.environ.get("FAKE_BLOCK_ALL") or (blocked and abs(target[0] - blocked[0]) < 0.01 and abs(target[2] - blocked[2]) < 0.01) else target
    json.dump(pos, open(state, "w"))
elif args[:2] == ["client", "where"]:
    pos = json.load(open(state)) if os.path.exists(state) else [104.5, 21.5, 30.7]
    print("position: (%.1f, %.1f, %.1f)  world: w  place: main" % tuple(pos))
else:
    sys.exit(1)
'''


class NearTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        path = os.path.join(self.bin, "spawn")
        with open(path, "w") as handle:
            handle.write(FAKE)
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        self.players = os.path.join(self.tmp, "players.txt")
        with open(self.players, "w", encoding="utf-8") as handle:
            handle.write(PLAYERS)
        self.state = os.path.join(self.tmp, "state.json")
        self.env = {"PATH": self.bin + os.pathsep + os.environ["PATH"], "FAKE_STATE": self.state, "FAKE_PLAYERS": self.players, "SDLCA_NEAR_SETTLE": "0"}

    def run_near(self, sender="@lanthief", extra=None):
        env = dict(self.env)
        env.update(extra or {})
        return helpers.run(["python3", "-I", "-B", os.path.join(helpers.ROOT, "lib", "near.py"), "place", "sdlca-presence", sender], env=env, timeout=60)

    def test_it_reads_the_asker_from_the_real_player_list(self):
        self.assertEqual(near.position_of(PLAYERS, "lanthief"), (-0.6, 23.6, -9.2))
        self.assertEqual(near.display_names(PLAYERS), {"lanthief": "lanthief"})

    def test_the_agents_own_row_a_helper_and_a_parked_body_are_not_the_asker(self):
        for name in ("sdlca", "lanthief's Savi"):
            with self.assertRaises(near.NearError, msg=name):
                near.position_of(PLAYERS, name)

    def test_a_display_name_that_differs_from_the_handle_is_found_through_the_room_line(self):
        text = PLAYERS.replace("“lanthief”", "“Chris K”").replace("in the room with you: lanthief (@lanthief),", "in the room with you: Chris K (@lanthief),")
        self.assertEqual(near.position_of(text, "lanthief"), (-0.6, 23.6, -9.2))

    def test_nobody_or_two_of_the_same_name_is_an_error_not_a_guess(self):
        with self.assertRaises(near.NearError):
            near.position_of(PLAYERS, "carol")
        twin = PLAYERS + "       (9.0, 23.6, 9.0)        player/c_actor:pa_00  “lanthief”\n"
        with self.assertRaises(near.NearError) as caught:
            near.position_of(twin, "lanthief")
        self.assertIn("cannot tell which", str(caught.exception))

    def test_the_four_places_are_a_step_and_a_half_around_the_asker(self):
        around = near.candidates((-0.6, 23.6, -9.2))
        self.assertEqual(len(around), 4)
        for x, y, z in around:
            self.assertEqual(y, 23.6)
            self.assertAlmostEqual(((x + 0.6) ** 2 + (z + 9.2) ** 2) ** 0.5, 1.5, places=6)

    def test_it_stands_the_body_next_to_the_asker_and_says_where(self):
        result = self.run_near()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("near @lanthief: stood at 0.9, 23.6, -9.2", result.stdout)
        with open(self.state) as handle:
            self.assertEqual(json.load(handle), [0.9, 23.6, -9.2])

    def test_a_blocked_first_place_falls_back_to_another_side(self):
        result = self.run_near(extra={"FAKE_BLOCK": "0.9,0,-9.2"})
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("stood at -2.1, 23.6, -9.2", result.stdout)

    def test_when_nothing_works_it_says_so_and_fails(self):
        blocked = self.run_near(extra={"FAKE_BLOCK_ALL": "1"})  # the world puts the body back at the arrival point every time
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("could not be stood next to @lanthief", blocked.stdout)
        self.assertIn("104.5, 21.5, 30.7", blocked.stdout)
        os.remove(self.state)
        with open(os.path.join(self.bin, "spawn"), "w") as handle:
            handle.write("#!/bin/sh\nexit 1\n")
        failed = self.run_near()
        self.assertEqual(failed.returncode, 1)
        self.assertIn("could not read the player list", failed.stdout)

    def test_odd_names_are_refused_before_the_client_is_called(self):
        for sender in ("", "@", "@a b", "@a;rm", "../x", "@" + "a" * 65):
            result = self.run_near(sender=sender)
            self.assertEqual(result.returncode, 1, sender)
            self.assertIn("not usable", result.stdout)
        self.assertFalse(os.path.exists(self.state + ".log"), "the client was never called")

    def test_nothing_the_client_prints_is_shown(self):
        result = self.run_near()
        self.assertNotIn("player/c_actor", result.stdout + result.stderr)
        self.assertNotIn("pa_", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
