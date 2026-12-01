#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Does the test suite notice when a safety rule is removed? Each entry below changes one line of one careful file, in a throwaway COPY of
the repository (never in the working tree), then runs the one test file that should fail. A mutation that no test notices "survives", and the
script exits 1: that rule has no real test. It takes a few minutes, so lint.sh does not run it; run it on demand or on a schedule.

usage: python3 -I -B scripts/mutation-check.py [--list] [name ...]
  --list   print the mutation names and stop
  name     run only these mutations (default: all)
Exit status: 0 every mutation was caught, 1 one or more survived, 2 a mutation no longer applies (the code moved: update the table).
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (name, file, text that must occur once, replacement, test command run from the copy's root)
PY = ["python3", "-I", "-B", "-m", "unittest", "discover", "-s", "tests", "-p"]
SH = ["bash"]
MUTATIONS = [
    ("route-allow-everyone", "lib/route.py", '    return "allow" if sender in allowed else "deny:not-allowed"', '    return "allow"', PY + ["test_route.py"]),
    ("route-self-sender", "lib/route.py", '    if sender == "@@" + agent.lower():', "    if False:", PY + ["test_route.py"]),
    ("ratelimit-boundary", "lib/ratelimit.py", "if len(stamps) >= limit:", "if len(stamps) > limit:", PY + ["test_state_files.py"]),
    ("dedupe-keep", "lib/dedupe.py", "KEEP = 500", "KEEP = 501", PY + ["test_state_files.py"]),
    # (dropping the user-information check alone is not listed: the host-part pattern right after it refuses an @ as well, two guards for one rule.)
    ("safeurl-uppercase-scheme", "lib/safeurl.py", "if parts.scheme and not origin.startswith(parts.scheme + \":\"):", "if False:", PY + ["test_origin_parity.py"]),
    ("gitcred-https-only", "lib/gitcred.py", 'url.scheme != "https"', 'url.scheme not in ("https", "http")', PY + ["test_gitcred.py"]),
    ("common-trace-rotation", "lib/common.sh", "-gt 4194304 ] || exit 0", "-gt 4194304000 ] || exit 0", SH + ["tests/shell/test_common.sh"]),
    ("common-token-quote", "lib/common.sh", """  case "$t" in *'"'* | *\\\\*) return 1 ;; esac\n""", "", SH + ["tests/shell/test_common.sh"]),
    ("common-curl-fail", "lib/common.sh", "-sS --fail ", "-sS ", SH + ["tests/shell/test_tools.sh"]),
    ("look-cap-place", "bin/sdlca-look", "CAP_PLACE=45", "CAP_PLACE=30", SH + ["tests/shell/test_tools.sh"]),
    ("look-cap-aim", "bin/sdlca-look", "CAP_AIM=45", "CAP_AIM=30", SH + ["tests/shell/test_tools.sh"]),
    ("shot-screenshot-limit", "lib/shot.mjs", "timeout: 75000", "timeout: 30000", PY + ["test_shot_args.py"]),
]


def copy_tree(destination):
    skip = {".git", "node_modules", "design", "__pycache__"}
    for name in os.listdir(ROOT):
        if name in skip:
            continue
        source = os.path.join(ROOT, name)
        target = os.path.join(destination, name)
        if os.path.isdir(source):
            shutil.copytree(source, target, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
        else:
            shutil.copy2(source, target, follow_symlinks=False)
    modules = os.path.join(ROOT, "node_modules")
    if os.path.isdir(modules):
        os.symlink(modules, os.path.join(destination, "node_modules"))


def main(argv):
    if "--list" in argv:
        for entry in MUTATIONS:
            print(entry[0])
        return 0
    wanted = [a for a in argv if not a.startswith("-")]
    unknown = set(wanted) - {entry[0] for entry in MUTATIONS}
    if unknown:
        print("unknown mutation(s): " + ", ".join(sorted(unknown)), file=sys.stderr)
        return 2
    survived, stale = [], []
    with tempfile.TemporaryDirectory(prefix="sdlca-mutation-") as scratch:
        copy = os.path.join(scratch, "tree")
        os.mkdir(copy)
        copy_tree(copy)
        for name, path, old, new, command in MUTATIONS:
            if wanted and name not in wanted:
                continue
            target = os.path.join(copy, path)
            with open(target, encoding="utf-8") as handle:
                original = handle.read()
            if original.count(old) != 1:
                print("STALE     %s: the text to change occurs %d times in %s" % (name, original.count(old), path))
                stale.append(name)
                continue
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(original.replace(old, new))
            try:
                result = subprocess.run(command, cwd=copy, capture_output=True, text=True, timeout=900)
                caught = result.returncode != 0
            except subprocess.TimeoutExpired:
                caught = True  # a hang is a failure too
            finally:
                with open(target, "w", encoding="utf-8") as handle:
                    handle.write(original)
            print("%-9s %s" % ("caught" if caught else "SURVIVED", name))
            if not caught:
                survived.append(name)
    if stale:
        return 2
    if survived:
        print("%d mutation(s) survived: %s" % (len(survived), ", ".join(survived)))
        return 1
    print("every mutation was caught")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
