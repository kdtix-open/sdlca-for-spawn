# SPDX-License-Identifier: Apache-2.0
"""bin/sdlca-mcp-help: asks Claude Code for an MCP server's tool help text. A fake `claude` stands in: no network, no account, no model."""
import json
import os
import stat
import tempfile
import unittest

import helpers

TOOL = os.path.join(helpers.ROOT, "bin", "sdlca-mcp-help")


class McpHelpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        home = os.path.join(self.tmp.name, "home")
        os.makedirs(os.path.join(home, "accounts", "alice"))
        with open(os.path.join(home, "accounts", "alice", "mcp.json"), "w") as handle:
            json.dump({"mcpServers": {"suno": {"type": "http", "url": "https://example.invalid/mcp"}}}, handle)
        self.bin = os.path.join(self.tmp.name, "bin")
        os.makedirs(self.bin)
        self.log = os.path.join(self.tmp.name, "claude-args.json")
        fake = os.path.join(self.bin, "claude")
        with open(fake, "w") as handle:
            handle.write('#!/usr/bin/env python3\nimport json, os, sys\n'
                         'json.dump({"args": sys.argv[1:], "cwd": os.getcwd()}, open(%r, "w"))\n'
                         'print("### mcp__suno__thing\\nAnnotations: none\\n\\nTOOLS: 1")\n' % self.log)
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
        self.env = {"SDLCA_SPAWN_HOME": home, "PATH": self.bin + os.pathsep + os.environ["PATH"]}

    def test_it_runs_claude_with_the_account_mcp_file_and_only_toolsearch_allowed(self):
        result = helpers.run([TOOL, "alice", "suno"], env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("TOOLS: 1", result.stdout)
        with open(self.log) as handle:
            seen = json.load(handle)
        args = seen["args"]
        self.assertEqual(args[:3], ["-p", "--setting-sources", "user"])
        self.assertEqual(args[args.index("--mcp-config") + 1], os.path.join(self.env["SDLCA_SPAWN_HOME"], "accounts", "alice", "mcp.json"))
        self.assertIn("--strict-mcp-config", args)
        self.assertEqual(args[args.index("--allowedTools") + 1], "ToolSearch")  # no tool of the server may run
        self.assertIn("Do NOT call any of the server's tools", args[-1])
        self.assertIn("'suno'", args[-1])
        self.assertNotEqual(os.path.realpath(seen["cwd"]), os.path.realpath(helpers.ROOT))  # an empty temporary folder, not the repo

    def test_out_writes_a_private_copy(self):
        out = os.path.join(self.tmp.name, "report.md")
        result = helpers.run([TOOL, "alice", "suno", "--out", out], env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(out) as handle:
            self.assertIn("TOOLS: 1", handle.read())
        self.assertEqual(os.stat(out).st_mode & 0o777, 0o600)

    def test_dry_run_prints_and_does_not_call_claude(self):
        result = helpers.run([TOOL, "alice", "suno", "--dry-run"], env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would run", result.stdout)
        self.assertFalse(os.path.exists(self.log))

    def test_it_checks_its_arguments_and_stays_out_of_an_agent_turn(self):
        for args in ([], ["alice"], ["../x", "suno"], ["alice", "su no"], ["alice", "suno", "extra"], ["alice", "suno", "--bad"], ["nobody", "suno"]):
            self.assertNotEqual(helpers.run([TOOL] + args, env=self.env).returncode, 0, args)
        result = helpers.run([TOOL, "alice", "suno"], env=dict(self.env, SDLCA_TURN_ACCOUNT="alice"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not available inside an agent turn", result.stderr)
        self.assertFalse(os.path.exists(self.log))

    def test_a_failing_or_silent_claude_is_an_error(self):
        fake = os.path.join(self.bin, "claude")
        with open(fake, "w") as handle:
            handle.write("#!/bin/sh\nexit 3\n")
        self.assertNotEqual(helpers.run([TOOL, "alice", "suno"], env=self.env).returncode, 0)
        with open(fake, "w") as handle:
            handle.write("#!/bin/sh\nexit 0\n")
        self.assertNotEqual(helpers.run([TOOL, "alice", "suno"], env=self.env).returncode, 0)


if __name__ == "__main__":
    unittest.main()
