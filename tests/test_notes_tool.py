# SPDX-License-Identifier: Apache-2.0
"""bin/sdlca-notes: status, read and post for the shared notes file of every served world. Local git folders only: no network, no account."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import helpers

TOOL = os.path.join(helpers.ROOT, "bin", "sdlca-notes")
NOTES = "docs/notes-for-sdlca-for-spawn.md"
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]


def git(cwd, *args):
    return subprocess.run(GIT + list(args), cwd=cwd, capture_output=True, text=True, check=True).stdout


class NotesToolTests(unittest.TestCase):
    def setUp(self):
        base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, base, True)
        self.base = base
        self.remote = os.path.join(base, "remote.git")
        git(base, "init", "-q", "--bare", "-b", "main", self.remote)
        self.clone = os.path.join(base, "clone")
        self.other = os.path.join(base, "other")
        git(base, "clone", "-q", self.remote, self.clone)
        os.makedirs(os.path.join(self.clone, "docs"))
        with open(os.path.join(self.clone, NOTES), "w", encoding="utf-8") as handle:
            handle.write("# notes\n\n## first entry\nhello\n")
        git(self.clone, "add", ".")
        git(self.clone, "commit", "-q", "-m", "start")
        git(self.clone, "push", "-q", "origin", "HEAD:main")
        git(self.clone, "branch", "-q", "--set-upstream-to=origin/main")
        git(self.clone, "config", "user.name", "t")  # the tool commits with whatever the clone is set up with
        git(self.clone, "config", "user.email", "t@example.invalid")
        git(base, "clone", "-q", self.remote, self.other)
        self.home = os.path.join(base, "home")
        self.acc = os.path.join(self.home, "accounts", "alice")
        os.makedirs(self.acc)
        with open(os.path.join(self.home, "worlds.json"), "w", encoding="utf-8") as handle:
            json.dump({"worlds": {"w1": {"address": "@alice/game-1", "clone_path": self.clone, "accounts": ["alice"]},
                                  "w2": {"address": "@alice/bare", "clone_path": os.path.join(base, "bare"), "accounts": ["alice"]},
                                  "w3": {"address": "@bob/other", "clone_path": self.other, "accounts": ["bob"]}}}, handle)
        os.makedirs(os.path.join(base, "bare"))
        self.env = {"ACCOUNT": "alice", "OWNER": "alice", "SDLCA_SPAWN_HOME": self.home, "ACC": self.acc,
                    "SDLCA_NOTES_ASSISTED_BY": "Claude Code test-model"}

    def run_tool(self, *args, stdin=None, env=None):
        full = dict(self.env)
        full.update(env or {})
        return helpers.run([sys.executable, "-I", "-B", TOOL, *args], env=full, stdin=stdin)

    def push_from_other(self, text):
        git(self.other, "pull", "-q", "--ff-only")
        with open(os.path.join(self.other, NOTES), "a", encoding="utf-8") as handle:
            handle.write(text)
        git(self.other, "commit", "-q", "-am", "savi edits")
        git(self.other, "push", "-q", "origin", "HEAD:main")

    def test_status_then_read_then_a_new_entry_is_counted_once(self):
        first = self.run_tool("status")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("@alice/game-1: never read; 1 entries", first.stdout)
        self.assertNotIn("@alice/bare", first.stdout)  # a clone with no notes file is skipped
        self.assertNotIn("@bob/other", first.stdout)  # a world the account does not serve is never listed
        read = self.run_tool("read", "@alice/game-1")
        self.assertIn("first entry", read.stdout)
        self.assertIn("nothing new", self.run_tool("status").stdout)
        self.push_from_other("\n## second entry\nfrom savi\n")
        said = self.run_tool("status").stdout
        self.assertIn("1 new (newest: second entry)", said)
        out = self.run_tool("read", "@alice/game-1").stdout
        self.assertIn("from savi", out)
        self.assertNotIn("hello", out)  # only what is new
        self.assertIn("nothing new", self.run_tool("status").stdout)

    def test_read_last_prints_the_newest_entries_whether_read_or_not(self):
        self.run_tool("read", "@alice/game-1")
        out = self.run_tool("read", "@alice/game-1", "--last", "1").stdout
        self.assertIn("first entry", out)
        self.assertEqual(self.run_tool("read", "@alice/game-1", "--last", "0").returncode, 1)

    def test_a_world_that_is_not_served_is_refused(self):
        for cmd in (("read", "@bob/other"), ("status", "@bob/other")):
            result = self.run_tool(*cmd)
            self.assertEqual(result.returncode, 1, cmd)
            self.assertIn("does not serve", result.stderr)

    def test_post_adds_a_labeled_entry_commits_it_with_the_disclosure_and_pushes(self):
        result = self.run_tool("post", "@alice/game-1", "--to", "Savi", "a title", stdin="the body line\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("posted to @alice/game-1", result.stdout)
        git(self.other, "pull", "-q", "--ff-only")
        with open(os.path.join(self.other, NOTES), encoding="utf-8") as handle:
            text = handle.read()
        self.assertRegex(text, r"## \d{4}-\d\d-\d\d \d\d:\d\d · Claude session sdlca-for-spawn \(AI\) → Savi: a title\nthe body line\nSigned: Claude session sdlca-for-spawn \(AI\), ")
        self.assertIn("first entry", text)  # appended, nothing replaced
        message = git(self.other, "log", "-1", "--format=%B")
        self.assertIn("Assisted-by: Claude Code test-model", message)
        self.assertNotIn("Signed-off-by", message)

    def test_dry_run_shows_the_entry_and_changes_nothing(self):
        before = git(self.clone, "rev-parse", "HEAD")
        result = self.run_tool("post", "@alice/game-1", "--dry-run", "t", stdin="body")
        self.assertIn("## ", result.stdout)
        self.assertIn("nothing was written", result.stdout)
        self.assertEqual(git(self.clone, "rev-parse", "HEAD"), before)
        self.assertEqual(git(self.clone, "status", "--porcelain"), "")

    def test_post_refuses_without_disclosure_with_a_token_shaped_body_or_for_a_missing_file(self):
        no_ai = self.run_tool("post", "@alice/game-1", "t", stdin="x", env={"SDLCA_NOTES_ASSISTED_BY": ""})
        self.assertEqual(no_ai.returncode, 1)
        self.assertIn("SDLCA_NOTES_ASSISTED_BY", no_ai.stderr)
        secret = self.run_tool("post", "@alice/game-1", "t", stdin="here: sak_" + "a" * 20)
        self.assertEqual(secret.returncode, 1)
        self.assertIn("token", secret.stderr)
        self.assertEqual(self.run_tool("post", "@alice/game-1", "ok", stdin="fine").returncode, 0)  # positive control: the same call works
        missing = self.run_tool("post", "@alice/bare", "t", stdin="x")
        self.assertEqual(missing.returncode, 1)
        self.assertIn("--create", missing.stderr)
        for bad in ("", "two\nlines", "x" * 200):
            self.assertEqual(self.run_tool("post", "@alice/game-1", bad, stdin="x").returncode, 1, repr(bad[:10]))

    def test_the_signer_must_say_it_is_an_ai(self):
        result = self.run_tool("post", "@alice/game-1", "t", stdin="x", env={"SDLCA_NOTES_SIGNER": "A Person"})
        self.assertEqual(result.returncode, 1)
        self.assertIn("(AI)", result.stderr)

    def test_it_does_not_run_inside_an_agent_turn_or_outside_an_account(self):
        inside = self.run_tool("status", env={"SDLCA_TURN_ACCOUNT": "alice"})
        self.assertEqual(inside.returncode, 1)
        self.assertIn("not available inside an agent turn", inside.stderr)
        outside = helpers.run([sys.executable, "-I", "-B", TOOL, "status"], env={})
        self.assertEqual(outside.returncode, 1)
        self.assertIn("sdlca-as", outside.stderr)

    def test_uncommitted_changes_in_the_notes_file_stop_a_post(self):
        with open(os.path.join(self.clone, NOTES), "a", encoding="utf-8") as handle:
            handle.write("local edit\n")
        result = self.run_tool("post", "@alice/game-1", "t", stdin="x")
        self.assertEqual(result.returncode, 1)
        self.assertIn("uncommitted", result.stderr)


if __name__ == "__main__":
    unittest.main()
