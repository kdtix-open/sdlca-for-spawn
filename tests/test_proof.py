# SPDX-License-Identifier: Apache-2.0
"""bin/sdlca-proof: a verdict and nothing else. It is sdlca-card with the verb fixed, so a prover's allow list can name it and leave out sdlca-card."""
import json
import os
import unittest

import helpers
import test_card as tc

BIN = os.path.join(helpers.ROOT, "bin", "sdlca-proof")


class ProofCommandTests(unittest.TestCase):
    def setUp(self):
        tc.CardTests.setUp(self)  # a clone with one world, and a spawn home that serves it
        account = os.path.join(self.home, "accounts", "alice")
        os.makedirs(account)
        token = os.path.join(account, "token")
        with open(token, "w") as handle:
            handle.write("sak_" + "test_token_value_0123456789" + "\n")  # split so that the secrets check does not read a made-up token as a real one
        os.chmod(token, 0o600)
        env = os.path.join(account, "env")
        with open(env, "w") as handle:
            handle.write("OWNER=alice\nSPAWN_USERNAME=alice_helper\nSPAWN_TOKEN_FILE=%s\n" % token)
        os.chmod(env, 0o600)
        os.makedirs(os.path.join(self.clone, "guild-cards"))
        self.card_path = os.path.join(self.clone, "guild-cards", "45.json")
        with open(self.card_path, "w") as handle:
            json.dump({"status": "try", "by": "@@someone"}, handle)

    def proof(self, *args, env=None):
        full = {"SDLCA_SPAWN_HOME": self.home}
        full.update(env or {})
        return helpers.run(["bash", BIN, "alice", "@alice/game-1", "45", *args], env=full, timeout=60)

    def read(self):
        with open(self.card_path) as handle:
            return json.load(handle)

    def test_it_gives_a_verdict_in_the_shape_the_board_takes(self):
        done = self.proof("good", "--note", "all there", "--media", "/cdn/a.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.read(), {"by": "@@alice_helper", "proof": "good", "note": "all there", "media": ["/cdn/a.png"]})

    def test_it_takes_no_other_verb_and_leaves_the_card_alone(self):
        for word in ("doing", "try", "blocked", "step-done", "lamp", "show"):
            result = self.proof(word, "--step", "x")
            self.assertEqual(result.returncode, 1, word)
            self.assertIn("must be the verdict", result.stderr)
        self.assertEqual(self.read(), {"status": "try", "by": "@@someone"})

    def test_the_card_tools_own_rules_still_apply(self):
        self.assertEqual(self.proof("good").returncode, 1)  # good needs a picture
        self.assertEqual(self.proof("needs-work").returncode, 1)  # needs work needs a note
        with open(self.card_path, "w") as handle:
            json.dump({"status": "doing", "by": "@@someone"}, handle)
        refused = self.proof("good", "--media", "/cdn/a.png")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("Awaiting Proof", refused.stderr)
        self.assertEqual(self.read()["status"], "doing")

    def test_inside_a_turn_only_the_turns_own_account_may_be_named(self):
        result = helpers.run(["bash", BIN, "bob", "@alice/game-1", "45", "good"], env={"SDLCA_SPAWN_HOME": self.home, "SDLCA_TURN_ACCOUNT": "alice"}, timeout=60)
        self.assertEqual(result.returncode, 1)
        self.assertIn("only the turn's own account", result.stderr)

    def test_it_says_how_to_use_it_and_refuses_too_few_words(self):
        helped = helpers.run(["bash", BIN, "--help"], env={"SDLCA_SPAWN_HOME": self.home}, timeout=60)
        self.assertIn("usage: sdlca-proof", helped.stdout)
        short = helpers.run(["bash", BIN, "alice", "@alice/game-1"], env={"SDLCA_SPAWN_HOME": self.home}, timeout=60)
        self.assertEqual(short.returncode, 1)


if __name__ == "__main__":
    unittest.main()
