# SPDX-License-Identifier: Apache-2.0
"""sdlca-asset: the command an agent may run to upload a finished model or a look's picture. Against the same stand-in Spawn as sdlca-body."""
import os
import unittest

import helpers
import test_body as tb

BIN = os.path.join(helpers.ROOT, "bin", "sdlca-asset")


class AssetTests(tb.CarryTests):
    def asset(self, *args, env=None):
        return helpers.run([BIN] + list(args), env=self.merged(env), timeout=90)

    def test_the_default_uploads_and_prints_the_address_without_body_hints(self):
        self.answer("PUT", self.assets + self.name, (201, self.carried()))
        result = self.asset("alice", "@alice/game-1", self.path)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(self.address, result.stdout)
        self.assertNotIn("--wear", result.stdout)
        self.assertNotIn("sdlca-body <account>", result.stdout)
        self.assertEqual(self.sequence(), [("GET", "/api/agent/v1/me"), ("PUT", self.assets + self.name)])
        self.assertNoToken(result)

    def test_a_model_without_a_skeleton_is_fine_for_a_prop(self):
        self.glb = tb.glb_bytes(extra=500, skins=0)
        with open(self.path, "wb") as handle:
            handle.write(self.glb)
        import hashlib
        self.sha = hashlib.sha256(self.glb).hexdigest()
        self.name = "value.%s.glb" % self.sha
        self.address = "https://www.spawn.co/cdn/" + self.name
        self.answer("PUT", self.assets + self.name, (201, self.carried()))
        result = self.asset("alice", "@alice/game-1", self.path)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(self.address, result.stdout)

    def test_a_dry_run_changes_nothing(self):
        result = self.asset("alice", "@alice/game-1", self.path, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.sequence(), [("GET", "/api/agent/v1/me")])

    def test_a_dry_run_says_nothing_about_the_agents_body_or_apply(self):
        result = self.asset("alice", "@alice/game-1", self.path, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        for words in ("sdlca-asset: account alice", "Run it again without --dry-run to upload."):
            self.assertIn(words, result.stdout)
        for words in ("wears now", "linked to", "paid by", "--apply", "sdlca-body"):
            self.assertNotIn(words, result.stdout)

    def traced(self):
        import json
        with open(os.path.join(self.account, "trace.jsonl"), encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if '"asset.upload"' in line]

    def test_the_trace_records_dry_run_as_a_number(self):
        self.assertEqual(self.asset("alice", "@alice/game-1", self.path, "--dry-run").returncode, 0)
        self.answer("PUT", self.assets + self.name, (201, self.carried()))
        self.assertEqual(self.asset("alice", "@alice/game-1", self.path).returncode, 0)
        records = self.traced()
        self.assertEqual([r.get("dry_run") for r in records], [1, 0])

    def test_an_agent_turn_may_name_only_its_own_account(self):
        result = self.asset("alice", "@alice/game-1", self.path, env={"SDLCA_TURN_ACCOUNT": "bob"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("only the turn's own account", result.stderr)
        self.assertEqual(self.sequence(), [])
        ok = self.asset("alice", "@alice/game-1", self.path, "--dry-run", env={"SDLCA_TURN_ACCOUNT": "alice"})
        self.assertEqual(ok.returncode, 0, ok.stderr)

    def test_odd_arguments_are_refused_before_anything_is_asked(self):
        for args in (("alice",), ("alice", "@alice/game-1"), ("alice", "game-1", self.path), ("alice", "@alice/game-1", "-x"),
                     ("alice", "@alice/game-1", self.path, "--apply"), ("../x", "@alice/game-1", self.path)):
            result = self.asset(*args)
            self.assertNotEqual(result.returncode, 0, args)
        self.assertEqual(self.sequence(), [])

    def test_only_a_real_model_is_taken(self):
        not_a_model = os.path.join(self.folder, "notes.glb")
        with open(not_a_model, "wb") as handle:
            handle.write(b"just text, not a model\n")
        result = self.asset("alice", "@alice/game-1", not_a_model)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.sequence(), [])

    # A look's picture can be carried too, so a card can show it (the board takes a /cdn/ link): PNG, JPEG or WebP, at most 4 MB.
    def make_picture(self, trailing=b"", name="look.png", folder=None):
        import hashlib
        data = tb.png_bytes(trailing=trailing)
        path = os.path.join(folder or self.folder, name)
        with open(path, "wb") as handle:
            handle.write(data)
        sha = hashlib.sha256(data).hexdigest()
        self.name = "value.%s.png" % sha
        self.address = "https://www.spawn.co/cdn/" + self.name
        self.sha, self.glb = sha, data
        return path

    def test_a_picture_is_carried_with_its_own_name_and_prints_the_link(self):
        path = self.make_picture()
        self.answer("PUT", self.assets + self.name, (201, self.carried()))
        result = self.asset("alice", "@alice/game-1", path)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(self.address, result.stdout)
        self.assertNotIn("--wear", result.stdout)
        self.assertEqual(self.sequence(), [("GET", "/api/agent/v1/me"), ("PUT", self.assets + self.name)])
        self.assertNoToken(result)

    def test_a_picture_dry_run_says_it_is_a_picture_and_sends_nothing(self):
        result = self.asset("alice", "@alice/game-1", self.make_picture(), "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("picture:", result.stdout)
        self.assertIn("PNG", result.stdout)
        self.assertEqual(self.sequence(), [("GET", "/api/agent/v1/me")])

    def test_a_file_that_only_looks_like_a_picture_by_name_is_refused(self):
        path = os.path.join(self.folder, "notes.png")
        with open(path, "wb") as handle:
            handle.write(b"just text, not a picture\n")
        result = self.asset("alice", "@alice/game-1", path)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.sequence(), [])

    def test_a_picture_over_four_megabytes_is_refused(self):
        result = self.asset("alice", "@alice/game-1", self.make_picture(trailing=b"\0" * (4 * 1024 * 1024 + 10)))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("4 MB", result.stderr)
        self.assertEqual(self.sequence(), [])

    def test_inside_a_turn_a_picture_must_be_under_tmp(self):
        turn = {"SDLCA_TURN_ACCOUNT": "alice"}
        if not os.path.isdir("/var/tmp"):
            self.skipTest("no /var/tmp to put a picture outside /tmp")
        import tempfile
        with tempfile.TemporaryDirectory(dir="/var/tmp") as elsewhere:
            outside = self.make_picture(folder=elsewhere)
            result = self.asset("alice", "@alice/game-1", outside, "--dry-run", env=turn)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("under /tmp", result.stderr)
            self.assertEqual(self.sequence(), [])
        if os.path.realpath(self.folder).startswith("/tmp/"):
            inside = self.make_picture()
            ok = self.asset("alice", "@alice/game-1", inside, "--dry-run", env=turn)
            self.assertEqual(ok.returncode, 0, ok.stderr)

    def test_a_person_outside_a_turn_may_carry_a_picture_from_anywhere(self):
        import tempfile
        if not os.path.isdir("/var/tmp"):
            self.skipTest("no /var/tmp")
        with tempfile.TemporaryDirectory(dir="/var/tmp") as elsewhere:
            result = self.asset("alice", "@alice/game-1", self.make_picture(folder=elsewhere), "--dry-run")
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_world_that_is_not_the_agents_is_refused(self):
        result = self.asset("alice", "@alice/elsewhere", self.path)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual([c for c in self.sequence() if c[0] == "PUT"], [])

    def test_a_forged_asset_mode_does_not_let_a_turn_change_a_body(self):
        env = self.merged({"SDLCA_TURN_ACCOUNT": "alice", "SDLCA_ASSET_MODE": "1", "ACC": self.account, "ACCOUNT": "alice", "SPAWN_TOKEN_FILE": self.token_file})
        for args in (["--reset", "char-1", "--apply"], ["--wear", "muse", "--apply"], [self.picture, "--apply"]):
            result = helpers.run(["python3", "-I", "-B", os.path.join(helpers.ROOT, "lib", "body.py")] + args, env=env, timeout=60)
            self.assertNotEqual(result.returncode, 0, args)
            self.assertIn("an agent turn may not change a body", result.stdout + result.stderr)
        self.assertEqual(self.sequence(), [])

    def test_help(self):
        result = self.asset("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage: sdlca-asset", result.stdout)


# CarryTests' own tests would run again under this subclass; only the asset tests belong here.
for name in [n for n in dir(tb.CarryTests) if n.startswith("test_")]:
    setattr(AssetTests, name, None)

if __name__ == "__main__":
    unittest.main()
