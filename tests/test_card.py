# SPDX-License-Identifier: Apache-2.0
"""lib/card.py (bin/sdlca-card): the card file is checked, ordered (doing first) and written only inside the clone. No network."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

import helpers

SCRIPT = os.path.join(helpers.ROOT, "lib", "card.py")
WRAPPER = os.path.join(helpers.ROOT, "bin", "sdlca-card")


def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env={"PATH": os.environ["PATH"], "HOME": cwd, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"})


class CardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "spawn")
        self.clone = os.path.join(self.tmp, "clone")
        self.remote = os.path.join(self.tmp, "remote.git")
        os.makedirs(self.home)
        git("init", "-q", "--bare", self.remote, cwd=self.tmp)
        git("init", "-q", "-b", "main", self.clone, cwd=self.tmp)
        git("config", "user.name", "t", cwd=self.clone)
        git("config", "user.email", "t@example.invalid", cwd=self.clone)
        git("remote", "add", "origin", self.remote, cwd=self.clone)
        with open(os.path.join(self.clone, "README"), "w") as handle:
            handle.write("x")
        git("add", "README", cwd=self.clone)
        git("commit", "-q", "-m", "init", cwd=self.clone)
        with open(os.path.join(self.home, "worlds.json"), "w") as handle:
            json.dump({"worlds": {"w-1": {"owner": "alice", "slug": "game-1", "address": "@alice/game-1", "appId": "a1", "clone_path": self.clone, "aliases": []}}}, handle)
        self.env = {"OWNER": "alice", "ACCOUNT": "alice", "SPAWN_USERNAME": "alice_helper", "SDLCA_SPAWN_HOME": self.home}

    def card(self, *args, extra=None):
        env = dict(self.env)
        env.update(extra or {})
        return helpers.run(["python3", "-I", "-B", SCRIPT, "@alice/game-1", *args], env=env, timeout=60)

    def read(self, n="45"):
        with open(os.path.join(self.clone, "guild-cards", n + ".json")) as handle:
            return json.load(handle)

    def start(self):
        self.assertEqual(self.card("45", "doing", "--step", "move bench", "--step", "look", "--eta", "~8 min").returncode, 0)

    def test_doing_writes_steps_eta_and_by(self):
        self.start()
        self.assertEqual(self.read(), {"status": "doing", "by": "@@alice_helper", "steps": [{"t": "move bench", "done": False}, {"t": "look", "done": False}], "eta": "~8 min"})

    def test_try_is_refused_unless_the_file_says_doing(self):
        result = self.card("45", "try", "--line", "walk to the bench")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Push `doing` first", result.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.clone, "guild-cards", "45.json")))
        for verb in (("blocked", "--reason", "x"), ("step-done", "look")):
            self.assertEqual(self.card("45", *verb).returncode, 1)

    def awaiting_proof(self):
        self.start()
        self.assertEqual(self.card("45", "try", "--line", "x", "--all-done").returncode, 0)

    def test_a_good_verdict_holds_only_by_proof_note_and_media_and_needs_a_picture(self):
        self.awaiting_proof()
        refused = self.card("45", "proof", "good", "--note", "ok")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("needs a picture", refused.stderr)
        self.assertEqual(self.read()["status"], "try", "a refused verdict changes nothing")
        done = self.card("45", "proof", "good", "--note", "all there", "--media", "/cdn/a.png", "--media", "https://example.com/b.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.read(), {"by": "@@alice_helper", "proof": "good", "note": "all there", "media": ["/cdn/a.png", "https://example.com/b.png"]})
        self.assertNotIn("status", self.read())

    def test_needs_work_needs_a_note_and_the_words_are_normalized(self):
        self.awaiting_proof()
        self.assertEqual(self.card("45", "proof", "needs-work").returncode, 1)
        self.assertEqual(self.card("45", "proof", "fail", "--note", "the prover row is missing").returncode, 0)
        self.assertEqual(self.read(), {"by": "@@alice_helper", "proof": "needs work", "note": "the prover row is missing"})

    def test_a_verdict_is_refused_unless_the_card_is_awaiting_proof(self):
        for args in (("proof", "good", "--media", "/cdn/a.png"),):
            self.assertEqual(self.card("45", *args).returncode, 1)  # no card file at all
        self.start()
        refused = self.card("45", "proof", "good", "--media", "/cdn/a.png")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("Awaiting Proof", refused.stderr)
        self.assertEqual(self.read()["status"], "doing")

    def test_a_verdict_refuses_odd_input(self):
        self.awaiting_proof()
        for args in (("proof",), ("proof", "maybe"), ("proof", "good", "--media", "http://x.example/a"), ("proof", "good", "--media", "/cdn/a b"),
                     ("proof", "needs-work", "--note", "n" * 601), ("proof", "good", "--status", "done"),
                     ("proof", "good", "--media", "/cdn/1.png", "--media", "/cdn/2.png", "--media", "/cdn/3.png", "--media", "/cdn/4.png", "--media", "/cdn/5.png",
                      "--media", "/cdn/6.png", "--media", "/cdn/7.png", "--media", "/cdn/8.png", "--media", "/cdn/9.png")):
            self.assertEqual(self.card("45", *args).returncode, 1, args)
        self.assertEqual(self.read()["status"], "try")

    def test_a_verdict_can_be_pushed_and_says_so_in_the_commit(self):
        self.awaiting_proof()
        done = self.card("45", "proof", "good", "--media", "/cdn/a.png", "--push")
        self.assertEqual(done.returncode, 0, done.stderr)
        log = subprocess.run(["git", "--git-dir", self.remote, "log", "--format=%s", "-1", "main"], capture_output=True, text=True).stdout
        self.assertIn("card #45: proof good (sdlca-card)", log)


    def test_a_lamp_is_written_into_the_doing_card_and_the_try_push_puts_it_away_if_the_note_says_so(self):
        self.start()
        for what, expected in (("on", True), ("true", True), ("outside tree", "outside tree"), ("1.5,24,-3.25", {"x": 1.5, "y": 24.0, "z": -3.25})):
            done = self.card("45", "lamp", what)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(self.read()["lamp"], expected)
            self.assertEqual(self.read()["status"], "doing")
            self.assertIn("wait", done.stdout)
        self.assertEqual(self.card("45", "lamp", "1,2,3", "--for", "120").returncode, 0)
        self.assertEqual(self.read()["lamp"], {"x": 1.0, "y": 2.0, "z": 3.0, "for": 120})
        refused = self.card("45", "try", "--line", "x", "--all-done", "--note", "I saw the tree")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("lamp was lit", refused.stderr)
        self.assertIn("lamp", self.read(), "a refused try changes nothing")
        done = self.card("45", "try", "--line", "x", "--all-done", "--note", "the lamp was lit for this shot; I saw the tree")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("lamp", self.read())

    def test_a_lamp_is_refused_unless_doing_and_with_odd_input(self):
        self.assertEqual(self.card("45", "lamp", "on").returncode, 1)  # no card yet: push doing first
        self.start()
        for args in (("lamp",), ("lamp", "a;b"), ("lamp", "x" * 41), ("lamp", "1,2"), ("lamp", "on", "--for", "10"), ("lamp", "on", "--for", "601"),
                     ("lamp", "on", "--for", "60"), ("lamp", "outside tree", "--for", "60"), ("lamp", "1,2,3", "--for", "abc"), ("lamp", "on", "--status", "done")):
            self.assertEqual(self.card("45", *args).returncode, 1, args)
        self.assertNotIn("lamp", self.read())

    def test_blocked_puts_the_lamp_away(self):
        self.start()
        self.assertEqual(self.card("45", "lamp", "on").returncode, 0)
        self.assertEqual(self.card("45", "blocked", "--reason", "too dark").returncode, 0)
        self.assertNotIn("lamp", self.read())


    def notes_header(self, header, n="45"):
        os.makedirs(os.path.join(self.clone, "guild-cards"), exist_ok=True)
        with open(os.path.join(self.clone, "guild-cards", n + ".notes.md"), "w", encoding="utf-8") as handle:
            handle.write("# card #%s: a card\n%s\n\n## notes, oldest first\n" % (n, header))

    def test_a_prover_never_pushes_the_cards_status_but_everything_else_stays_on(self):
        self.notes_header("status: try · assigned: Savi · prover: alice_helper")
        for args in (("doing", "--step", "x"), ("step-done", "x"), ("lamp", "on"), ("try", "--line", "x"), ("blocked", "--reason", "x")):
            refused = self.card("45", *args)
            self.assertEqual(refused.returncode, 1, args)
            self.assertIn("you're the prover on #45", refused.stderr)
            self.assertIn("(savi)", refused.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.clone, "guild-cards", "45.json")), "a refused push writes nothing")
        self.assertEqual(self.card("45", "show").returncode, 0)  # reading is fine
        with open(os.path.join(self.clone, "guild-cards", "45.json"), "w") as handle:
            json.dump({"status": "try", "by": "@@savi"}, handle)
        done = self.card("45", "proof", "good", "--media", "/cdn/a.png", "--note", "fixed the door in doors.js: it hung")
        self.assertEqual(done.returncode, 0, done.stderr)  # the verdict, with a note about the fix, is the prover's push

    def test_the_guard_reads_the_header_and_blocks_nobody_it_cannot_know(self):
        self.notes_header("status: doing · assigned: alice_helper")  # the holder: not blocked
        self.assertEqual(self.card("45", "doing", "--step", "x").returncode, 0)
        self.notes_header("status: doing · assigned: alice_helper · prover: someone_else")  # someone else proves it
        self.assertEqual(self.card("45", "step-done", "x").returncode, 0)
        self.notes_header("status: posted · holder: @@Alice_Helper · assigned: Savi · prover: @ALICE_HELPER")  # an explicit holder line wins
        self.assertEqual(self.card("45", "step-done", "x").returncode, 0)
        os.remove(os.path.join(self.clone, "guild-cards", "45.notes.md"))  # no notes file: the tool cannot know
        self.assertEqual(self.card("45", "step-done", "x").returncode, 0)

    def test_the_whole_lesson_order(self):
        self.start()
        self.assertEqual(self.card("45", "step-done", "move bench").returncode, 0)
        self.assertEqual(self.card("45", "blocked", "--by", "#44", "--reason", "needs the dock first", "--unblock", "finish #44").returncode, 0)
        blocked = self.read()
        self.assertEqual((blocked["status"], blocked["blockedBy"], blocked["reason"]), ("blocked", "#44", "needs the dock first"))
        self.assertTrue(blocked["steps"][0]["done"])
        self.assertEqual(self.card("45", "try", "--line", "x").returncode, 1)  # blocked is not doing: push doing again once it is free
        self.start()
        self.assertTrue(self.read()["steps"][0]["done"], "a step done before the block stays done when doing is pushed again")
        self.card("45", "step-done", "1")
        self.card("45", "step-done", "look")
        result = self.card("45", "try", "--line", "walk to the bench", "--note", "I saw the seat", "--spot", "1.2,23.57,-8.79", "--face", "1.6,24.4,-11.3", "--spot-name", "terrace", "--media", "/cdn/pic.png")
        self.assertEqual(result.returncode, 0, result.stderr)
        final = self.read()
        self.assertEqual(final["status"], "try")
        self.assertEqual(final["spots"][0]["face"], {"x": 1.6, "y": 24.4, "z": -11.3})
        self.assertNotIn("reason", final)
        self.assertNotIn("warning", result.stdout)

    def test_a_try_with_open_steps_is_refused_unless_all_done_is_said(self):
        self.start()
        result = self.card("45", "try", "--line", "x")
        self.assertEqual(result.returncode, 1)
        self.assertIn("not marked done", result.stderr)
        self.assertEqual(self.read()["status"], "doing")
        result = self.card("45", "try", "--line", "x", "--all-done")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([s["done"] for s in self.read()["steps"]], [True, True])

    def test_a_try_sends_the_whole_list_with_every_step_done(self):
        self.start()
        self.card("45", "step-done", "1")
        self.card("45", "step-done", "2")
        self.assertEqual(self.card("45", "try", "--line", "x").returncode, 0)
        final = self.read()
        self.assertEqual((final["status"], [s["done"] for s in final["steps"]]), ("try", [True, True]))

    def test_the_boards_limits_are_enforced_by_refusing(self):
        for args in (("doing", "--step", "x" * 121), ("doing", "--step", "a", "--eta", "e" * 41), ("doing"), ("doing", "--step", ""),
                     ) + tuple(("doing",) + ("--step", "s") * 13 for _ in range(1)):
            args = args if isinstance(args, tuple) else (args,)
            self.assertEqual(self.card("45", *args).returncode, 1, args)
        self.start()
        for args in (("try", "--line", "l" * 201), ("try", "--line", "ok", "--note", "n" * 601), ("try", "--line", "ok", "--media", "http://x.example/a"),
                     ("try", "--line", "ok", "--media", "/cdn/a b"), ("try", "--line", "ok", "--spot", "1,2"), ("try", "--line", "a\x07b"),
                     ("try", "--line", "ok", "--spot", "1,2,3", "--spot-name", "n" * 29), ("blocked", "--reason", ""), ("blocked", "--reason", "r" * 401),
                     ("blocked", "--reason", "r", "--by", "b" * 81), ("blocked", "--reason", "r", "--unblock", "u" * 301), ("try", "--bogus", "1")):
            self.assertEqual(self.card("45", *args).returncode, 1, args)

    def test_step_done_needs_a_real_step_and_keeps_the_rest(self):
        self.start()
        result = self.card("45", "step-done", "nope")
        self.assertEqual(result.returncode, 1)
        self.assertIn("the steps are", result.stderr)
        self.card("45", "step-done", "2")
        self.assertEqual([s["done"] for s in self.read()["steps"]], [False, True])

    def test_doing_again_keeps_done_steps_with_the_same_text(self):
        self.start()
        self.card("45", "step-done", "move bench")
        self.card("45", "doing", "--step", "move bench", "--step", "light it")
        self.assertEqual([s["done"] for s in self.read()["steps"]], [True, False])

    def test_a_spot_file_from_a_pin_is_used_and_must_be_inside_the_clone(self):
        os.makedirs(os.path.join(self.clone, "guild-cards"))
        with open(os.path.join(self.clone, "guild-cards", "45.spot.json"), "w") as handle:
            json.dump({"x": 1.2, "y": 23.57, "z": -8.79, "face": {"x": 1.6, "y": 24.4, "z": -11.3}, "target": "scene/lantern", "n": "lantern spot"}, handle)
        self.start()
        self.assertEqual(self.card("45", "try", "--line", "see it", "--spot-file", "guild-cards/45.spot.json", "--all-done").returncode, 0)
        spot = self.read()["spots"][0]
        self.assertEqual((spot["x"], spot["n"], spot["target"]), (1.2, "lantern spot", "scene/lantern"))
        outside = os.path.join(self.tmp, "outside.json")
        with open(outside, "w") as handle:
            json.dump({"x": 1, "y": 1, "z": 1}, handle)
        for rel in ("../outside.json", outside):
            self.assertEqual(self.card("45", "try", "--line", "x", "--spot-file", rel).returncode, 1, rel)

    def stems_file(self, name, data):
        os.makedirs(os.path.join(self.clone, "guild-cards"), exist_ok=True)
        with open(os.path.join(self.clone, "guild-cards", name), "w") as handle:
            json.dump(data, handle)
        return "guild-cards/" + name

    def doing_again(self):
        self.assertEqual(self.card("45", "doing", "--step", "next").returncode, 0)

    def test_a_stems_file_writes_one_songs_stems_and_keeps_the_other_song_and_the_worlds_own_keys(self):
        clip = "/cdn/value." + "ab" * 32 + ".mp3"
        self.start()
        first = self.stems_file("a.json", {"song": "The Last Fare", "mode": "twelve", "junk": "x", "parts": [
            {"part": "vocals", "take": 1, "audible": True}, {"part": "backing vocals", "take": 1, "audible": False, "extra": 1}]})
        self.assertEqual(self.card("45", "try", "--line", "x", "--stems-file", first, "--all-done").returncode, 0)
        self.assertEqual(self.read()["stems"], {"song": "The Last Fare", "mode": "twelve", "parts": [
            {"part": "vocals", "take": 1, "audible": True}, {"part": "backing vocals", "take": 1, "audible": False}]})
        card = self.read()
        card["stems"]["quiet"] = True  # what the world's own form writes on the song
        card["status"] = "doing"  # the keep line sends the card back to the anvil
        with open(os.path.join(self.clone, "guild-cards", "45.json"), "w") as handle:
            json.dump(card, handle)
        kept = self.stems_file("b.json", {"song": "The Last Fare", "mode": "twelve", "parts": [{"part": "vocals", "take": 1, "audible": True, "clip": clip}]})
        self.assertEqual(self.card("45", "try", "--line", "x", "--stems-file", kept, "--all-done").returncode, 0)
        stems = self.read()["stems"]
        self.assertEqual((stems["quiet"], stems["parts"][0]["clip"], len(stems["parts"])), (True, clip, 1))
        self.doing_again()
        self.assertTrue(self.read()["stems"]["quiet"])  # `doing` keeps the stems already on the card
        other = self.stems_file("c.json", {"song": "Greywick Lamplight", "mode": "two", "parts": [{"part": "instrumental", "take": 2, "audible": True}]})
        self.assertEqual(self.card("45", "try", "--line", "x", "--stems-file", other, "--all-done").returncode, 0)
        songs = self.read()["stems"]
        self.assertEqual([s["song"] for s in songs], ["The Last Fare", "Greywick Lamplight"])
        self.assertTrue(songs[0]["quiet"])

    def test_a_stems_file_refuses_what_is_not_a_part_a_take_or_a_cdn_address(self):
        self.start()
        good = {"part": "drums", "take": 1, "audible": True}
        bad = [{"song": "S", "mode": "three", "parts": [good]}, {"song": "", "mode": "two", "parts": [good]}, {"song": "S", "mode": "two", "parts": []},
               {"song": "S", "mode": "two", "parts": [dict(good, part="kazoo")]}, {"song": "S", "mode": "two", "parts": [dict(good, take=3)]},
               {"song": "S", "mode": "two", "parts": [dict(good, take=True)]},
               {"song": "S", "mode": "two", "parts": [dict(good, clip="https://cdn1.example.com/a.mp3?Signature=x")]},
               {"song": "S", "mode": "two", "parts": [dict(good, clip="/cdn/other.mp3")]}, {"song": "S", "mode": "two", "parts": [good] * 25}, ["x"]]
        for index, data in enumerate(bad):
            result = self.card("45", "try", "--line", "x", "--stems-file", self.stems_file("bad%d.json" % index, data), "--all-done")
            self.assertEqual(result.returncode, 1, data)
        for rel in ("../outside.json", "guild-cards/missing.json"):
            self.assertEqual(self.card("45", "try", "--line", "x", "--stems-file", rel).returncode, 1, rel)
        self.assertNotIn("stems", self.read())
        three = [self.stems_file("s%d.json" % n, {"song": "Song %d" % n, "mode": "two", "parts": [good]}) for n in range(4)]
        codes = []
        for rel in three:
            codes.append(self.card("45", "try", "--line", "x", "--stems-file", rel, "--all-done").returncode)
            self.doing_again()
        self.assertEqual(codes, [0, 0, 0, 1])

    def test_a_crosshair_pin_gives_the_stand_point_and_the_aimed_point(self):
        os.makedirs(os.path.join(self.clone, "guild-cards"))
        with open(os.path.join(self.clone, "guild-cards", "53.spot.json"), "w") as handle:
            json.dump({"name": "the bottom second shelf", "kind": "crosshair", "x": -2.86, "y": 24.85, "z": 0.57, "stand": {"x": -2, "y": 24.02, "z": 0.97},
                       "aimAt": {"x": -2.86, "y": 24.85, "z": 0.57}, "target": "home-root/furniture-shelf-0"}, handle)
        self.assertEqual(self.card("53", "doing", "--step", "move it").returncode, 0)
        result = self.card("53", "try", "--line", "see the vase", "--spot-file", "guild-cards/53.spot.json", "--all-done")
        self.assertEqual(result.returncode, 0, result.stderr)
        spot = self.read("53")["spots"][0]
        self.assertEqual((spot["x"], spot["y"], spot["z"]), (-2, 24.02, 0.97))
        self.assertEqual(spot["face"], {"x": -2.86, "y": 24.85, "z": 0.57})
        self.assertEqual(spot["n"], "the bottom second shelf")

    def test_it_will_not_write_through_a_link_or_read_a_broken_file(self):
        os.makedirs(os.path.join(self.clone, "guild-cards"))
        target = os.path.join(self.tmp, "victim")
        with open(target, "w") as handle:
            handle.write("keep")
        os.symlink(target, os.path.join(self.clone, "guild-cards", "45.json"))
        self.assertEqual(self.card("45", "doing", "--step", "a").returncode, 1)
        with open(target) as handle:
            self.assertEqual(handle.read(), "keep")
        os.remove(os.path.join(self.clone, "guild-cards", "45.json"))
        with open(os.path.join(self.clone, "guild-cards", "45.json"), "w") as handle:
            handle.write("{broken")
        self.assertEqual(self.card("45", "doing", "--step", "a").returncode, 1)

    def test_only_a_served_world_and_a_plain_number(self):
        env = dict(self.env)
        for world, n in (("@bob/other", "45"), ("@alice/game-1", "../45"), ("@alice/game-1", "0"), ("alice/game-1", "45")):
            result = helpers.run(["python3", "-I", "-B", SCRIPT, world, n, "doing", "--step", "a"], env=env, timeout=60)
            self.assertEqual(result.returncode, 1, (world, n))

    def test_push_commits_only_the_card_file(self):
        with open(os.path.join(self.clone, "unrelated.txt"), "w") as handle:
            handle.write("not part of the card")
        git("add", "unrelated.txt", cwd=self.clone)
        result = self.card("45", "doing", "--step", "a", "--push")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        shown = subprocess.run(["git", "--git-dir", self.remote, "show", "--stat", "--format=%s", "main"], capture_output=True, text=True).stdout
        self.assertIn("card #45: doing (sdlca-card)", shown)
        self.assertIn("guild-cards/45.json", shown)
        self.assertNotIn("unrelated.txt", shown)

    def test_show_and_the_wrapper_turn_guard(self):
        self.start()
        self.assertIn('"status": "doing"', self.card("45", "show").stdout)
        result = helpers.run(["bash", WRAPPER, "bob", "@alice/game-1", "45", "show"], env={"SDLCA_SPAWN_HOME": self.home, "SDLCA_TURN_ACCOUNT": "alice"}, timeout=60)
        self.assertEqual(result.returncode, 1)
        self.assertIn("only the turn's own account", result.stderr)


if __name__ == "__main__":
    unittest.main()
