# SPDX-License-Identifier: Apache-2.0
"""lib/role.py: which persona the agent plays this turn. The card's notes header is the truth, a tag in a ping is a hint, and nothing else counts."""
import os
import shutil
import sys
import tempfile
import unittest

import helpers

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
import role  # noqa: E402

# The header shape the Spawn side posted on 2026-12-03: line 3 of guild-cards/<n>.notes.md.
HEADER = "status: try · assigned: sdlca_spawn · holder: sdlca_spawn · prover: Savi"


def ping(text):
    return {"kind": "chat_mention", "chat": {"from": "@lanthief", "text": text}}


class RoleTests(unittest.TestCase):
    def setUp(self):
        self.clone = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.clone, True)
        os.makedirs(os.path.join(self.clone, "guild-cards"))

    def header(self, line, n="67"):
        with open(os.path.join(self.clone, "guild-cards", n + ".notes.md"), "w", encoding="utf-8") as handle:
            handle.write("# card #%s: a card\n\n%s\n\nthe header wins over a tag\n\n## notes, oldest first\n" % (n, line))

    def decide(self, text, me="sdlca_spawn", env=None):
        return role.decide(ping(text), self.clone, me, env or {})

    def test_the_header_is_the_truth_and_a_tag_is_only_a_hint(self):
        self.header("status: try · assigned: Savi · holder: Savi · prover: sdlca_spawn")
        self.assertEqual(self.decide("@@sdlca_spawn [prover] you're the prover on card #67.")[0], "prover")
        # the tag says holder, the header says prover: the header wins, and the reason says so
        name, why = self.decide("@@sdlca_spawn [holder] card #67 is yours.")
        self.assertEqual(name, "prover")
        self.assertIn("the header wins", why)
        self.header(HEADER)
        self.assertEqual(self.decide("@@sdlca_spawn [prover] you're the prover on card #67.")[0], "holder")  # someone typed a wrong tag
        self.assertEqual(self.decide("@@sdlca_spawn card #67 is yours")[0], "holder")  # no tag at all: the header is enough

    def test_every_tag_maps_to_a_persona_when_there_is_no_header(self):
        expected = {"holder": "holder", "bell": "holder", "unblocked": "holder", "prover": "prover", "prover-note": "prover", "takeover": "crew"}
        for tag, persona in expected.items():
            name, why = self.decide("@@sdlca_spawn [%s] about card #99" % tag)
            self.assertEqual(name, persona, tag)
            self.assertTrue("only (a hint" in why or "moved away from you" in why, why)  # a takeover says what it means instead

    def test_a_header_that_names_others_makes_a_tagged_ping_a_notice(self):
        self.header("status: doing · assigned: Savi · holder: Savi · prover: nobody")
        name, why = self.decide("@@sdlca_spawn [takeover] card #67 moved away from you")
        self.assertEqual(name, "crew")
        self.assertIn("does not name you its holder", why)
        self.assertIsNone(self.decide("@@sdlca_spawn what is going on with #67?")[0])  # untagged: today's behavior

    def test_an_old_format_header_never_turns_a_tagged_ping_into_a_notice(self):
        # The header that was published in the den on 2026-12-03, before the Spawn side added holder and prover lines: it names a holder only.
        self.header("status: try · sent back: fix the NEWEST note first · assigned: Savi")
        name, why = self.decide("@@sdlca_spawn [prover] you are the prover on card #67.")
        self.assertEqual(name, "prover")  # the header says nothing about a prover, so the tag stands as a hint
        self.assertIn("does not say otherwise", why)
        self.assertEqual(self.decide("@@sdlca_spawn [prover-note] note on #67")[0], "prover")
        name, why = self.decide("@@sdlca_spawn [holder] card #67 is yours.")
        self.assertEqual(name, "crew")  # the header does name a holder, and it is not you
        self.assertIn("as its holder, not you", why)
        self.assertIsNone(self.decide("@@sdlca_spawn what about #67?")[0])  # no tag: nothing to go on

    def test_a_header_that_says_nobody_is_prover_contradicts_a_prover_tag(self):
        self.header("status: doing · assigned: Savi · holder: Savi · prover: nobody")
        name, why = self.decide("@@sdlca_spawn [prover] you are the prover on #67")
        self.assertEqual(name, "crew")
        self.assertIn("names nobody as its prover", why.replace("names nobody", "names nobody"))

    def test_a_takeover_tag_cannot_demote_the_real_holder(self):
        self.header(HEADER)
        name, why = self.decide("@@sdlca_spawn [takeover] card #67")
        self.assertEqual(name, "holder")
        self.assertIn("header wins", why)

    def test_the_header_is_read_with_the_names_the_board_writes(self):
        self.header("status: try · assigned: Savi · holder: @@Savi · prover: @SDLCA_SPAWN")
        self.assertEqual(self.decide("@@sdlca_spawn card #67")[0], "prover")

    def test_no_evidence_means_no_persona_and_roles_can_be_turned_off(self):
        self.assertEqual(self.decide("@@sdlca_spawn build me a bench")[0], None)
        self.assertEqual(self.decide("@@sdlca_spawn hello #5")[0], None)  # a card number with no header and no tag
        self.header(HEADER)
        name, why = self.decide("@@sdlca_spawn [holder] card #67", env={"SDLCA_ROLES": "off"})
        self.assertIsNone(name)
        self.assertIn("SDLCA_ROLES=off", why)
        self.assertEqual(self.decide("@@sdlca_spawn [holder] card #67", env={"SDLCA_ROLES": "on"})[0], "holder")
        self.assertEqual(self.decide("@@sdlca_spawn [holder] card #67", env={"SDLCA_ROLES": "nonsense"})[0], "holder")  # only off turns it off

    def test_odd_input_is_no_evidence_and_never_an_error(self):
        for event in (None, {}, {"chat": None}, {"chat": {"text": None}}, {"chat": {"text": "[prover"}}, {"chat": {"text": "[PROVER] x"}}, {"chat": {"text": "[evil-tag] #1"}}):
            self.assertIsNone(role.decide(event, self.clone, "sdlca_spawn", {})[0], event)
        self.assertEqual(role.decide(ping("@@a [prover] #1"), None, "", {})[0], "prover")  # no clone, no name: the tag is a hint
        self.assertEqual(role.decide(ping("@@a [prover] #1"), "/nonexistent/clone", "x", {})[0], "prover")

    def test_a_tag_must_come_right_after_the_handle(self):
        self.assertIsNone(role.decide(ping("hello there [prover] card #4"), self.clone, "x", {})[0])
        self.assertEqual(role.decide(ping("@@a, [prover] card #4"), self.clone, "x", {})[0], "prover")

    def test_a_persona_is_loaded_from_the_kits_own_files_with_its_section_and_skills(self):
        self.header(HEADER)
        chosen, why = role.pick(ping("@@sdlca_spawn [bell] 2 cards waiting: #67 new"), self.clone, "sdlca_spawn", helpers.ROOT, {})
        self.assertEqual(chosen["name"], "holder")
        section = role.prompt_section(chosen, why)
        self.assertTrue(section.startswith("Your role this turn: holder"))
        self.assertIn("HOLDER", section)
        self.assertIn("docs/agent-card-loop.md", section)  # it points at the world's own pages
        self.assertEqual(role.skill_names(chosen, "play-test-a-plate card-loop")[:2], chosen["skills"][:2])  # the persona's skills come first
        self.assertEqual(role.skill_names(chosen, "play-test-a-plate card-loop").count("card-loop"), 1)  # and nothing is listed twice
        self.assertIn("play-test-a-plate", role.skill_names(chosen, "play-test-a-plate"))  # the account's own choice is kept


if __name__ == "__main__":
    unittest.main()
