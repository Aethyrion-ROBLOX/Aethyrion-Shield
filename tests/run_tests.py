#!/usr/bin/env python3
"""
Aethyrion Shield -- regression test suite
=========================================
Run from anywhere:

    python tests/run_tests.py            # full suite
    python tests/run_tests.py -q         # summary only

What it checks
--------------
1. **Behaviour preservation** (the important one): every sample script in
   tests/samples/ is obfuscated under a wide matrix of option combinations
   and RNG seeds, then run in a real Lua VM and its result compared to the
   original's. The whole point of an obfuscator is that the program still
   does exactly what it did -- so any mismatch, or any output that fails to
   even load, is a hard failure.

   This needs the `lupa` package (a bundled Lua runtime: `pip install
   lupa`). If it isn't importable, the behavioural checks SKIP (loudly) and
   the structural checks below still run, so the suite is still useful in a
   bare environment -- it just can't prove runtime equivalence there.

2. **Structural checks** (always run, no VM needed): every obfuscation must
   not crash, must produce non-empty output, must keep Lua's block/bracket
   nesting balanced, and must never emit a statement after a top-level
   `return` (which would be a syntax error).

3. **Targeted regression tests** for every specific bug this suite was
   written to lock down (token-gluing, one-line block tracking, junk after
   `return`, `\\u{}` escapes, `//`, terse-guard statement splitting, Luau
   passthrough, and the Roblox .rbxlx pipeline).

Exit code is non-zero if anything fails, so this is CI-friendly.
"""

import os
import sys
import glob

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from utils import obfuscate, ObfuscateOptions          # noqa: E402
from utils import tokenize                              # noqa: E402
from utils.blocks import DepthTracker                   # noqa: E402
from utils import roblox                                # noqa: E402

try:
    from lupa import LuaRuntime
    _HAVE_LUPA = True
except Exception:
    _HAVE_LUPA = False

PRELUDE = open(os.path.join(HERE, "prelude.lua")).read()

# Hand-computed expected results for the Luau samples (whose raw form uses
# Luau-only syntax a stock-Lua VM can't run, so there's no "run the
# original" baseline -- these pin the desugaring's correctness directly).
LUAU_EXPECTED = {
    "01_types":  "7|10|20|99",
    "02_interp": "Hello Roblox, level 42!|sum=6 done|pre-ROBLOX-84",
    "03_ifexpr": "neg|zero|pos|mid",
    "04_unicode": "café|10|greet: Hi",
    "05_mixed_game": "player: 23|23",
}
# Luau samples that keep runtime-only Luau operators (+=, continue) in the
# output and therefore can't run in a plain-Lua VM -- checked structurally.
LUAU_PASSTHROUGH = {"06_passthrough"}

_BASE = dict(rename_vars=True, rename_functions=True, encode_strings=True,
             obfuscate_numbers=True, obfuscate_tables=True, junk_count=4,
             dead_code_count=2, flatten=True, closures=True, minify=True,
             banner=True, one_line=False, rename_table_keys=False)


def _variants():
    yield ("all-default", dict(_BASE))
    for k in ("rename_vars", "rename_functions", "encode_strings",
              "obfuscate_numbers", "obfuscate_tables", "flatten", "closures", "minify"):
        yield (f"no-{k}", {**_BASE, k: False})
    yield ("junk0-dead0", {**_BASE, "junk_count": 0, "dead_code_count": 0})
    yield ("heavy", {**_BASE, "junk_count": 12, "dead_code_count": 6})
    yield ("one-line", {**_BASE, "one_line": True})
    yield ("one-line-nojunk", {**_BASE, "one_line": True, "junk_count": 0, "dead_code_count": 0})
    yield ("no-minify-indent", {**_BASE, "minify": False})
    yield ("rename-keys", {**_BASE, "rename_table_keys": True})
    yield ("everything-off", {**_BASE, "rename_vars": False, "rename_functions": False,
            "encode_strings": False, "obfuscate_numbers": False, "obfuscate_tables": False,
            "flatten": False, "closures": False, "junk_count": 0, "dead_code_count": 0})


SEEDS = [0, 1, 2, 3]


def _clone(opts):
    return ObfuscateOptions(**opts.__dict__)


def _run_lua(src):
    L = LuaRuntime(unpack_returned_tuples=True)
    return L.execute(PRELUDE + "\n" + src)


def _canon(v):
    return (type(v).__name__, v)


# --------------------------------------------------------------------------
# Structural validation (no VM needed)
# --------------------------------------------------------------------------

def _structural_ok(out, luau):
    """Cheap static sanity checks on obfuscated output."""
    if not out.strip():
        return "empty output"
    toks = tokenize(out, luau=luau)
    # balanced block/bracket nesting
    tr = DepthTracker()
    for t in toks:
        tr.feed(t)
    if tr.depth != 0:
        return f"unbalanced nesting (depth ended at {tr.depth})"
    # no statement after a top-level `return` (would be a syntax error):
    # once a depth-0 `return` statement is seen, only its own expression /
    # a `;` / end-of-file may follow at depth 0.
    tr = DepthTracker()
    sig = [t for t in toks if t.type not in ("SPACE", "NEWLINE")]
    depth = 0
    saw_top_return = False
    tr = DepthTracker()
    for i, t in enumerate(sig):
        before = tr.depth
        if before == 0 and saw_top_return and t.type == "KEYWORD" and \
           t.value in ("local", "if", "for", "while", "repeat", "do", "function"):
            return "statement after top-level return"
        if before == 0 and t.type == "KEYWORD" and t.value == "return":
            saw_top_return = True
        elif before == 0 and t.type in ("NEWLINE",):
            pass
        tr.feed(t)
    return None


# --------------------------------------------------------------------------
# Test phases
# --------------------------------------------------------------------------

class Results:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.fails = []

    def ok(self):
        self.passed += 1

    def bad(self, where, msg, extra=None):
        self.failed += 1
        self.fails.append((where, msg, extra))


def phase_samples(res, quiet):
    lua_files = sorted(glob.glob(os.path.join(HERE, "samples", "lua", "*.lua")))
    luau_files = sorted(glob.glob(os.path.join(HERE, "samples", "luau", "*.luau")))

    for path in lua_files:
        name = os.path.basename(path)
        src = open(path).read()
        base = _run_lua(src) if _HAVE_LUPA else None
        for vname, od in _variants():
            for seed in SEEDS:
                try:
                    out, _ = obfuscate(src, _clone(ObfuscateOptions(seed=seed, luau=False, **od)))
                except Exception as e:
                    res.bad(f"{name}/{vname}/s{seed}", f"CRASH {type(e).__name__}: {e}")
                    continue
                serr = _structural_ok(out, luau=False)
                if serr:
                    res.bad(f"{name}/{vname}/s{seed}", f"STRUCT {serr}", out)
                    continue
                if _HAVE_LUPA:
                    try:
                        got = _run_lua(out)
                    except Exception as e:
                        res.bad(f"{name}/{vname}/s{seed}", f"RUNTIME {str(e).splitlines()[0][:120]}", out)
                        continue
                    if _canon(got) != _canon(base):
                        res.bad(f"{name}/{vname}/s{seed}", f"MISMATCH got={got!r} want={base!r}", out)
                        continue
                res.ok()

    for path in luau_files:
        name = os.path.splitext(os.path.basename(path))[0]
        src = open(path).read()
        for vname, od in _variants():
            for seed in SEEDS:
                try:
                    out, _ = obfuscate(src, _clone(ObfuscateOptions(seed=seed, luau=True, **od)))
                except Exception as e:
                    res.bad(f"{name}.luau/{vname}/s{seed}", f"CRASH {type(e).__name__}: {e}")
                    continue
                if name in LUAU_PASSTHROUGH:
                    vals = [t.value for t in tokenize(out, luau=True)
                            if t.type not in ("SPACE", "NEWLINE")]
                    if "continue" not in vals or not any(v in ("+=", "-=", "*=", "/=") for v in vals):
                        res.bad(f"{name}.luau/{vname}/s{seed}", "passthrough op dropped/mangled", out)
                        continue
                    res.ok()
                    continue
                serr = _structural_ok(out, luau=True)
                if serr:
                    res.bad(f"{name}.luau/{vname}/s{seed}", f"STRUCT {serr}", out)
                    continue
                if _HAVE_LUPA:
                    try:
                        got = _run_lua(out)
                    except Exception as e:
                        res.bad(f"{name}.luau/{vname}/s{seed}", f"RUNTIME {str(e).splitlines()[0][:120]}", out)
                        continue
                    want = LUAU_EXPECTED[name]
                    if str(got) != want:
                        res.bad(f"{name}.luau/{vname}/s{seed}", f"MISMATCH got={got!r} want={want!r}", out)
                        continue
                res.ok()


def phase_regressions(res):
    """Targeted checks for each specific bug the suite locks down."""
    def check(label, cond, detail=""):
        if cond:
            res.ok()
        else:
            res.bad(f"regression/{label}", detail or "assertion failed")

    def runs(src, **kw):
        out, _ = obfuscate(src, ObfuscateOptions(seed=1, **kw))
        if _HAVE_LUPA:
            return _run_lua(out), out
        return None, out

    # Bug A: junk/dead-code must not land after a terminal return.
    r, out = runs("local function f() local x=10 return x end return f()\n",
                  junk_count=8, dead_code_count=4, flatten=False, closures=False)
    check("junk-after-return", _structural_ok(out, False) is None and (r == 10 if _HAVE_LUPA else True),
          f"got {r!r}")

    # Bug B: NUMBER / hex / float glued to `..`.
    for s, want in (('return 5 .. "x"\n', "5x"),
                    ('return 0xFF .. "y"\n', "255y"),
                    ('return 3.5 .. "z"\n', "3.5z")):
        r, out = runs(s, obfuscate_numbers=False, flatten=False, closures=False,
                      junk_count=0, dead_code_count=0)
        check("number-concat-glue", _structural_ok(out, False) is None and (r == want if _HAVE_LUPA else True),
              f"{s!r} -> {r!r} want {want!r}")

    # Bug C: one-line block tracking with a nested function + do-block.
    src_c = ("local log={}\nlocal function m()\n local function i()\n  do log[#log+1]=1 end\n"
             "  log[#log+1]=2\n end\n i()\n return #log\nend\nreturn m()\n")
    r, out = runs(src_c, one_line=True, flatten=False, closures=False, junk_count=0, dead_code_count=0)
    check("one-line-nested-do", r == 2 if _HAVE_LUPA else _structural_ok(out, False) is None, f"got {r!r}")

    # Bug D: \u{} unicode escapes.
    r, out = runs('return "caf\\u{e9}"\n', luau=True, flatten=False, closures=False,
                  junk_count=0, dead_code_count=0)
    check("unicode-escape", r == "café" if _HAVE_LUPA else "\\195\\169" in out, f"got {r!r}")

    # Interpolation with \u{} inside a backtick string.
    r, out = runs('return `x \\u{48}\\u{69}`\n', luau=True, flatten=False, closures=False,
                  junk_count=0, dead_code_count=0)
    check("interp-unicode", r == "x Hi" if _HAVE_LUPA else True, f"got {r!r}")

    # `//` floor division survives in stock mode.
    r, out = runs('return 7 // 2\n', obfuscate_numbers=False, flatten=False, closures=False,
                  junk_count=0, dead_code_count=0)
    check("floor-div", (r == 3) if _HAVE_LUPA else "//" in out, f"got {r!r}")

    # Terse guard clause: `if c then return x end return y` on one line.
    r, out = runs("local function s(n) if n<0 then return -1 end return 1 end return s(-5)\n",
                  flatten=True, closures=False, junk_count=2, dead_code_count=1)
    check("terse-guard-flatten", (r == -1) if _HAVE_LUPA else _structural_ok(out, False) is None, f"got {r!r}")

    # Roblox .rbxlx pipeline: structure preserved, scripts rewritten, empty skipped.
    rbxlx = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<roblox version="4">\n'
        '  <Item class="ModuleScript"><Properties>'
        '<string name="Name">M</string>'
        '<ProtectedString name="Source"><![CDATA[\nreturn 1 + 2\n]]></ProtectedString>'
        '</Properties></Item>\n'
        '  <Item class="Script"><Properties>'
        '<ProtectedString name="Source"></ProtectedString>'
        '</Properties></Item>\n'
        '</roblox>\n'
    )
    try:
        out_xml, rep = roblox.process_roblox_file(rbxlx.encode("utf-8"), ObfuscateOptions(seed=1))
        import xml.etree.ElementTree as ET
        ET.fromstring(out_xml)  # must stay well-formed
        check("roblox-rbxlx", rep.scripts_obfuscated == 1 and rep.scripts_skipped_empty == 1,
              f"obf={rep.scripts_obfuscated} empty={rep.scripts_skipped_empty}")
    except Exception as e:
        check("roblox-rbxlx", False, f"{type(e).__name__}: {e}")

    # Roblox binary refusal.
    try:
        roblox.process_roblox_file(b"<roblox!\x89\xff\r\n\x1a\n\x00", ObfuscateOptions())
        check("roblox-binary-refused", False, "did not refuse binary")
    except roblox.RobloxFormatError:
        check("roblox-binary-refused", True)


def phase_version(res):
    """Version-check helper: comparison logic, placeholder detection, URL
    building, and graceful handling of every failure (all offline)."""
    import io
    import contextlib
    try:
        import check_version as cv
    except Exception as e:
        res.bad("version/import", f"could not import check_version: {e}")
        return

    # check_version.main() prints a verdict; swallow it here so the test
    # output stays clean (we only care about its return code).
    _real_main = cv.main
    def _quiet_main(argv):
        with contextlib.redirect_stdout(io.StringIO()):
            return _real_main(argv)
    cv.main = _quiet_main

    def check(label, cond, detail=""):
        res.ok() if cond else res.bad(f"version/{label}", detail or "assertion failed")

    for a, b, e in [("2.0.0", "2.0.0", 0), ("2.0.0", "2.1.0", -1), ("2.1.0", "2.0.0", 1),
                    ("2.10.0", "2.9.0", 1), ("v2.0", "2.0.0", 0), ("1.0", "1.0.0", 0),
                    ("3", "2.9.9", 1), ("2.0.0-beta", "2.0.0", 0)]:
        check(f"compare({a},{b})", cv.compare_versions(a, b) == e,
              f"got {cv.compare_versions(a, b)} want {e}")

    check("configured-real", cv._is_configured("Fedxrxl/Aethyrion-Shield"))
    check("configured-placeholder", not cv._is_configured("your-username/your-repo"))
    check("configured-empty", not cv._is_configured(""))
    check("configured-nolslash", not cv._is_configured("justaname"))
    check("url", cv.version_url("o/r", "main", "VERSION")
          == "https://raw.githubusercontent.com/o/r/main/VERSION")

    # main() must never raise and must return 0 for the not-configured case
    # and the offline case (fetch patched to raise), 10 when an update is up.
    check("main-unconfigured", cv.main(["your-username/your-repo"]) == 0)
    orig = cv.fetch_remote_version
    try:
        cv.fetch_remote_version = lambda *a, **k: "999.0.0"
        check("main-update-available", cv.main(["owner/realrepo"]) == 10)
        cv.fetch_remote_version = lambda *a, **k: cv.LOCAL_VERSION
        check("main-up-to-date", cv.main(["owner/realrepo"]) == 0)

        def boom(*a, **k):
            raise OSError("offline")
        cv.fetch_remote_version = boom
        check("main-offline-graceful", cv.main(["owner/realrepo"]) == 0)
    finally:
        cv.fetch_remote_version = orig


def main():
    quiet = "-q" in sys.argv
    res = Results()
    if not _HAVE_LUPA:
        print("!! lupa not installed -- behavioural (run-in-VM) checks are SKIPPED.")
        print("!! Install it with `pip install lupa` to prove runtime equivalence.")
        print("!! Structural + regression checks still run below.\n")
    phase_samples(res, quiet)
    phase_regressions(res)
    phase_version(res)

    print("=" * 64)
    mode = "behavioural + structural" if _HAVE_LUPA else "structural only (no lupa)"
    print(f"Aethyrion Shield test suite ({mode})")
    print(f"  passed: {res.passed}   failed: {res.failed}")
    if res.fails:
        print("-" * 64)
        shown = 0
        for where, msg, extra in res.fails:
            print(f"  FAIL  {where}\n        {msg}")
            if extra and shown < 8:
                body = extra.split("\n", 1)[-1][:240]
                print(f"        out: {body}")
                shown += 1
        print("=" * 64)
        print("RESULT: FAIL")
        return 1
    print("=" * 64)
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
