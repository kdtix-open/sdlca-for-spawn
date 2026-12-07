#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""lib/shot.mjs under node with a stand-in for playwright-core: its argument and exit-code contract, and the screenshot time limit.
Nothing is installed and no browser runs. The tests are skipped when node is not on the machine (CI has it); the syntax check in
scripts/lint.sh covers the file either way."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, run  # noqa: E402

NODE = shutil.which("node")

STUB = """
import { writeFileSync } from 'node:fs'
export const chromium = {
  async connectOverCDP(url) {
    if (process.env.STUB_CONNECT_FAIL) throw new Error('no page')
    const page = {
      viewportSize: () => ({ width: 1280, height: 720 }),
      waitForTimeout: async () => {},
      evaluate: async () => {},
      mouse: { move: async () => {}, click: async () => {} },
      screenshot: async (options) => {
        writeFileSync(process.env.STUB_RECORD, JSON.stringify(options))
        if (process.env.STUB_CRASH) throw new Error('Page crashed\\n    at secret stack line /home/someone/x.js:1')
        if (process.env.STUB_TIMEOUT) { const e = new Error('slow'); e.name = 'TimeoutError'; throw e }
        writeFileSync(options.path, 'png')
      },
    }
    return { contexts: () => [{ pages: () => [page] }], close: async () => {} }
  },
}
"""


@unittest.skipUnless(NODE, "node is not installed")
class ShotContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        lib = os.path.join(self.tmp.name, "lib")
        pkg = os.path.join(self.tmp.name, "node_modules", "playwright-core")
        os.makedirs(lib)
        os.makedirs(pkg)
        shutil.copy(os.path.join(ROOT, "lib", "shot.mjs"), lib)
        with open(os.path.join(pkg, "package.json"), "w") as handle:
            json.dump({"name": "playwright-core", "type": "module", "main": "index.js", "exports": "./index.js"}, handle)
        with open(os.path.join(pkg, "index.js"), "w") as handle:
            handle.write(STUB)
        self.record = os.path.join(self.tmp.name, "record.json")
        self.out = os.path.join(self.tmp.name, "shot.png")

    def shot(self, *args, env=None):
        full = {"STUB_RECORD": self.record}
        full.update(env or {})
        return run([NODE, os.path.join(self.tmp.name, "lib", "shot.mjs"), *args], env=full, cwd=self.tmp.name, timeout=60)

    def test_without_arguments_it_prints_usage_and_exits_2(self):
        result = self.shot()
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: shot.mjs", result.stderr)

    def test_an_endpoint_that_is_not_on_this_machine_is_refused_with_2(self):
        for url in ("http://example.com:9222", "http://10.0.0.5:9222", "http://127.0.0.1.evil.example:9222"):
            with self.subTest(url=url):
                result = self.shot(url, self.out, "0")
                self.assertEqual(result.returncode, 2)
                self.assertIn("not on this machine", result.stderr)
                self.assertFalse(os.path.exists(self.record))

    def test_a_page_that_cannot_be_reached_exits_5(self):
        result = self.shot("http://127.0.0.1:9222", self.out, "0", env={"STUB_CONNECT_FAIL": "1"})
        self.assertEqual(result.returncode, 5)
        self.assertFalse(os.path.exists(self.out))

    def test_a_plain_picture_is_saved_and_given_75_seconds(self):
        result = self.shot("http://127.0.0.1:9222", self.out, "0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(os.path.exists(self.out))
        with open(self.record) as handle:
            options = json.load(handle)
        self.assertEqual(options["timeout"], 75000)  # the sdlca-look cap (CAP_FRAME 85) is built on this number
        self.assertEqual(options["path"], self.out)

    def fake_spawn(self, yaw):
        """A stand-in `spawn` whose `client where` always says the camera is at this yaw (the aim cannot change it)."""
        bin_dir = os.path.join(self.tmp.name, "bin")
        os.makedirs(bin_dir, exist_ok=True)
        path = os.path.join(bin_dir, "spawn")
        with open(path, "w") as handle:
            handle.write("#!/bin/sh\necho 'position: (0.0, 24.0, 0.0)'\necho 'look: yaw %d, pitch 0'\n" % yaw)
        os.chmod(path, 0o755)
        return {"PATH": bin_dir + os.pathsep + os.environ.get("PATH", "")}

    def test_an_aim_that_is_not_reached_says_so_but_still_saves_the_picture(self):
        env = self.fake_spawn(0)  # the camera stays at yaw 0 although 90 was asked
        result = self.shot("http://127.0.0.1:9222", self.out, "0", "90", "0", "body", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("WARNING the aim was NOT reached: wanted yaw 90 pitch 0, the look is yaw 0 pitch 0", result.stderr)
        self.assertTrue(os.path.exists(self.out))

    def test_an_aim_that_is_reached_gives_no_warning(self):
        env = self.fake_spawn(90)
        result = self.shot("http://127.0.0.1:9222", self.out, "0", "90", "0", "body", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("NOT reached", result.stderr)
        self.assertIn("look is now yaw 90 pitch 0", result.stderr)

    def test_a_page_too_busy_to_answer_exits_3(self):
        result = self.shot("http://localhost:9222", self.out, "0", env={"STUB_TIMEOUT": "1"})
        self.assertEqual(result.returncode, 3)
        self.assertIn("busy drawing", result.stderr)

    def test_a_page_that_crashes_gets_one_plain_line_status_7_and_a_trace_line_without_the_stack(self):
        trace = os.path.join(self.tmp.name, "trace.jsonl")
        result = self.shot("http://localhost:9222", self.out, "0", env={"STUB_CRASH": "1", "SDLCA_TRACE_FILE": trace})
        self.assertEqual(result.returncode, 7)
        self.assertIn("the screenshot failed (Error): Page crashed", result.stderr)
        self.assertNotIn("secret stack", result.stderr)
        with open(trace, encoding="utf-8") as handle:
            rows = [json.loads(line) for line in handle if line.strip()]
        crash = [r for r in rows if r["ev"] == "shot.error"]
        self.assertEqual(len(crash), 1)
        self.assertEqual(crash[0]["msg"], "Page crashed")
        self.assertNotIn("secret", json.dumps(rows))

    def test_the_trace_file_gets_plain_lines_only(self):
        trace = os.path.join(self.tmp.name, "trace.jsonl")
        result = self.shot("http://127.0.0.1:9222", self.out, "0", env={"SDLCA_TRACE_FILE": trace, "SDLCA_TURN_ID": 't"1'})
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(trace) as handle:
            rows = [json.loads(line) for line in handle]
        self.assertIn("shot.screenshot", [row["ev"] for row in rows])
        self.assertEqual({row["turn"] for row in rows}, {'t"1'})  # JSON escapes the quote; nothing breaks the line


@unittest.skipUnless(NODE, "node is not installed")
class ShotSyntax(unittest.TestCase):
    def test_the_file_parses(self):
        result = run([NODE, "--check", os.path.join(ROOT, "lib", "shot.mjs")], timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
