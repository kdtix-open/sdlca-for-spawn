# SPDX-License-Identifier: Apache-2.0
"""lib/audit.py and bin/sdlca-audit: the audit log of an agent turn's tools. No network, no account, no Claude Code: hook documents are made here."""
import io
import json
import os
import sys
import tempfile
import unittest

import helpers

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
import audit  # noqa: E402
import costs  # noqa: E402

TOOL = os.path.join(helpers.ROOT, "bin", "sdlca-audit")
FAKE_SLACK = "xox" + "b-1234567890-abc"  # built here so the secrets scan does not take a test string for a token
SECRETS = ("sak_abcdef123456", "SECRETSIG", FAKE_SLACK, "hunter2", "Bearer abcdefgh12345678")
SIGNED = "https://cdn1.example.com/a/6ca6a97e-94ca-490a-b9e4-5956fe5f06b9.mp3?Expires=1&Signature=SECRETSIG"


def payload(event, name, given, **more):
    document = {"hook_event_name": event, "tool_name": name, "tool_use_id": "tu_1", "tool_input": given, "cwd": "/home/u/repos/owner/world"}
    document.update(more)
    return document


def bash(command, event="PreToolUse", **more):
    return payload(event, "Bash", {"command": command}, **more)


class ShapeTests(unittest.TestCase):
    def test_a_link_loses_its_query_user_fragment_and_ids(self):
        self.assertEqual(audit.shape_url(SIGNED), ("https://cdn1.example.com/a/<id>.mp3", "cdn1.example.com", True))
        self.assertEqual(audit.shape_url("https://user" + ":pw@" + "Host.Example.com:8443/x/y#frag")[:2], ("https://host.example.com:8443/x/y", "host.example.com:8443"))
        self.assertEqual(audit.shape_url("https://h.example.com/")[0], "https://h.example.com")
        self.assertEqual(audit.shape_url("https://h.example.com/api/v1/" + "a" * 40)[0], "https://h.example.com/api/v1/<id>")
        self.assertEqual(audit.shape_url("ftp://h.example.com/x")[0], "<url>")
        self.assertEqual(audit.shape_url("https://")[0], "<url>")

    def test_a_curl_download_keeps_its_host_and_program_and_nothing_secret(self):
        fields = audit.bash_fields('curl -sS -H "Authorization: Bearer sak_abcdef123456" -o /tmp/x.mp3 "%s" && echo done' % SIGNED)
        self.assertEqual(fields["programs"], ["curl", "echo"])
        self.assertEqual(fields["hosts"], ["cdn1.example.com"])
        self.assertIn("signed_url", fields["flags"])
        self.assertIn("https://cdn1.example.com/a/<id>.mp3", fields["cmd"])
        self.assertIn("-o /tmp/x.mp3", fields["cmd"])
        for secret in SECRETS:
            self.assertNotIn(secret, json.dumps(fields))

    def test_headers_bodies_users_and_assignments_are_removed(self):
        fields = audit.bash_fields("API_TOKEN=hunter2 curl -u me:hunter2 -d 'pw=hunter2' --header=X:hunter2 -F f=@x https://a.example.com/p")
        self.assertNotIn("hunter2", json.dumps(fields))
        self.assertEqual(fields["programs"], ["curl"])  # VAR=value is not the program
        self.assertEqual(fields["hosts"], ["a.example.com"])
        self.assertIn("secret_redacted", fields["flags"])
        self.assertEqual(audit.bash_fields("env FOO=1 sudo -n git status | head")["programs"], ["git", "head"])

    def test_an_unbalanced_quote_is_still_scrubbed_and_flagged(self):
        fields = audit.bash_fields("curl 'https://a.example.com/x?sig=SECRETSIG -H Bearer abcdefgh12345678")
        self.assertIn("unparsed", fields["flags"])
        self.assertNotIn("SECRETSIG", json.dumps(fields))
        self.assertNotIn("abcdefgh12345678", json.dumps(fields))

    def test_a_long_command_is_cut(self):
        self.assertLessEqual(len(audit.bash_fields("echo " + "a" * 5000)["cmd"]), 300)


class RecordTests(unittest.TestCase):
    environ = {"SDLCA_TURN_ID": "t1-2", "ACC": "/x/accounts/lanthief", "SDLCA_TURN_ACCOUNT": "lanthief"}

    def test_an_extension_tool_keeps_its_server_tool_and_argument_names_not_values(self):
        record = audit.record_of(payload("PreToolUse", "mcp__suno__audio-create", {"prompt": "my secret lyrics hunter2", "tags": "lofi", "token": "sak_abcdef123456"}), self.environ)
        self.assertEqual((record["kind"], record["server"], record["name"], record["phase"]), ("mcp", "suno", "audio-create", "attempt"))
        self.assertEqual(record["args"], ["prompt", "tags", "token"])
        self.assertNotIn("hunter2", json.dumps(record))
        self.assertNotIn("sak_abcdef", json.dumps(record))
        self.assertEqual((record["turn"], record["account"], record["where"], record["id"]), ("t1-2", "lanthief", "owner/world", "tu_1"))

    def test_a_file_tool_keeps_the_path_and_never_the_content(self):
        record = audit.record_of(payload("PreToolUse", "Write", {"file_path": "/tmp/x.txt", "content": "sak_abcdef123456 " + FAKE_SLACK}), self.environ)
        self.assertEqual((record["kind"], record["path"]), ("file", "/tmp/x.txt"))
        self.assertNotIn("content", record)
        self.assertNotIn("sak_", json.dumps(record))

    def test_a_web_call_keeps_the_host_only(self):
        record = audit.record_of(payload("PreToolUse", "WebFetch", {"url": SIGNED, "prompt": "hunter2"}), self.environ)
        self.assertEqual((record["kind"], record["hosts"]), ("web", ["cdn1.example.com"]))
        self.assertNotIn("SECRETSIG", json.dumps(record))
        self.assertNotIn("hunter2", json.dumps(record))

    def test_a_done_record_has_the_outcome_size_and_time_and_not_the_text(self):
        record = audit.record_of(bash("echo hi", "PostToolUse", tool_response={"stdout": "sak_abcdef123456", "stderr": "", "interrupted": False}, duration_ms=42), self.environ)
        self.assertEqual((record["phase"], record["outcome"], record["bytes"], record["dur_ms"]), ("done", "ok", 16, 42))
        self.assertNotIn("sak_", json.dumps(record))
        self.assertEqual(audit.record_of(bash("sleep 9", "PostToolUse", tool_response={"stdout": "", "stderr": "", "interrupted": True}), self.environ)["outcome"], "interrupted")
        self.assertEqual(audit.record_of(payload("PostToolUse", "mcp__a__b", {}, tool_response={"isError": True, "content": []}), self.environ)["outcome"], "error")

    def test_other_events_are_ignored_and_the_account_comes_from_the_folder_when_not_in_a_turn(self):
        self.assertIsNone(audit.record_of({"hook_event_name": "UserPromptSubmit", "prompt": "hi"}, self.environ))
        record = audit.record_of(bash("ls"), {"ACC": "/x/accounts/alice/", "SDLCA_TURN_ID": "t9"})
        self.assertEqual(record["account"], "alice")


class CostTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.acc = os.path.join(self.tmp.name, "accounts", "alice")
        os.makedirs(self.acc)
        self.env = {"ACC": self.acc, "SDLCA_TURN_ID": "t1", "SDLCA_SPAWN_HOME": self.tmp.name}

    def call(self, name, given, uid, state="ok"):
        for event, more in (("PreToolUse", {}), ("PostToolUse", {"tool_response": {"isError": state == "error"}})):
            helpers.run([TOOL, "hook"], env=self.env, stdin=json.dumps(payload(event, "mcp__suno__" + name, given, tool_use_id=uid, **more)))

    def seed(self):
        self.call("audio-create", {"title": "x", "lyrics": "secret words", "idempotency_key": "k1"}, "a")
        self.call("audio-create", {"title": "y", "max_mode": True}, "b")
        self.call("audio-create", {"title": "z"}, "c", "error")  # failed: nothing spent
        self.call("audio-stems-create", {"id": "c1", "mode": "twelve", "idempotency_key": "k"}, "d")
        self.call("audio-download", {"id": "c1"}, "e")  # asked without confirm: spends nothing
        self.call("audio-download", {"id": "c1", "confirm": True, "format": "mp3"}, "f")
        self.call("audio-covers-create", {"id": "c1"}, "g")

    def test_only_plain_switches_are_kept_as_values(self):
        record = audit.record_of(payload("PreToolUse", "mcp__suno__audio-create", {"lyrics": "my words", "mode": "twelve", "confirm": True, "max_mode": "Hello World!", "title": "t"}),
                                 {"SDLCA_TURN_ID": "t", "ACC": "/x/accounts/alice"})
        self.assertEqual(record["vals"], {"mode": "twelve", "confirm": True})
        self.assertNotIn("my words", json.dumps(record))

    def test_the_estimate_prices_finished_calls_from_the_table_and_says_what_it_cannot(self):
        self.seed()
        report = json.loads(helpers.run([TOOL, "cost", "alice", "--json"], env=self.env).stdout)
        self.assertEqual((report["credits"], report["downloads"]), (10 + 10 + 50, 1))  # two makes, one twelve-part split, one confirmed download
        self.assertEqual(report["by_tool"]["audio-create"]["calls"], 2)
        self.assertEqual(report["unpriced_calls"], {"audio-covers-create": 1})
        self.assertEqual(report["max_mode_calls"], 1)
        self.assertEqual(report["plan"]["song_credits"], 2500)
        self.assertEqual(report["usd_at_list_price"], round(70 * 0.008 + 2.99, 2))
        text = helpers.run([TOOL, "cost", "alice"], env=self.env).stdout
        for words in ("about 70", "downloads about 1", "Max Mode", "not priced", "account-usage", "subject to change"):
            self.assertIn(words, text)

    def test_cost_is_for_the_owner_and_checks_its_arguments(self):
        self.assertNotEqual(helpers.run([TOOL, "cost", "alice"], env=dict(self.env, SDLCA_TURN_ACCOUNT="alice")).returncode, 0)
        self.assertNotEqual(helpers.run([TOOL, "cost", "alice", "../x"], env=self.env).returncode, 0)
        self.assertNotEqual(helpers.run([TOOL, "cost", "alice", "nosuch"], env=self.env).returncode, 0)
        self.assertNotEqual(helpers.run([TOOL, "cost", "alice", "suno", "more"], env=self.env).returncode, 0)

    def test_the_table_is_complete(self):
        table = costs.load_table("suno")
        self.assertEqual((table["plan"]["song_credits"], table["plan"]["downloads"], table["plan"]["usd_per_month"]), (2500, 20, 10))
        self.assertEqual(costs.price_of(table, "audio-stems-create", {"mode": "two"}), (10, 0))
        self.assertEqual(costs.price_of(table, "audio-download", {"confirm": True}), (0, 1))
        self.assertIsNone(costs.price_of(table, "audio-covers-create", {}))


class HookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.acc = os.path.join(self.tmp.name, "accounts", "alice")
        os.makedirs(self.acc)
        self.env = {"ACC": self.acc, "SDLCA_TURN_ID": "t1", "SDLCA_SPAWN_HOME": self.tmp.name}

    def lines(self):
        try:
            with open(os.path.join(self.acc, "audit.jsonl")) as handle:
                return [json.loads(line) for line in handle]
        except FileNotFoundError:
            return []

    def test_the_hook_writes_one_private_line_per_event_prints_nothing_and_exits_0(self):
        for event in ("PreToolUse", "PostToolUse"):
            result = helpers.run([TOOL, "hook"], env=self.env, stdin=json.dumps(bash("echo hi", event, tool_response={"stdout": "hi"})))
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        self.assertEqual([line["phase"] for line in self.lines()], ["attempt", "done"])
        self.assertEqual(os.stat(os.path.join(self.acc, "audit.jsonl")).st_mode & 0o777, 0o600)

    def test_garbage_empty_input_and_a_missing_folder_never_fail_the_call(self):
        for stdin in ("", "not json", "[]", "null", '{"hook_event_name": "PreToolUse", "tool_input": 5}', "\x00" * 10):
            result = helpers.run([TOOL, "hook"], env=self.env, stdin=stdin)
            self.assertEqual((result.returncode, result.stdout), (0, ""), stdin)
        result = helpers.run([TOOL, "hook"], env={"SDLCA_TURN_ID": "t"}, stdin=json.dumps(bash("ls")))  # no ACC: nowhere to write
        self.assertEqual((result.returncode, result.stdout), (0, ""))
        audit.hook(io.StringIO(json.dumps(bash("ls"))), {"ACC": os.path.join(self.tmp.name, "no", "such", "folder")})  # an unwritable place does not raise

    def test_sdlca_audit_0_turns_it_off(self):
        helpers.run([TOOL, "hook"], env=dict(self.env, SDLCA_AUDIT="0"), stdin=json.dumps(bash("ls")))
        self.assertEqual(self.lines(), [])

    def test_the_file_rotates_at_its_limit(self):
        env = dict(self.env, SDLCA_AUDIT_MAX_KB="1")
        for _ in range(40):
            helpers.run([TOOL, "hook"], env=env, stdin=json.dumps(bash("echo " + "a" * 100)))
        self.assertTrue(os.path.exists(os.path.join(self.acc, "audit.jsonl.1")))
        self.assertLess(os.path.getsize(os.path.join(self.acc, "audit.jsonl")), 4096)

    def test_no_secret_shaped_string_reaches_the_file_whatever_the_tool(self):
        documents = [bash('curl -H "Authorization: Bearer sak_abcdef123456" "%s" -d hunter2' % SIGNED),
                     payload("PreToolUse", "mcp__s__t", {"a": FAKE_SLACK, "hunter2": 1}),
                     payload("PreToolUse", "Edit", {"file_path": "/tmp/f", "old_string": "sak_abcdef123456", "new_string": "hunter2"}),
                     payload("PostToolUse", "Bash", {"command": "echo"}, tool_response={"stdout": "sak_abcdef123456 hunter2", "stderr": "SECRETSIG"})]
        for document in documents:
            helpers.run([TOOL, "hook"], env=self.env, stdin=json.dumps(document))
        with open(os.path.join(self.acc, "audit.jsonl")) as handle:
            text = handle.read()
        for secret in ("sak_abcdef123456", "SECRETSIG", FAKE_SLACK, "Bearer abcdefgh"):
            self.assertNotIn(secret, text)
        self.assertNotIn("hunter2", text.replace('"hunter2"', ""))  # an argument NAME may be called that; a value never appears

    def seed(self):
        events = [bash("curl -o /tmp/a.mp3 '%s'" % SIGNED, "PreToolUse", tool_use_id="u1"),
                  bash("curl -o /tmp/a.mp3 '%s'" % SIGNED, "PostToolUse", tool_use_id="u1", tool_response={"stdout": ""}),
                  payload("PreToolUse", "mcp__suno__audio-create", {"prompt": "x"}, tool_use_id="u2"),
                  payload("PostToolUse", "mcp__suno__audio-create", {"prompt": "x"}, tool_use_id="u2", tool_response={}),
                  bash("python3 -c 'print(1)'", "PreToolUse", tool_use_id="u3")]  # no result: refused or failed
        for event in events:
            helpers.run([TOOL, "hook"], env=self.env, stdin=json.dumps(event))

    def test_report_names_what_was_used_and_what_had_no_result(self):
        self.seed()
        result = helpers.run([TOOL, "report", "alice"], env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        for words in ("3 tool calls", "mcp__suno__audio-create", "cdn1.example.com", "curl", "attempted with no result", "python3 -c"):
            self.assertIn(words, result.stdout)
        data = json.loads(helpers.run([TOOL, "report", "alice", "--json"], env=self.env).stdout)
        self.assertEqual(data["mcp_tools"], {"mcp__suno__audio-create": 1})
        self.assertEqual(data["hosts"]["cdn1.example.com"]["programs"], ["curl"])
        self.assertEqual([item["id"] for item in data["unfinished"]], ["u3"])

    def test_suggest_offers_narrow_rules_and_flags_broad_programs(self):
        self.seed()
        out = helpers.run([TOOL, "suggest", "alice"], env=self.env).stdout
        self.assertIn('"mcp__suno__audio-create"', out)
        self.assertIn('"Bash(curl * https://cdn1.example.com/*)"', out)
        self.assertNotIn('"Bash(curl *)"  ', out.replace('instead of "Bash(curl *)"', ""))
        self.assertIn('"Bash(python3 *)"   # broad', out)
        self.assertIn("nothing here is applied", out)

    def test_report_and_suggest_are_for_the_owner_and_check_their_arguments(self):
        for verb in ("report", "suggest"):
            self.assertNotEqual(helpers.run([TOOL, verb, "alice"], env=dict(self.env, SDLCA_TURN_ACCOUNT="alice")).returncode, 0)
            self.assertNotEqual(helpers.run([TOOL, verb], env=self.env).returncode, 0)
            self.assertNotEqual(helpers.run([TOOL, verb, "../x"], env=self.env).returncode, 0)
            self.assertNotEqual(helpers.run([TOOL, verb, "nobody"], env=self.env).returncode, 0)
            self.assertNotEqual(helpers.run([TOOL, verb, "alice", "--since", "x"], env=self.env).returncode, 0)
        self.assertIn("nothing recorded", helpers.run([TOOL, "report", "alice"], env=self.env).stdout)

    def test_settings_prints_valid_hooks_json_naming_this_command(self):
        result = helpers.run([TOOL, "settings"], env=self.env)
        data = json.loads(result.stdout)
        for event in ("PreToolUse", "PostToolUse"):
            entry = data["hooks"][event][0]
            self.assertEqual(entry["matcher"], "*")
            self.assertEqual(entry["hooks"][0]["command"], TOOL + " hook")


if __name__ == "__main__":
    unittest.main()
