# SPDX-License-Identifier: Apache-2.0
"""lib/command.py: the owner's presence commands, and nothing else, are commands."""
import json
import os
import unittest

import helpers

SCRIPT = os.path.join(helpers.ROOT, "lib", "command.py")


def run(text, sender="@alice", kind="chat_mention", env=None):
    event = json.dumps({"kind": kind, "chat": {"from": sender, "text": text}})
    full = {"OWNER": "alice"}
    full.update(env or {})
    result = helpers.run(["python3", "-I", "-B", SCRIPT], env=full, stdin=event)
    return result.stdout.strip()


class CommandTests(unittest.TestCase):
    def test_the_commands(self):
        self.assertEqual(run("/spawn"), "join 3600")
        self.assertEqual(run("@@alice_helper /spawn"), "join 3600")
        self.assertEqual(run("@@alice_helper /spawn ttl 600"), "join 600")
        self.assertEqual(run("/SPAWN TTL 600"), "join 600")
        self.assertEqual(run("@@a /leave"), "leave")
        self.assertEqual(run("@@a /spawn then look at me"), "join 3600 then")
        self.assertEqual(run("/spawn ttl 600 then look at me in the room"), "join 600 then")
        self.assertEqual(run("/spawn then"), "-")
        self.assertEqual(run("/leave then look"), "-")
        self.assertEqual(run("/spawn ttl 5 then look"), "-")
        self.assertEqual(run("/spawn near me"), "join 3600 near")
        self.assertEqual(run("@@a /Spawn NEAR me"), "join 3600 near")
        self.assertEqual(run("/spawn ttl 600 near me"), "join 600 near")
        self.assertEqual(run("/spawn near me then say hi"), "join 3600 near then")
        self.assertEqual(run("/spawn ttl 600 near me then say hi"), "join 600 near then")
        self.assertEqual(run("/spawn", env={"SDLCA_PRESENCE_TTL": "900"}), "join 900")
        self.assertEqual(run("/spawn", env={"SDLCA_PRESENCE_TTL": "abc"}), "join 3600")

    def test_everything_else_goes_to_the_agent(self):
        for text in ("/spawn now please", "please /spawn", "/spawn ttl", "/spawn ttl 5", "/spawn ttl 99999", "/spawn ttl -1", "/spawn ttl 6e2", "/leave now", "hello", "", "/spawn near", "/spawn near me please", "/spawn near you", "/spawn ttl 5 near me", "/spawn ttl 600 near", "/spawn near me then", "/leave near me"):
            self.assertEqual(run(text), "-", text)

    def test_only_the_owner_can_give_one(self):
        self.assertEqual(run("/spawn", sender="@carol"), "-")
        self.assertEqual(run("/spawn near me", sender="@carol"), "-")
        self.assertEqual(run("/spawn", sender="@@alice_helper"), "-")
        self.assertEqual(run("/spawn", env={"OWNER": ""}), "-")
        self.assertEqual(run("/spawn", kind="friend_request"), "-")

    def test_odd_input_is_not_a_command(self):
        result = helpers.run(["python3", "-I", "-B", SCRIPT], env={"OWNER": "alice"}, stdin="not json")
        self.assertEqual(result.stdout.strip(), "-")


if __name__ == "__main__":
    unittest.main()
