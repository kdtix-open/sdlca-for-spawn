# SPDX-License-Identifier: Apache-2.0
"""The trace: what gets written (and what never does), and what sdlca-trace makes of it."""
import datetime
import json
import os
import re
import shutil
import stat
import tempfile
import unittest

import helpers

import sdlca_trace as tracelib

BIN = os.path.join(helpers.ROOT, "bin", "sdlca-trace")


def read_lines(path):
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


class WriterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.file = os.path.join(self.tmp, "trace.jsonl")
        self.env = {"ACC": self.tmp, "SDLCA_TURN_ID": "t1700000000000-42"}

    def test_bash_and_python_writers_write_the_same_record(self):
        """The two writers (trace in lib/common.sh, emit in lib/sdlca_trace.py) are kept in step by hand: the same facts give the same record."""
        cases = [
            ("turn.start", {"n": "2", "world": "@alice/game-1", "sender": "@alice"}),
            ("odd event/name!", {"k": "v"}),
            ("x" * 80, {"a": "1"}),
            ("facts", {"num": "-12", "zero": "0", "lead": "007", "negzero": "-0", "big": "1234567890123456", "text": 'he said "sak_abc" {x}', "long": "y" * 300}),
            ("keys", {"a-b": "1", "ts": "5", "turn": "t", "ev": "e", "ok": "yes"}),
            ("empty", {"v": ""}),
        ]
        for event, facts in cases:
            bash_dir = tempfile.mkdtemp()
            py_dir = tempfile.mkdtemp()
            self.addCleanup(shutil.rmtree, bash_dir, True)
            self.addCleanup(shutil.rmtree, py_dir, True)
            args = ["%s=%s" % pair for pair in facts.items()]
            result = helpers.run(["bash", "-c", '. "$1/lib/common.sh"; shift; trace "$@"', "_", helpers.ROOT, event, *args],
                                 env={"ACC": bash_dir, "SDLCA_TURN_ID": "t1-2", "SDLCA_SPAWN_HOME": bash_dir})
            self.assertEqual(result.returncode, 0, result.stderr)
            code = "import sys, sdlca_trace as t; t.emit(sys.argv[1], **dict(a.split('=', 1) for a in sys.argv[2:]))"
            result = helpers.run(["python3", "-I", "-B", "-c", "import sys; sys.path.insert(0, %r)\n%s" % (os.path.join(helpers.ROOT, "lib"), code), event, *args],
                                 env={"ACC": py_dir, "SDLCA_TURN_ID": "t1-2"})
            self.assertEqual(result.returncode, 0, result.stderr)
            (b,) = read_lines(os.path.join(bash_dir, "trace.jsonl"))
            (p,) = read_lines(os.path.join(py_dir, "trace.jsonl"))
            b.pop("ts"), p.pop("ts")
            self.assertEqual(b, p, event)

    def test_python_writer_cleans_values_and_keeps_numbers(self):
        old = dict(os.environ)
        os.environ.update(self.env)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        tracelib.emit("say.line", n=2, dur_ms=12.7, text='he said "sak_abc123" {x}\n', ok=True)
        (record,) = read_lines(self.file)
        self.assertEqual(record["turn"], "t1700000000000-42")
        self.assertEqual((record["n"], record["dur_ms"], record["ok"]), (2, 12, 1))
        self.assertNotIn('"', record["text"])
        self.assertNotIn("\n", record["text"])
        self.assertNotIn("{", record["text"])

    def test_off_switch_and_no_account_write_nothing(self):
        for env in ({"ACC": self.tmp, "SDLCA_TRACE": "0"}, {}):
            full = {"PATH": os.environ["PATH"]}
            full.update(env)
            result = helpers.run(["python3", "-I", "-B", "-c", "import sys; sys.path.insert(0, %r); import sdlca_trace; sdlca_trace.emit('x', a=1)" % os.path.join(helpers.ROOT, "lib")], env=full)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(os.path.exists(self.file))

    def test_the_file_is_started_again_when_it_is_large(self):
        with open(self.file, "w") as handle:
            handle.write("x" * (4 * 1024 * 1024 + 10))
        old = dict(os.environ)
        os.environ.update(self.env)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        tracelib.emit("a")
        self.assertTrue(os.path.exists(self.file + ".1"))
        self.assertEqual(len(read_lines(self.file)), 1)

    def test_bash_writer(self):
        script = ('. "$ROOT/lib/common.sh"; trace look.shot dur_ms=1500 rc=0 bytes=40000 note=\'a "quoted" $(touch /x) `id` {y}\' world=@alice/game-1; '
                  'trace "weird ev!" k=v; trace; SDLCA_TRACE=0 trace off a=1; ACC= trace nowhere a=1; echo done')
        result = helpers.run(["bash", "-c", script], env={"ROOT": helpers.ROOT, "ACC": self.tmp, "SDLCA_TURN_ID": "t1700000000001-7", "SDLCA_SPAWN_HOME": self.tmp})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("done", result.stdout)
        records = read_lines(self.file)
        self.assertEqual([r["ev"] for r in records], ["look.shot", "weird_ev_", ""])
        first = records[0]
        self.assertEqual((first["dur_ms"], first["bytes"], first["world"]), (1500, 40000, "@alice/game-1"))
        for bad in ('"', "$", "`", "{", "("):
            self.assertNotIn(bad, first["note"])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "off")))

    def test_a_fact_cannot_overwrite_the_events_own_keys_in_any_writer(self):
        old = dict(os.environ)
        os.environ.update(self.env)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        tracelib.emit("x", ts=1, turn="evil", ev="evil", n=3)
        script = '. "$ROOT/lib/common.sh"; trace y ts=1 turn=evil ev=evil n=3'
        helpers.run(["bash", "-c", script], env={"ROOT": helpers.ROOT, "ACC": self.tmp, "SDLCA_TURN_ID": "t1700000000000-42"})
        records = read_lines(self.file)
        self.assertEqual([r["ev"] for r in records], ["x", "y"])
        for record in records:
            self.assertEqual((record["turn"], record["n"]), ("t1700000000000-42", 3))
            self.assertGreater(record["ts"], 1000)

    def test_the_file_is_private_in_both_writers(self):
        old = dict(os.environ)
        os.environ.update(self.env)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        tracelib.emit("a")
        self.assertEqual(stat.S_IMODE(os.stat(self.file).st_mode), 0o600)
        os.remove(self.file)
        helpers.run(["bash", "-c", '. "$ROOT/lib/common.sh"; trace b'], env={"ROOT": helpers.ROOT, "ACC": self.tmp, "SDLCA_TURN_ID": "t1700000000000-42"})
        self.assertEqual(stat.S_IMODE(os.stat(self.file).st_mode), 0o600)

    def test_rotation_keeps_two_old_files_and_a_second_writer_does_not_lose_the_first(self):
        old = dict(os.environ)
        os.environ.update(self.env)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        with open(self.file, "w") as handle:
            handle.write("A" * (4 * 1024 * 1024 + 10))
        tracelib.emit("first")  # over 4 MB: A goes to .1
        tracelib.emit("second")  # small now: nothing is renamed, so .1 is still A
        with open(self.file + ".1") as handle:
            self.assertTrue(handle.read(5) == "AAAAA")
        self.assertEqual([r["ev"] for r in read_lines(self.file)], ["first", "second"])
        with open(self.file, "a") as handle:  # grow again: .1 (A) moves to .2, the full file to .1
            handle.write("B" * (4 * 1024 * 1024 + 10))
        tracelib.emit("third")
        with open(self.file + ".2") as handle:
            self.assertEqual(handle.read(3), "AAA")
        with open(self.file + ".1") as handle:
            self.assertIn("first", handle.read(200))

    def test_the_bash_writer_rotates_under_the_same_rule(self):
        with open(self.file, "w") as handle:
            handle.write("A" * (4 * 1024 * 1024 + 10))
        env = {"ROOT": helpers.ROOT, "ACC": self.tmp, "SDLCA_TURN_ID": "t1700000000000-42"}
        helpers.run(["bash", "-c", '. "$ROOT/lib/common.sh"; trace a; trace b'], env=env)
        with open(self.file + ".1") as handle:
            self.assertEqual(handle.read(3), "AAA")
        self.assertEqual([r["ev"] for r in read_lines(self.file)], ["a", "b"])

    def test_the_screenshot_tools_writer_cleans_values_and_keeps_the_event_shape(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        with open(os.path.join(helpers.ROOT, "lib", "shot.mjs"), encoding="utf-8") as handle:
            source = handle.read()
        match = re.search(r"^function trace\(ev, fields\) \{.*?^\}\n", source, re.S | re.M)
        self.assertTrue(match, "lib/shot.mjs has no trace function")
        script = "import { appendFileSync } from 'node:fs'\n" + match.group(0) + "trace('shot.place wei!rd', { dur_ms: 12.6, 'bad key': 'a \"q\" {x}', ts: 1, ev: 'e' })\n"
        path = os.path.join(self.tmp, "t.mjs")
        with open(path, "w") as handle:
            handle.write(script)
        env = {"PATH": os.environ["PATH"], "SDLCA_TRACE_FILE": self.file, "SDLCA_TURN_ID": "t1700000000000-42"}
        result = helpers.run([node, path], env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        (record,) = read_lines(self.file)
        self.assertEqual(list(record)[:3], ["ts", "turn", "ev"])
        self.assertEqual((record["ev"], record["dur_ms"], record["turn"]), ("shot.place_wei_rd", 13, "t1700000000000-42"))
        self.assertGreater(record["ts"], 1000)
        self.assertNotIn('"', record["bad_key"])
        self.assertNotIn("{", record["bad_key"])


def event(turn, ev, ts, **fields):
    record = {"ts": ts, "turn": turn, "ev": ev}
    record.update(fields)
    return record


class AnalyzerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "spawn")
        self.acc = os.path.join(self.home, "accounts", "alice")
        os.makedirs(self.acc)
        self.env = {"SDLCA_SPAWN_HOME": self.home}
        self.t0 = 1_700_000_000_000

    def write(self, records, name="trace.jsonl"):
        with open(os.path.join(self.acc, name), "w") as handle:
            for record in records:
                handle.write(json.dumps(record) + "\n")

    def slow_turn(self, turn="t1700000000000-100", t0=None):
        t0 = t0 or self.t0
        return [
            event(turn, "turn.start", t0, kind="chat_mention", world="@alice/game-1", sender="@alice", event="e1"),
            event(turn, "lock.acquired", t0 + 20, wait_ms=15000),
            event(turn, "refresh", t0 + 900, dur_ms=800, status="current", rc=0),
            event(turn, "agent.start", t0 + 1000),
            event(turn, "look.start", t0 + 3000, world="@alice/game-1"),
            event(turn, "look.join", t0 + 20000, dur_ms=17000, rc=0),
            event(turn, "shot.wait", t0 + 30000, dur_ms=10000),
            event(turn, "shot.place", t0 + 40000, dur_ms=9000, reached="0.2,24.0,-1.4"),
            event(turn, "shot.aim", t0 + 60000, dur_ms=20000),
            event(turn, "shot.screenshot", t0 + 62000, dur_ms=2000),
            event(turn, "look.shot", t0 + 90000, dur_ms=70000, rc=0, bytes=4000),
            event(turn, "look.shot", t0 + 160000, dur_ms=70000, rc=0, bytes=300000),
            event(turn, "look.end", t0 + 161000, total_ms=158000, rc=0),
            event(turn, "say.total", t0 + 170000, lines=3, dur_ms=7800, paused_ms=4400),
            event(turn, "agent.end", t0 + 180000, dur_ms=179000, rc=0),
            event(turn, "turn.end", t0 + 180500, total_ms=180500, status=0),
        ]

    def run_trace(self, *args):
        return helpers.run([BIN, "alice"] + list(args), env=self.env, timeout=60)

    def test_a_slow_turn_is_explained(self):
        self.write(self.slow_turn())
        result = self.run_trace()
        self.assertEqual(result.returncode, 0, result.stderr)
        out = result.stdout
        for words in ("total 180.5 s", "lock wait 15.0 s", "agent 179.0 s", "look (whole)", "look: join the world", "pictures: 2 attempts, 1 blank",
                      "looks are 88% of the agent's time", "came back blank", "waited 15 s for the world's lock", "deliberate pause"):
            self.assertIn(words, out)

    def test_json_output_and_selecting_turns(self):
        self.write(self.slow_turn("t1700000000000-1") + self.slow_turn("t1700000500000-2", t0=self.t0 + 500000))
        result = self.run_trace("--json", "--last", "1")
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([l["turn"] for l in lines], ["t1700000500000-2"])
        self.assertEqual(lines[0]["pictures"], {"attempts": 2, "blank": 1, "failed": 0})
        one = self.run_trace("--json", "--turn", "t1700000000000-1")
        self.assertEqual(json.loads(one.stdout)["turn"], "t1700000000000-1")
        self.assertEqual(self.run_trace("--turn", "t1700000000009-9").returncode, 1)

    def test_events_outside_a_turn_are_not_a_turn_and_junk_lines_are_skipped(self):
        self.write([event("-", "look.end", self.t0, total_ms=5)] + self.slow_turn())
        with open(os.path.join(self.acc, "trace.jsonl"), "a") as handle:
            handle.write("not json\n[1,2]\n")
        result = self.run_trace("--json")
        self.assertEqual(len(result.stdout.splitlines()), 1)

    def test_compare_puts_two_turns_side_by_side(self):
        fast = [dict(r, turn="t1700000500000-2", ts=r["ts"] + 500000) for r in self.slow_turn() if r["ev"] not in ("look.shot", "shot.wait")]
        fast = [r for r in fast if r["ev"] != "look.end"] + [event("t1700000500000-2", "look.end", self.t0 + 510000, total_ms=20000, rc=0),
                                                              event("t1700000500000-2", "look.attach", self.t0 + 505000, dur_ms=300)]
        for r in fast:
            if r["ev"] == "agent.end":
                r["dur_ms"] = 60000
            if r["ev"] == "turn.end":
                r["total_ms"] = 61000
        self.write(self.slow_turn("t1700000000000-1") + fast)
        result = self.run_trace("--compare")
        self.assertEqual(result.returncode, 0, result.stderr)
        for words in ("compare  A t1700000000000-1", "B t1700000500000-2", "whole turn (s)", "180.5", "61.0", "-119.5", "looks (s)", "attaching to a resident body (s)"):
            self.assertIn(words, result.stdout)
        as_json = json.loads(self.run_trace("--compare", "t1700000000000-1", "t1700000500000-2", "--json").stdout)
        self.assertEqual(as_json["b"]["whole turn (s)"], 61.0)
        self.assertEqual(self.run_trace("--compare", "t1700000000000-1").returncode, 2)
        self.assertEqual(self.run_trace("--compare", "t1700000000000-1", "t1700000000009-9").returncode, 1)

    def test_a_killed_step_is_named(self):
        t = "t1700000000000-5"
        self.write([
            event(t, "turn.start", self.t0, kind="chat_mention", world="@a/g"),
            event(t, "agent.start", self.t0 + 10),
            event(t, "shot.begin", self.t0 + 100, step="wait"), event(t, "shot.wait", self.t0 + 2100, dur_ms=2000),
            event(t, "shot.begin", self.t0 + 2100, step="place"), event(t, "shot.place", self.t0 + 8000, dur_ms=6000, reached="0,1,2"),
            event(t, "shot.begin", self.t0 + 8000, step="aim"),
            event(t, "look.shot", self.t0 + 47000, dur_ms=47000, rc=124, bytes=0, blank=0),
            event(t, "look.shot", self.t0 + 90000, dur_ms=40000, rc=0, bytes=90000, blank=0),
            event(t, "agent.end", self.t0 + 100000, dur_ms=100000, rc=0), event(t, "turn.end", self.t0 + 100100, total_ms=100100, status=0)])
        out = json.loads(self.run_trace("--json").stdout)
        self.assertEqual(out["killed_in"], ["aim"])
        self.assertIn("killed or gave up while aim (1x)", self.run_trace().stdout)

    def test_the_blank_count_follows_the_field_and_falls_back_to_bytes(self):
        t = "t1700000000000-6"
        self.write([event(t, "turn.start", self.t0), event(t, "look.shot", self.t0 + 1, rc=0, bytes=4000, blank=0),
                    event(t, "look.shot", self.t0 + 2, rc=0, bytes=300000, blank=1), event(t, "look.shot", self.t0 + 3, rc=0, bytes=100),
                    event(t, "turn.end", self.t0 + 4, total_ms=4, status=0)])
        self.assertEqual(json.loads(self.run_trace("--json").stdout)["pictures"], {"attempts": 3, "blank": 2, "failed": 0})

    def test_an_unfinished_turn_is_not_compared_as_zeros(self):
        done = self.slow_turn("t1700000000000-1")
        running = [e for e in self.slow_turn("t1700000500000-2", t0=self.t0 + 500000) if e["ev"] not in ("turn.end", "agent.end")]
        self.write(done + running)
        out = self.run_trace("--compare").stdout
        self.assertIn("has no turn.end", out)
        row = [l for l in out.splitlines() if l.strip().startswith("whole turn")][0]
        self.assertTrue(row.split()[-1] == "-" and row.split()[-2] == "-", row)
        self.assertIn("no turn.end: the turn is still running", self.run_trace("--last", "1").stdout)
        self.assertIsNone(json.loads(self.run_trace("--compare", "--json").stdout)["b"]["whole turn (s)"])

    def test_comparing_different_kinds_of_turn_says_so(self):
        other = [dict(e, turn="t1700000500000-2", ts=e["ts"] + 500000) for e in self.slow_turn()]
        for e in other:
            if e["ev"] == "turn.start":
                e["world"] = "@bob/other"
        self.write(self.slow_turn("t1700000000000-1") + other)
        self.assertIn("different kinds of turn", self.run_trace("--compare").stdout)

    def test_the_hints_for_failures_the_trace_already_records(self):
        t = "t1700000000000-7"
        cases = [
            ([event(t, "turn.start", self.t0), event(t, "turn.end", self.t0 + 9, total_ms=3600000, status=75)], "gave up waiting for the world's lock"),
            ([event(t, "turn.start", self.t0), event(t, "refresh", self.t0 + 1, dur_ms=100, status="failed", rc=0), event(t, "turn.end", self.t0 + 2, total_ms=2, status=0)], "clone update ended with status failed"),
            ([event(t, "turn.start", self.t0), event(t, "look.shot", self.t0 + 1, rc=3, bytes=0, blank=0), event(t, "turn.end", self.t0 + 2, total_ms=2, status=0)], "failed or timed out"),
            ([event(t, "turn.start", self.t0), event(t, "shot.place", self.t0 + 1, dur_ms=5, reached="unknown"), event(t, "turn.end", self.t0 + 2, total_ms=2, status=0)], "position could not be read"),
            ([event(t, "turn.start", self.t0), event(t, "agent.end", self.t0 + 1, dur_ms=5, rc=124), event(t, "turn.end", self.t0 + 2, total_ms=2, status=1)], "ended with status 124"),
            ([event(t, "turn.start", self.t0), event(t, "look.start", self.t0 + 1, lock_wait_ms=30000), event(t, "turn.end", self.t0 + 2, total_ms=2, status=0)], "look lock"),
            ([event(t, "turn.start", self.t0), event(t, "look.attach_failed", self.t0 + 1, dur_ms=10, reason="expiring"), event(t, "turn.end", self.t0 + 2, total_ms=2, status=0)], "could not attach to the resident body (expiring)"),
            ([event(t, "turn.start", self.t0), event(t, "agent.end", self.t0 + 1, dur_ms=60000, rc=0), event(t, "turn.end", self.t0 + 2, total_ms=90000, status=0)], "none of lock wait, clone update or agent"),
        ]
        for events, words in cases:
            with self.subTest(words=words):
                self.write(events)
                self.assertIn(words, self.run_trace().stdout)

    def test_hint_limits_can_be_changed(self):
        self.write(self.slow_turn())
        self.assertIn("waited 15 s", self.run_trace().stdout)
        self.env["SDLCA_TRACE_LOCK_S"] = "20"
        self.assertNotIn("waited 15 s for the world's lock", self.run_trace().stdout)
        self.env["SDLCA_AGENT_TIMEOUT"] = "200"
        self.assertIn("used 89% of its time limit", self.run_trace().stdout)

    def test_the_hint_wording_follows_whether_the_look_attached_or_joined_cold(self):
        t = "t1700000000000-8"
        attached = [event(t, "turn.start", self.t0), event(t, "look.attach", self.t0 + 1, dur_ms=150), event(t, "look.end", self.t0 + 2, total_ms=40000, rc=0),
                    event(t, "look.end", self.t0 + 3, total_ms=40000, rc=0), event(t, "agent.end", self.t0 + 4, dur_ms=100000, rc=0), event(t, "turn.end", self.t0 + 5, total_ms=100000, status=0)]
        self.write(attached)
        out = self.run_trace().stdout
        self.assertIn("attached to the resident body", out)
        self.assertNotIn("cold", out)
        self.write(self.slow_turn())
        self.assertIn("joined the world cold", self.run_trace().stdout)

    def test_the_old_file_and_the_older_one_are_read(self):
        a = self.slow_turn("t1700000000000-1")
        b = self.slow_turn("t1700000500000-2", t0=self.t0 + 500000)
        c = self.slow_turn("t1700001000000-3", t0=self.t0 + 1000000)
        self.write(a, "trace.jsonl.2")
        self.write(b, "trace.jsonl.1")
        self.write(c)
        out = [json.loads(l)["turn"] for l in self.run_trace("--json").stdout.splitlines()]
        self.assertEqual(out, ["t1700000000000-1", "t1700000500000-2", "t1700001000000-3"])

    def test_a_baseline_is_saved_privately_and_a_regression_exits_1(self):
        self.write(self.slow_turn("t1700000000000-1"))
        saved = self.run_trace("--save-baseline", "good")
        self.assertEqual(saved.returncode, 0, saved.stderr)
        path = os.path.join(self.acc, "baselines", "good.json")
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        with open(path) as handle:
            text = handle.read()
        self.assertNotIn("sak_", text)
        self.assertEqual(self.run_trace("--against", "good").returncode, 0)
        slower = [dict(e, turn="t1700000500000-2", ts=e["ts"] + 500000) for e in self.slow_turn()]
        for e in slower:
            if e["ev"] == "agent.end":
                e["dur_ms"] = 400000
            if e["ev"] == "turn.end":
                e["total_ms"] = 401000
        self.write(self.slow_turn("t1700000000000-1") + slower)
        result = self.run_trace("--against", "good")
        self.assertEqual(result.returncode, 1)
        self.assertIn("worse: agent (s) was 179.0, now 400.0", result.stdout)
        self.assertEqual(self.run_trace("--against", "good", "--tolerance", "500").returncode, 0)
        self.assertEqual(json.loads(self.run_trace("--against", "good", "--json").stdout)["regressions"][0]["row"], "whole turn (s)")
        self.assertEqual(self.run_trace("--against", "nope").returncode, 1)
        for bad in (["--save-baseline", "../x"], ["--against", "A b"], ["--tolerance", "x"]):
            self.assertEqual(self.run_trace(*bad).returncode, 2, bad)

    def test_a_baseline_is_not_written_through_a_link(self):
        self.write(self.slow_turn())
        folder = os.path.join(self.acc, "baselines")
        os.makedirs(folder)
        victim = os.path.join(self.tmp, "victim")
        with open(victim, "w") as handle:
            handle.write("keep")
        os.symlink(victim, os.path.join(folder, "good.json"))
        self.assertEqual(self.run_trace("--save-baseline", "good").returncode, 0)
        with open(victim) as handle:
            self.assertEqual(handle.read(), "keep")

    def test_check_prints_one_line_per_breach_and_exits_1(self):
        self.write(self.slow_turn())
        result = self.run_trace("--check")
        self.assertEqual(result.returncode, 1)
        for words in ("looks took 88%", "a wait of 15 s for the world's lock"):
            self.assertIn(words, result.stdout)
        self.assertEqual(len(result.stdout.splitlines()), 2)
        quiet = [e for e in self.slow_turn() if e["ev"] not in ("look.end", "look.shot", "lock.acquired")]
        self.write(quiet)
        self.assertEqual((self.run_trace("--check").returncode, self.run_trace("--check").stdout), (0, ""))
        running = [e for e in self.slow_turn() if e["ev"] != "turn.end"]
        self.write(running)
        self.assertEqual(self.run_trace("--check").returncode, 0)  # an unfinished turn may still be running
        self.write([dict(e, status=124) if e["ev"] == "turn.end" else e for e in quiet])
        self.assertIn("ended with status 124", self.run_trace("--check").stdout)


    def test_an_empty_trace_says_so(self):
        result = self.run_trace()
        self.assertEqual(result.returncode, 1)
        self.assertIn("no turns", result.stderr)

    def test_odd_arguments_are_refused(self):
        self.write(self.slow_turn())
        for args in (["--last", "0"], ["--last", "x"], ["--turn", "../x"], ["--bogus"], ["--last"]):
            self.assertEqual(self.run_trace(*args).returncode, 2, args)
        self.assertEqual(helpers.run([BIN, "../x"], env=self.env).returncode, 2)

    def test_transcripts_add_the_agents_own_tool_times_without_content(self):
        turn = self.slow_turn()
        self.write(turn)
        folder = os.path.join(self.tmp, "projects", "-some-clone")
        os.makedirs(folder)
        base = datetime.datetime.fromtimestamp((self.t0 + 1000) / 1000, datetime.timezone.utc)

        def at(seconds):
            return (base + datetime.timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")

        rows = [
            {"type": "user", "timestamp": at(0), "message": {"content": "SECRET CHAT TEXT sak_notreal"}},
            {"type": "assistant", "timestamp": at(1), "message": {"id": "m1", "usage": {"input_tokens": 2, "output_tokens": 5, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 10}, "content": [{"type": "text", "text": "PRIVATE THOUGHT"}]}},
            {"type": "assistant", "timestamp": at(2), "message": {"id": "m1", "usage": {"input_tokens": 2, "output_tokens": 40, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 10}, "content": [{"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "/k/bin/sdlca-look alice @alice/game-1 /tmp/x.png"}}]}},
            {"type": "user", "timestamp": at(160), "message": {"content": [{"type": "tool_result", "tool_use_id": "a", "content": "PRIVATE OUTPUT"}]}},
            {"type": "assistant", "timestamp": at(162), "message": {"id": "m2", "usage": {"input_tokens": 3, "output_tokens": 60, "cache_read_input_tokens": 200, "cache_creation_input_tokens": 0}, "content": [{"type": "tool_use", "id": "b", "name": "Edit", "input": {"file_path": "/x"}}]}},
            {"type": "user", "timestamp": at(163), "message": {"content": [{"type": "tool_result", "tool_use_id": "b", "content": "ok"}]}},
        ]
        with open(os.path.join(folder, "s.jsonl"), "w") as handle:
            for row in rows:
                handle.write(json.dumps(row) + "\n")
        env = dict(self.env)
        result = helpers.run([BIN, "alice", "--transcripts", os.path.join(self.tmp, "projects")], env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Bash: sdlca-look", result.stdout)
        self.assertIn("158.0 s", result.stdout)
        self.assertIn("Edit", result.stdout)
        self.assertIn("model calls: 2; tokens: 5 new input, 300 read from cache, 10 written to cache, 100 output", result.stdout)
        self.assertNotIn("PRIVATE THOUGHT", result.stdout + result.stderr)
        self.assertNotIn("SECRET CHAT TEXT", result.stdout + result.stderr)
        self.assertNotIn("PRIVATE OUTPUT", result.stdout + result.stderr)
        self.assertNotIn("sak_", result.stdout)

    def make_session(self, folder_name, rows, sub=None):
        folder = os.path.join(self.tmp, "projects", folder_name)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "s1.jsonl"), "w") as handle:
            for row in rows:
                handle.write(json.dumps(row) + "\n")

    def session_rows(self, tool_ids, starts, ends):
        base = datetime.datetime.fromtimestamp((self.t0 + 1000) / 1000, datetime.timezone.utc)

        def at(seconds):
            return (base + datetime.timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")

        rows = [{"type": "user", "timestamp": at(0), "message": {"content": "hi"}}]
        for i, name in enumerate(tool_ids):
            rows.append({"type": "assistant", "timestamp": at(starts[i]), "message": {"id": "m" + name, "usage": {"output_tokens": 10 * (i + 1)}, "content": [{"type": "tool_use", "id": name, "name": "Bash", "input": {"command": "sleep 1"}}]}})
        for i, name in enumerate(tool_ids):
            rows.append({"type": "user", "timestamp": at(ends[i]), "message": {"content": [{"type": "tool_result", "tool_use_id": name, "content": "x"}]}})
        return rows

    def test_overlapping_tools_are_counted_once_in_the_time_inside_tools(self):
        self.write(self.slow_turn())
        # two tools run at the same time from 10 s to 110 s: 100 s inside tools, not 200
        self.make_session("-some-clone", self.session_rows(["a", "b"], [10, 10], [110, 110]))
        out = json.loads(self.run_trace("--json", "--transcripts", os.path.join(self.tmp, "projects")).stdout)["transcript"]
        self.assertEqual(out["inside_tools_ms"], 100000)
        self.assertGreater(out["model_and_other_ms"], 0)
        self.assertEqual(out["tools"]["Bash: sleep"]["ms"], 200000)
        self.assertEqual(len(out["slowest_model_calls"]), 2)

    def test_the_session_of_the_turns_own_folder_wins_and_overlap_is_reported(self):
        turn = self.slow_turn()
        for e in turn:
            if e["ev"] == "agent.start":
                e["cwd_key"] = "-the-agents-clone"
        self.write(turn)
        self.make_session("-the-agents-clone", self.session_rows(["a"], [10], [20]))
        self.make_session("-a-person-working", self.session_rows(["a"], [10], [170]))  # longer, but not this agent's folder
        out = json.loads(self.run_trace("--json", "--transcripts", os.path.join(self.tmp, "projects")).stdout)["transcript"]
        self.assertEqual(out["inside_tools_ms"], 10000)
        self.assertEqual(out["sessions"], 1)
        turn = [dict(e) for e in turn]
        for e in turn:
            e.pop("cwd_key", None)
        self.write(turn)  # no folder recorded: both sessions compete, and the report says so
        result = self.run_trace("--transcripts", os.path.join(self.tmp, "projects"))
        self.assertIn("2 Claude Code sessions overlap this turn", result.stdout)

    def test_a_subagents_tools_belong_to_the_session(self):
        self.write(self.slow_turn())
        rows = self.session_rows(["a"], [10], [20])
        self.make_session("-some-clone", rows)
        sub = os.path.join(self.tmp, "projects", "-some-clone", "s1", "subagents")
        os.makedirs(sub)
        with open(os.path.join(sub, "agent-1.jsonl"), "w") as handle:
            for row in self.session_rows(["z"], [30], [60]):
                handle.write(json.dumps(row) + "\n")
        out = json.loads(self.run_trace("--json", "--transcripts", os.path.join(self.tmp, "projects")).stdout)["transcript"]
        self.assertEqual(out["inside_tools_ms"], 40000)


if __name__ == "__main__":
    unittest.main()
