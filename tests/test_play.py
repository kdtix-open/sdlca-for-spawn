# SPDX-License-Identifier: Apache-2.0
"""lib/play.py: the step file and the click latch that the owner sets in the account's env file. No browser and no network."""
import json
import os
import sys
import tempfile
import unittest

import helpers

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
import play  # noqa: E402

GOOD = "press Shift+/\nexpect-text Try Walk\nclick-text oldest\nshot\npress Shift+/\nexpect-gone Try Walk\n"


class PlayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, True))
        self.guarded = play.policy_from_env({})

    def steps(self, text, policy=None):
        return play.parse_steps(text, policy or self.guarded)

    def test_the_default_is_guarded_with_the_built_in_never_list(self):
        self.assertEqual(self.guarded["mode"], "guarded")
        for word in ("good", "needs work", "swap prover", "assign", "reopen", "send"):
            self.assertIn(word, self.guarded["never"])

    def test_the_owner_can_switch_the_latch_and_change_the_list(self):
        self.assertEqual(play.policy_from_env({"SDLCA_PLAY_CLICKS": "any"})["mode"], "any")
        self.assertEqual(play.policy_from_env({"SDLCA_PLAY_CLICKS": " NONE "})["mode"], "none")
        for odd in ("", "off", "true", "anything", "guarded; any"):
            self.assertEqual(play.policy_from_env({"SDLCA_PLAY_CLICKS": odd})["mode"], "guarded", odd)  # what is not known is the safe one
        replaced = play.policy_from_env({"SDLCA_PLAY_NEVER_CLICK": "Delete , Pay now,,"})
        self.assertEqual(replaced["never"], ["delete", "pay now"])
        trimmed = play.policy_from_env({"SDLCA_PLAY_ALLOW_CLICK": "Good, needs work"})
        self.assertNotIn("good", trimmed["never"])
        self.assertNotIn("needs work", trimmed["never"])
        self.assertIn("assign", trimmed["never"])
        self.assertEqual(play.policy_from_env({"SDLCA_PLAY_NEVER_CLICK": " , ,"})["never"], list(play.DEFAULT_NEVER))  # empty is the built-in list, never "no list"

    def test_the_latch_refuses_by_any_text_of_the_control_and_inside_longer_words(self):
        self.assertEqual(play.refused_by_latch(self.guarded, "\u2713 Good"), "good")
        self.assertEqual(play.refused_by_latch(self.guarded, "seal", "Good job"), "good")
        self.assertEqual(play.refused_by_latch(self.guarded, "x", "", "SWAP   prover"), "swap prover")
        self.assertIsNone(play.refused_by_latch(self.guarded, "oldest", "sort by age", "tw-sort-oldest"))
        self.assertIsNone(play.refused_by_latch({"mode": "any", "never": ["good"]}, "Good"))
        self.assertIn("none", play.refused_by_latch({"mode": "none", "never": []}, "oldest"))

    def test_a_control_with_a_world_given_name_is_judged_by_the_name(self):
        row = "#9 assign the bench"
        self.assertIsNone(play.refused_by_latch(self.guarded, row, name="tw-card-9"))
        self.assertEqual(play.refused_by_latch(self.guarded, "x", name="tw-good-btn"), "good")  # hyphens read as spaces: the name is still screened
        self.assertEqual(play.refused_by_latch(self.guarded, "x", name="tw_swap_prover"), "swap prover")
        self.assertEqual(play.refused_by_latch(self.guarded, row), "assign")  # no name: all the text counts
        text_mode = play.policy_from_env({"SDLCA_PLAY_NAMED": "text"})
        self.assertEqual(text_mode["named"], "text")
        self.assertEqual(play.refused_by_latch(text_mode, row, name="tw-card-9"), "assign")
        for odd in ("", "name", "NAME", "anything", "true"):
            self.assertEqual(play.policy_from_env({"SDLCA_PLAY_NAMED": odd})["named"], "name", odd)  # only text switches it, and name is the default
        self.assertEqual(play.policy_from_env({})["named"], "name")

    def test_a_good_file_is_parsed_in_order(self):
        steps = self.steps("# a plate\n\n" + GOOD)
        self.assertEqual([s["verb"] for s in steps], ["press", "expect-text", "click-text", "shot", "press", "expect-gone"])
        self.assertEqual([s["n"] for s in steps], [1, 2, 3, 4, 5, 6])
        self.assertEqual(steps[0]["arg"], "Shift+/")

    def test_only_the_listed_verbs_exist_and_nothing_types(self):
        for line in ("type hello", "goto https://example.com", "eval 1", "click 10,20", "press", "shot now", "free-cursor now", "click-text", "wait soon", "wait 0", "wait 11"):
            with self.assertRaises(play.PlayError, msg=line):
                self.steps(line)

    def test_press_to_show_and_hide_take_a_key_and_the_text_that_shows_the_state(self):
        steps = self.steps("press-to-show Shift+/ walk again\npress-to-hide Shift+/ walk again")
        self.assertEqual((steps[0]["key"], steps[0]["label"]), ("Shift+/", "walk again"))
        self.assertEqual(steps[1]["verb"], "press-to-hide")
        for line in ("press-to-show", "press-to-show Shift+/", "press-to-show Control+w walk again", "press-to-hide walk again", "press-to-show Shift+/ " + "x" * 81):
            with self.assertRaises(play.PlayError, msg=line):
                self.steps(line)

    def test_keys_are_single_keys_and_only_shift_and_alt_combine(self):
        for key in ("Shift+/", "P", "Escape", "F2", "Shift+Slash", "Alt+3", "ArrowUp", "["):
            self.assertEqual(self.steps("press " + key)[0]["arg"], key)
        for key in ("Control+w", "Meta+q", "Shift+Control+a", "ab", "Delete", "Control+Alt+Delete", "F13", ""):
            with self.assertRaises(play.PlayError, msg=key):
                self.steps("press " + key)

    def test_limits(self):
        with self.assertRaises(play.PlayError):
            self.steps("\n".join(["shot"] * (play.MAX_STEPS + 1)))
        self.steps("\n".join(["shot"] * play.MAX_STEPS))
        with self.assertRaises(play.PlayError):
            self.steps("\n".join(["wait 10"] * 4))
        with self.assertRaises(play.PlayError):
            self.steps("expect-text " + "x" * 81)
        with self.assertRaises(play.PlayError):
            self.steps("expect-text a\x07b")
        with self.assertRaises(play.PlayError):
            self.steps("# only a comment\n")

    def test_a_click_on_a_never_list_label_is_refused_before_a_browser_opens_unless_the_owner_allows_it(self):
        with self.assertRaises(play.PlayError) as caught:
            self.steps("click-text \u2713 Good")
        self.assertIn("SDLCA_PLAY_CLICKS=guarded", str(caught.exception))
        self.assertIn("env file", str(caught.exception))
        self.steps("click-text \u2713 Good", play.policy_from_env({"SDLCA_PLAY_CLICKS": "any"}))
        self.steps("click-text Good", play.policy_from_env({"SDLCA_PLAY_ALLOW_CLICK": "good"}))
        with self.assertRaises(play.PlayError):
            self.steps("click-text oldest", play.policy_from_env({"SDLCA_PLAY_CLICKS": "none"}))
        self.steps("expect-text Good")  # reading the word is fine; only a click is latched

    def test_prepare_reads_only_a_plain_small_file(self):
        path = os.path.join(self.tmp, "s.txt")
        with open(path, "w") as handle:
            handle.write(GOOD)
        self.assertEqual(len(play.prepare(path, {})["steps"]), 6)
        link = os.path.join(self.tmp, "link.txt")
        os.symlink(path, link)
        for bad in (link, self.tmp, os.path.join(self.tmp, "missing.txt")):
            with self.assertRaises(play.PlayError, msg=bad):
                play.prepare(bad, {})
        big = os.path.join(self.tmp, "big.txt")
        with open(big, "w") as handle:
            handle.write("shot\n" * 4000)
        with self.assertRaises(play.PlayError):
            play.prepare(big, {})

    def test_the_cli_prints_a_plan_or_says_why_not(self):
        path = os.path.join(self.tmp, "s.txt")
        with open(path, "w") as handle:
            handle.write(GOOD)
        ok = helpers.run(["python3", "-I", "-B", os.path.join(helpers.ROOT, "lib", "play.py"), "prepare", path], env={"SDLCA_PLAY_CLICKS": "none"}, timeout=30)
        self.assertEqual(ok.returncode, 1, "a click step under none is refused")
        with open(path, "w") as handle:
            handle.write("press Shift+/\nshot\n")
        ok = helpers.run(["python3", "-I", "-B", os.path.join(helpers.ROOT, "lib", "play.py"), "prepare", path], env={"SDLCA_PLAY_CLICKS": "none"}, timeout=30)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        plan = json.loads(ok.stdout)
        self.assertEqual(plan["policy"]["mode"], "none")
        self.assertEqual(len(plan["steps"]), 2)

    def test_the_shipped_example_step_files_stay_valid(self):
        folder = os.path.join(helpers.ROOT, "templates", "steps")
        files = sorted(n for n in os.listdir(folder) if n.endswith(".steps"))
        self.assertGreaterEqual(len(files), 4)
        for name in files:
            plan = play.prepare(os.path.join(folder, name), {"SDLCA_PLAY_ALLOW_CLICK": "needs work"})  # the test-card example needs this one word off the list
            self.assertLessEqual(len(plan["steps"]), play.MAX_STEPS, name)
            self.assertEqual(plan["steps"][0]["verb"], "press-to-show", "%s should start from a known state" % name)
        with self.assertRaises(play.PlayError) as caught:  # under the default latch the test-card example stops at its guarded click, as its comment says
            play.prepare(os.path.join(folder, "click-through-a-test-card.steps"), {})
        self.assertIn("needs work", str(caught.exception))

    def test_the_cli_report_says_whether_the_page_settled(self):
        plan = {"steps": self.steps("shot"), "policy": self.guarded}
        for settle, words in (({"settled": True, "ms": 2400}, "the page was drawing quickly after 2 s"), ({"settled": False, "ms": 90000}, "still drawing slowly after 90 s")):
            paths = []
            for name, data in (("plan.json", plan), ("report.json", {"steps": [{"n": 1, "verb": "shot", "ok": True, "detail": ""}], "settle": settle})):
                path = os.path.join(self.tmp, name)
                with open(path, "w") as handle:
                    json.dump(data, handle)
                paths.append(path)
            out = helpers.run(["python3", "-I", "-B", os.path.join(helpers.ROOT, "lib", "play.py"), "report", paths[0], paths[1], "/tmp/p.png"], env={}, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertTrue(out.stdout.startswith(words[:20]) or words in out.stdout.splitlines()[0], out.stdout)
            self.assertIn(words, out.stdout.splitlines()[0])

    def test_the_report_has_a_line_per_step_and_says_when_one_failed(self):
        plan = {"steps": self.steps(GOOD), "policy": self.guarded}
        report = {"steps": [{"n": i, "verb": s["verb"], "ok": True, "detail": ""} for i, s in enumerate(plan["steps"], 1)]}
        lines, ok = play.report_lines(plan, report, "/tmp/p.png")
        self.assertTrue(ok)
        self.assertEqual(len(lines), 6)
        report["steps"][2].update(ok=False, detail="no visible control has that text")
        report["steps"] = report["steps"][:3]
        lines, ok = play.report_lines(plan, report, "/tmp/p.png")
        self.assertFalse(ok)
        self.assertIn("step 3 click-text oldest: FAILED (no visible control has that text)", lines)
        self.assertIn("step 4 shot: not run", lines)


if __name__ == "__main__":
    unittest.main()
