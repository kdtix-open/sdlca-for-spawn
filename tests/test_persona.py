# SPDX-License-Identifier: Apache-2.0
"""lib/persona.py (bin/sdlca-persona): neutral persona files are checked, and each tool's draft is built only from fields the kit knows."""
import json
import os
import re
import sys
import tomllib
import unittest

import helpers

sys.path.insert(0, os.path.join(helpers.ROOT, "lib"))
import persona  # noqa: E402

SKILLS = os.path.join(helpers.ROOT, "templates", "skills")
FOLDER = os.path.join(helpers.ROOT, "templates", "personas")
GOOD = """---
name: sample
description: A sample persona for the tests, one line long.
version: 2
kind: helper
skills: [look-from-a-spot]
tools: [read, look]
world_guide: [docs/agent-card-loop.md]
---
Do the sample thing.
"""


def shipped():
    return [persona.load(os.path.join(FOLDER, n + ".md"), SKILLS) for n in persona.names(helpers.ROOT)]


def one(name):
    return persona.load(os.path.join(FOLDER, name + ".md"), SKILLS)


class PersonaTests(unittest.TestCase):
    def test_the_shipped_personas_are_valid_and_named_by_their_files(self):
        self.assertEqual(persona.names(helpers.ROOT), ["crew", "holder", "hud-builder", "piece-builder", "prover"])
        for item in shipped():
            self.assertTrue(item["world_guide"], "%s points at the world's own pages" % item["name"])

    def test_every_persona_has_the_full_builder_kit_and_a_role_only_decides_what_it_owns(self):
        kit = persona.TOOLSETS["builder"]
        for item in shipped():
            self.assertEqual(item["tools"], kit, item["name"])
        for tool in ("edit", "git", "look", "asset", "card", "say", "step-files"):
            self.assertIn(tool, kit)
        self.assertEqual(one("holder")["owns"], ["status", "steps", "eta", "try", "spots", "note"])
        self.assertEqual(one("prover")["owns"], ["proof", "note"])
        self.assertNotIn("status", one("prover")["owns"])  # the prover never owns the card's status
        self.assertEqual(one("crew")["owns"], [])
        self.assertEqual(one("piece-builder")["kind"], "helper")
        self.assertEqual(one("hud-builder")["kind"], "helper")
        self.assertEqual(one("hud-builder")["skills"], ["hud-for-touch", "check-a-hud-layout"])
        self.assertNotIn("fan-out", one("holder")["skills"] + one("prover")["skills"])  # Savi's advice: not loaded for every role turn
        self.assertEqual(one("crew")["skills"], ["card-loop"])

    def test_a_roles_color_and_role_word_are_in_its_description(self):
        colors = {"holder": "#e0a040", "prover": "#5b8fd9", "crew": "#5dada9"}  # the Spawn side's design (2026-12-03): amber, blue, teal
        for item in shipped():
            if item["kind"] != "role":
                continue
            self.assertEqual(item["color"].lower(), colors[item["name"]])
            self.assertTrue(item["description"].lower().startswith(item["name"] + " ("))
            self.assertIn(item["color"].lower(), item["description"].lower())
        self.assertIn('color: "#5b8fd9"', persona.render(one("prover"), "opencode"))

    def test_a_good_file_is_parsed_with_defaults(self):
        p = persona.parse(GOOD, SKILLS)
        self.assertEqual((p["name"], p["version"], p["model"], p["pings"], p["owns"]), ("sample", 2, "inherit", [], []))
        self.assertEqual(p["tools"], ["read", "look"])

    def test_the_builder_set_expands_and_dedupes(self):
        p = persona.parse(GOOD.replace("[read, look]", "[look, builder]"), SKILLS)
        self.assertEqual(p["tools"][0], "look")
        self.assertEqual(sorted(p["tools"]), sorted(persona.TOOLSETS["builder"]))

    def test_bad_files_are_refused_with_a_reason(self):
        role = GOOD.replace("kind: helper", "kind: role\ncolor: \"#ffb347\"").replace("A sample persona", "Sample (amber, #ffb347): a sample persona")
        cases = {
            "no front matter": "name: x\n",
            "never closed": "---\nname: x\n",
            "unknown key": GOOD.replace("version: 2", "voice: loud"),
            "the old access key": GOOD.replace("version: 2", "access: read-only"),
            "no description": GOOD.replace("description: A sample persona for the tests, one line long.\n", ""),
            "bad name": GOOD.replace("name: sample", "name: Sample One"),
            "bad kind": GOOD.replace("kind: helper", "kind: boss"),
            "unknown tool": GOOD.replace("[read, look]", "[read, rm]"),
            "unknown card field": GOOD.replace("version: 2", "owns: [status, vibes]"),
            "unknown skill": GOOD.replace("[look-from-a-spot]", "[no-such-skill]"),
            "a guide outside the world": GOOD.replace("docs/agent-card-loop.md", "../secrets"),
            "absolute guide": GOOD.replace("docs/agent-card-loop.md", "/etc/passwd"),
            "empty body": GOOD.split("---\n")[0] + "---" + GOOD.split("---")[1] + "---\n",
            "twice": GOOD.replace("version: 2", "version: 2\nversion: 3"),
            "a role with no color": GOOD.replace("kind: helper", "kind: role\nowns: []"),
            "a bad color": GOOD.replace("kind: helper", "kind: helper\ncolor: amber"),
            "a role whose description omits its color": GOOD.replace("kind: helper", "kind: role\ncolor: \"#ffb347\"\nowns: []"),
            "a role that does not say what it owns": role,
        }
        for label, text in cases.items():
            with self.assertRaises(persona.PersonaError, msg=label):
                persona.parse(text, SKILLS)
        persona.parse(role.replace("tools:", "owns: []\ntools:"), SKILLS)  # the same role is fine once it says (an empty list counts)

    def test_every_persona_gets_the_same_turn_list_and_none_names_sdlca_proof(self):
        kit = "/home/you/sdlca-kit"
        lists = {item["name"]: json.loads(persona.render(item, "claude-settings", kit))["permissions"]["allow"] for item in shipped()}
        self.assertEqual(len({tuple(v) for v in lists.values()}), 1, "the role changes what a persona owns, not what it can do")
        joined = "\n".join(lists["prover"])
        for needle in ("sdlca-card *", "sdlca-look *", "sdlca-asset *", "sdlca-say *", "Bash(git *)", "Edit(//tmp/*.steps)"):
            self.assertIn(needle, joined)
        self.assertNotIn("Write(", joined)  # Claude matches file rules as Edit(...), which covers the Write tool
        narrow = persona.parse(GOOD.replace("[read, look]", "[card-proof]"), SKILLS)  # the narrower command stays available to anyone who wants it
        self.assertIn("sdlca-proof *", json.loads(persona.render(narrow, "claude-settings", kit))["permissions"]["allow"][0])

    def test_the_settings_need_a_written_out_kit_folder(self):
        for kit in ("<kit>", "", None):
            with self.assertRaises(persona.PersonaError):
                persona.render(one("crew"), "claude-settings", kit)

    def test_every_provider_renders_every_persona_and_says_it_is_a_draft(self):
        for item in shipped():
            for provider in persona.PROVIDERS:
                if provider == "claude-settings":
                    continue
                out = persona.render(item, provider, "<kit>")
                self.assertIn("A draft: only Claude has been tried", out, "%s for %s" % (item["name"], provider))
                self.assertIn(item["world_guide"][0], out, "the world's own pages are pointed at, not copied")
                self.assertNotIn("tw-", out, "no one world's names in the kit's files")
                self.assertNotIn("Shift+/", out)

    def test_codex_is_toml_that_parses_and_keeps_the_body(self):
        for item in shipped():
            data = tomllib.loads(persona.render(item, "codex"))
            self.assertEqual(data["name"], item["name"])
            self.assertIn(item["body"].strip().splitlines()[0], data["developer_instructions"])
        tricky = persona.parse(GOOD.replace("Do the sample thing.", 'Say "hello", \\ and """ too.'), SKILLS)
        self.assertIn('"""', tomllib.loads(persona.render(tricky, "codex"))["developer_instructions"])

    def test_claude_copilot_grok_and_opencode_files_carry_only_fields_the_kit_knows(self):
        item = one("prover")
        claude = persona.render(item, "claude")
        self.assertIn("tools: Read, Grep, Glob, Edit, Write, Bash\n", claude)  # whole tools: the builder kit includes editing
        self.assertIn("name: prover", claude)
        self.assertIn("tools: [read, search, edit, execute]", persona.render(item, "copilot"))
        self.assertIn("readonly: false", persona.render(item, "grok"))
        self.assertNotIn("tools:", persona.render(item, "kimi").replace("# tools: not set", ""))
        opencode = persona.render(item, "opencode")
        self.assertIn("mode: subagent", opencode)
        self.assertNotIn("effect: deny", opencode)  # nothing is denied: the persona is a full builder
        readonly = persona.parse(GOOD, SKILLS)  # a custom persona that really is read-only still renders the deny rules
        self.assertIn("effect: deny", persona.render(readonly, "opencode"))
        self.assertIn("readonly: true", persona.render(readonly, "grok"))

    def test_the_cli_lists_checks_and_renders_and_refuses_odd_input(self):
        run = lambda *a: helpers.run(["python3", "-I", "-B", os.path.join(helpers.ROOT, "lib", "persona.py"), *a], env={}, timeout=30)  # noqa: E731
        listing = run("list").stdout
        self.assertIn("holder", listing)
        self.assertIn("owns: proof, note", listing)
        self.assertEqual(run("check").returncode, 0)
        self.assertEqual(run("render", "prover", "--for", "codex").returncode, 0)
        for args in (("render", "prover", "--for", "nope"), ("render", "../x", "--for", "claude"), ("render", "nobody", "--for", "claude"), ("render", "prover"), ("bogus",)):
            self.assertNotEqual(run(*args).returncode, 0, args)


class SongSkillTests(unittest.TestCase):
    """The Suno song card: make, stop, and keep only after an approval line. The rules live in prose, so the tests pin the sentences that spend credits."""

    def read(self, name):
        with open(os.path.join(helpers.ROOT, "templates", "skills", name + ".md"), encoding="utf-8") as handle:
            return handle.read()

    def test_song_card_makes_in_custom_mode_with_a_key_and_never_downloads_before_approval(self):
        text = self.read("song-card")
        for phrase in ("`account-usage`", "one `audio-create` per song", "custom mode", "Never `description` with style or lyrics", "never `max_mode` unless the card names it", "`audio-edit` changes only the title, caption and cover", "reference_audio_ids",
                       "`idempotency_key` is `<card>-<song-slug>-<attempt>`", "newest standard label in `allowed_models`", "Do not download",
                       "approved: <song> clip <1|2>", "change: <song> <what>", "Keep, only after `approved:`", "without `confirm`", "`confirm: true`",
                       "Never write the link anywhere", "title 256, style 1000, exclude 1000, lyrics 5000",
                       "`controls.weirdness`", "`controls.style_influence`", "`controls.variety`", "`Mode: simple`", "do not guess or resend with other fields",
                       "split by song"):
            self.assertIn(phrase, text)
        self.assertLessEqual(len(text), 4000, "a skill is cut at 4000 characters")
        self.assertLess(text.index("Do not download"), text.index("Keep, only after `approved:`"))  # the make step says it before the keep step

    def test_song_words_changes_only_the_words_and_calls_no_suno_tool(self):
        text = self.read("song-words")
        for phrase in ("calls no Suno tool and spends no credits", "docs/songs/drafts/<id>.md", "Change only that part", "Never call `audio-create`"):
            self.assertIn(phrase, text)
        self.assertLessEqual(len(text), 4000)

    def test_the_suno_extension_keeps_a_budget_and_asks_before_buying(self):
        with open(os.path.join(helpers.ROOT, "templates", "extensions", "suno", "prompt.md"), encoding="utf-8") as handle:
            text = handle.read()
        for phrase in ("Keep a budget", "`account-usage`", "`Suno budget:`", "real money", "push `blocked` and ask first", "Never guess a balance"):
            self.assertIn(phrase, text)
        self.assertIn("`Suno budget:`", self.read("song-card"))

    def test_every_skill_that_names_a_suno_tool_is_tagged_to_the_suno_extension(self):
        base = os.path.join(helpers.ROOT, "templates", "extensions", "suno")
        with open(os.path.join(base, "parts.json"), encoding="utf-8") as handle:
            parts = json.load(handle)
        tools = re.compile(r"audio-(?:create|download|stems|listen|wait|edit|covers|extensions)|account-usage|mcp__suno")
        found = []
        for name in sorted(os.listdir(SKILLS)):
            if name.endswith(".md") and name != "README.md":
                with open(os.path.join(SKILLS, name), encoding="utf-8") as skill:
                    if tools.search(skill.read()):
                        found.append(name[:-3])
        self.assertEqual(found, sorted(parts["skills"]))
        for path in parts["files"] + parts["common_that_it_uses"]:
            self.assertTrue(os.path.exists(os.path.join(helpers.ROOT, path)), path)
        for name in parts["personas_that_load_its_skills"]:
            self.assertTrue(set(parts["skills"]) <= set(persona.load(os.path.join(FOLDER, name + ".md"), SKILLS)["skills"]))

    def test_vibe_stems_splits_once_and_keeps_only_what_a_person_picks(self):
        text = self.read("vibe-stems")
        for phrase in ("Nothing is split before `split-stems:`, nothing downloaded before `keep-stems:`", "10 credits", "50", "`audio-stems-create`",
                       "`audio-stems-retrieve`", "`audio-listen`", "keep-stems: <title> take <1|2> <part>, <part>", "Near-silent filter: OFF", "Never place them", "--stems-file", "Kept: <title> | <part> | take <n> | /cdn/value.<sha256>.mp3", "Suno budget: spent", "Part: <title> | <part> | take <1|2> | stem <clip id>", "`ring <part> <metres>`",
                       "before and after each", "`loop <part> <from>-<to> s`", "Never write a signed link anywhere"):
            self.assertIn(phrase, text)
        self.assertLessEqual(len(text), 4000)

    def test_place_a_sound_needs_an_approval_checks_the_address_and_ends_at_try(self):
        text = self.read("place-a-sound")
        for phrase in ("approved", "--dry-run", "200 with `audio/mpeg`", "never `eye`", "audio: {clip:", "maxDistance", "One commit, named for the card",
                       "Push `try`, never done", "Never write a signed Suno link anywhere"):
            self.assertIn(phrase, text)
        self.assertLessEqual(len(text), 4000)

    def test_the_holder_and_piece_builder_load_them_and_the_skill_limit_holds(self):
        import persona
        for name, want in (("holder", ["song-card", "place-a-sound", "song-words", "vibe-stems"]), ("piece-builder", ["place-a-sound"])):
            skills = persona.load(os.path.join(helpers.ROOT, "templates", "personas", name + ".md"))["skills"]
            for skill in want:
                self.assertIn(skill, skills)
            self.assertLessEqual(len(skills), 6)


if __name__ == "__main__":
    unittest.main()


class CardLoopSkillTests(unittest.TestCase):
    def test_card_loop_tells_a_holder_to_make_a_spot_when_the_card_has_none_and_fits_its_limit(self):
        path = os.path.join(helpers.ROOT, "templates", "skills", "card-loop.md")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("If the card has no spot, make one", text)
        self.assertIn("Never push `try` without a spot", text)
        self.assertIn("--spot x,y,z --face x,y,z", text)  # the flags sdlca-card try accepts when there is no spot file
        self.assertLessEqual(len(text), 4000, "a skill is cut at 4000 characters")
