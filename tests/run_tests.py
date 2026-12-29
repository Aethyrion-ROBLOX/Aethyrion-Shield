#!/usr/bin/env python3
"""
Aethyrion Shield -- regression + runtime-equivalence test suite
===============================================================
Run from anywhere:

    python tests/run_tests.py            # full suite
    python tests/run_tests.py -q         # summary only

Three kinds of check, counted SEPARATELY (passed / failed / skipped):

1. **Runtime equivalence** (the real proof): every sample script is
   obfuscated under a matrix of option combinations and RNG seeds, then
   BOTH the original and the obfuscated version are executed in a real Lua
   VM (via the `lupa` package) and their results compared. If they ever
   differ, or the obfuscated output fails to load, that is a hard FAIL.

   If `lupa` is not installed, these checks are reported as **SKIPPED**,
   never as passed -- an honest count. Install it with `pip install lupa`
   to actually establish runtime equivalence. (The structural + regression
   checks below still run without it.)

2. **Structural checks** (no VM needed): the obfuscated output must keep
   Lua's block/bracket nesting balanced and must not place a bare statement
   after a top-level `return`. These run always.

3. **Targeted regression tests** for every specific bug this suite locks
   down -- the correctness bugs in the transforms, the Roblox XML pipeline,
   the GitHub validation, and the structural checker itself.

Exit code is non-zero if anything FAILED (skipped alone never fails the run).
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
    _LUA_VERSION = str(LuaRuntime().eval("_VERSION"))
except Exception:
    _HAVE_LUPA = False
    _LUA_VERSION = None

PRELUDE = open(os.path.join(HERE, "prelude.lua")).read()

# --------------------------------------------------------------------------
# Real Luau runtime (optional). Section 12 requires that Luau compatibility
# be proven against an actual Luau runtime, not just a Lua VM -- so if a
# `luau` binary is reachable we run genuine Luau equivalence checks, and if
# it is NOT we mark those checks SKIPPED (never passed). We deliberately do
# NOT ship a luau binary (platform-specific); point the suite at one with
# the AETHYRION_LUAU env var or by putting `luau` on PATH.
# Luau sandboxes the global `os` table as read-only, so the lupa prelude's
# `os.time = ...` mutation is rebound to a fresh table for Luau only.
# --------------------------------------------------------------------------
import shutil as _shutil
import subprocess as _subprocess
import tempfile as _tempfile

PRELUDE_LUAU = PRELUDE.replace(
    "os = os or {}; os.time = function() return 0 end",
    "os = { time = function() return 0 end, clock = function() return 0 end, "
    "date = function() return '' end }")


def _find_luau():
    cand = os.environ.get("AETHYRION_LUAU") or _shutil.which("luau")
    if not cand or not os.path.exists(cand):
        return None
    try:
        p = os.path.join(_tempfile.gettempdir(), "_aeth_luau_probe.luau")
        with open(p, "w") as f:
            f.write("print(1)")
        r = _subprocess.run([cand, p], capture_output=True, text=True, timeout=20)
        os.unlink(p)
        return cand if (r.returncode == 0 and r.stdout.strip() == "1") else None
    except Exception:
        return None


_LUAU = _find_luau()
_HAVE_LUAU = _LUAU is not None


def _run_luau(src, luau_syntax=True):
    """Run `src` (a chunk ending in `return <expr>`) in the real Luau
    runtime and return tostring() of its result. Wrapped in a vararg
    function so a top-level `return` and top-level `...` both behave as
    they do when the chunk is executed directly. Raises on a Luau error."""
    prog = ("local __p = print\n" + PRELUDE_LUAU
            + "\nlocal function __M(...)\n" + src + "\nend\n__p(tostring(__M()))")
    p = _tempfile.NamedTemporaryFile("w", suffix=".luau", delete=False)
    p.write(prog)
    p.close()
    try:
        r = _subprocess.run([_LUAU, p.name], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(p.name)
    if r.returncode != 0:
        err = (r.stderr.strip().splitlines() or ["(no stderr)"])[-1]
        raise RuntimeError(err[:160])
    return r.stdout.strip()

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

# Every transform's obfuscation knobs, for the "each transform alone" and
# "each transform off" matrices.
_TRANSFORMS = ["rename_vars", "rename_functions", "encode_strings",
               "obfuscate_numbers", "obfuscate_tables", "flatten", "closures"]


def _variants():
    yield ("all-default", dict(_BASE))
    # each major transform OFF on its own
    for k in _TRANSFORMS + ["minify"]:
        yield (f"no-{k}", {**_BASE, k: False})
    # each transform ALONE (everything else off)
    _alloff = {k: False for k in _TRANSFORMS}
    _alloff.update(junk_count=0, dead_code_count=0, minify=False, banner=False,
                   one_line=False, rename_table_keys=False)
    for k in _TRANSFORMS:
        yield (f"solo-{k}", {**_alloff, k: True})
    yield ("junk0-dead0", {**_BASE, "junk_count": 0, "dead_code_count": 0})
    yield ("heavy", {**_BASE, "junk_count": 12, "dead_code_count": 6})
    yield ("one-line", {**_BASE, "one_line": True})
    yield ("one-line-heavy", {**_BASE, "one_line": True, "junk_count": 10,
                              "dead_code_count": 5, "rename_table_keys": True})
    yield ("no-minify-indent", {**_BASE, "minify": False})
    yield ("rename-keys", {**_BASE, "rename_table_keys": True})
    yield ("everything-off", dict(_alloff))
    yield ("all-on-norename", {**_BASE, "rename_vars": False, "rename_functions": False})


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

# Keywords that can only ever begin a NEW statement -- never continue an
# expression -- so seeing one at depth 0 after a top-level `return` means a
# statement was (illegally) placed after the return. `function` and `if` are
# deliberately EXCLUDED: `return function() ... end` and (Luau)
# `return if c then a else b` are valid return-value expressions, and the
# old checker wrongly flagged the former.
_STMT_ONLY_KEYWORDS = {"local", "while", "for", "repeat", "do", "break",
                       "goto", "return"}


def _structural_ok(out, luau):
    """Lightweight static validity checks on obfuscated output (the fallback
    when the Lua VM isn't available; runtime execution is the stronger
    check). Returns an error string, or None if OK.

    NEWLINE tokens are handled correctly: DepthTracker.feed ignores anything
    that isn't an OP or KEYWORD, so newlines never perturb the depth count;
    and the token scan below filters SPACE/NEWLINE out entirely."""
    if not out.strip():
        return "empty output"
    toks = tokenize(out, luau=luau)

    # 1) Balanced block/bracket nesting, never dipping negative.
    tr = DepthTracker()
    for t in toks:
        tr.feed(t)
        if tr.depth < 0:
            return "nesting went negative (unbalanced close)"
    if tr.depth != 0:
        return f"unbalanced nesting (depth ended at {tr.depth})"

    # 2) No bare statement after a top-level `return`. A depth-0 `return`
    #    must be the last statement of the chunk; the only things that may
    #    follow it are its own return-value expression and an optional `;`.
    #    We flag a statement-only keyword appearing at depth 0 AFTER a
    #    depth-0 return (function/if are not statement-only, so returning a
    #    function literal or an if-expression is not flagged).
    sig = [t for t in toks if t.type not in ("SPACE", "NEWLINE")]
    tr = DepthTracker()
    saw_top_return = False
    for t in sig:
        at_depth0 = (tr.depth == 0)
        if at_depth0 and saw_top_return and t.type == "KEYWORD" \
                and t.value in _STMT_ONLY_KEYWORDS:
            return "statement after top-level return"
        if at_depth0 and t.type == "KEYWORD" and t.value == "return":
            saw_top_return = True
        tr.feed(t)
    return None


# --------------------------------------------------------------------------
# Result bookkeeping
# --------------------------------------------------------------------------

class Results:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.fails = []
        self.skip_reasons = {}

    def ok(self, n=1):
        self.passed += n

    def skip(self, reason, n=1):
        self.skipped += n
        self.skip_reasons[reason] = self.skip_reasons.get(reason, 0) + n

    def bad(self, where, msg, extra=None):
        self.failed += 1
        self.fails.append((where, msg, extra))


# --------------------------------------------------------------------------
# Phase 1+2: samples (runtime equivalence + structural)
# --------------------------------------------------------------------------

def phase_samples(res):
    lua_files = sorted(glob.glob(os.path.join(HERE, "samples", "lua", "*.lua")))
    luau_files = sorted(glob.glob(os.path.join(HERE, "samples", "luau", "*.luau")))

    for path in lua_files:
        name = os.path.basename(path)
        src = open(path).read()
        base = None
        if _HAVE_LUPA:
            try:
                base = _run_lua(src)
            except Exception as e:
                res.bad(f"{name}", f"BASELINE original failed: {str(e).splitlines()[0][:100]}")
                continue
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
                res.ok()  # structural check passed
                if not _HAVE_LUPA:
                    res.skip("lupa not installed (runtime equivalence)")
                    continue
                try:
                    got = _run_lua(out)
                except Exception as e:
                    res.bad(f"{name}/{vname}/s{seed}", f"RUNTIME {str(e).splitlines()[0][:110]}", out)
                    continue
                if _canon(got) != _canon(base):
                    res.bad(f"{name}/{vname}/s{seed}", f"MISMATCH got={got!r} want={base!r}", out)
                    continue
                res.ok()  # runtime equivalence passed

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
                    else:
                        res.ok()
                    continue
                serr = _structural_ok(out, luau=True)
                if serr:
                    res.bad(f"{name}.luau/{vname}/s{seed}", f"STRUCT {serr}", out)
                    continue
                res.ok()
                if not _HAVE_LUPA:
                    res.skip("lupa not installed (runtime equivalence)")
                    continue
                try:
                    got = _run_lua(out)
                except Exception as e:
                    res.bad(f"{name}.luau/{vname}/s{seed}", f"RUNTIME {str(e).splitlines()[0][:110]}", out)
                    continue
                want = LUAU_EXPECTED[name]
                if str(got) != want:
                    res.bad(f"{name}.luau/{vname}/s{seed}", f"MISMATCH got={got!r} want={want!r}", out)
                    continue
                res.ok()


# --------------------------------------------------------------------------
# Phase 3: targeted regression tests
# --------------------------------------------------------------------------

def _obf_run(src, **kw):
    out, _ = obfuscate(src, ObfuscateOptions(seed=kw.pop("seed", 1), **kw))
    val = _run_lua(out) if _HAVE_LUPA else None
    return out, val


def phase_regressions(res):
    def expect(label, src, want, no_base=False, **kw):
        """Obfuscate, structurally check, and (if lupa) assert the result
        equals `want`. Unless `no_base` is set, also assert it equals the
        ORIGINAL source's own result (a stronger equivalence check). Set
        `no_base` for Luau-only syntax whose raw form a plain-Lua VM can't
        run (e.g. backtick string interpolation)."""
        try:
            out, got = _obf_run(src, **kw)
        except Exception as e:
            res.bad(f"regression/{label}", f"crash/runtime {type(e).__name__}: {e}")
            return
        serr = _structural_ok(out, luau=kw.get("luau", False))
        if serr:
            res.bad(f"regression/{label}", f"STRUCT {serr}", out)
            return
        res.ok()
        if not _HAVE_LUPA:
            res.skip("lupa not installed (runtime equivalence)")
            return
        if str(got) != str(want):
            res.bad(f"regression/{label}", f"got={got!r} want={want!r}", out)
            return
        if not no_base and _canon(got) != _canon(_run_lua(src)):
            res.bad(f"regression/{label}", f"obf result {got!r} != original result", out)
            return
        res.ok()

    RK = dict(rename_vars=True, rename_functions=True, encode_strings=False,
              obfuscate_numbers=False, obfuscate_tables=False, junk_count=0,
              dead_code_count=0, flatten=False, closures=False, minify=False, banner=False)

    # --- renamer: `local x = <expr using x>` resolves RHS to the OUTER x ---
    expect("renamer-local-x-eq-x",
           'local x=10\nlocal function f() local x = x + 1 return x end\nreturn f().."|"..x',
           "11|10", **RK)
    expect("renamer-local-x-or-default",
           'x = 5\nlocal function f() local x = x or 99 return x end\nreturn f()',
           5, **RK)
    expect("renamer-param-shadow-idiom",
           'local function f(parent) local parent = parent or "W" return parent end\nreturn f(nil).."|"..f("P")',
           "W|P", **RK)

    # --- prescan: 2nd name of `local a, b = ...` is NOT a global (so with
    #     rename_functions off it isn't renamed where the def isn't) ---
    expect("prescan-comma-continuation",
           ('local function make()\n local n=0\n local function inc() n=n+1 return n end\n'
            ' local function get() return n end\n return inc, get\nend\n'
            'local inc, get = make()\ninc();inc();inc()\nreturn get().."|"..inc()'),
           "3|4",
           rename_vars=True, rename_functions=False, encode_strings=False,
           obfuscate_numbers=False, obfuscate_tables=False, junk_count=0,
           dead_code_count=0, flatten=True, closures=False, minify=False, banner=False)

    # --- control_flow: self-referential local not hoisted unsafely (rename off) ---
    expect("controlflow-selfref-hoist",
           ('local y=5\nlocal function f()\n local a=1\n local b=2\n local y=y+1\n'
            ' local c=a+b\n return y+c\nend\nreturn f().."|"..y'),
           "9|5",
           rename_vars=False, rename_functions=False, encode_strings=False,
           obfuscate_numbers=False, obfuscate_tables=False, junk_count=0,
           dead_code_count=0, flatten=True, closures=False, minify=False, banner=False)

    # --- minifier: number glued to '..', floor div, unicode (earlier bugs) ---
    expect("glue-number-concat", 'return 5 .. "x"', "5x",
           obfuscate_numbers=False, flatten=False, closures=False, junk_count=0, dead_code_count=0)
    expect("floor-div", 'return 7 // 2', 3,
           obfuscate_numbers=False, flatten=False, closures=False, junk_count=0, dead_code_count=0)
    expect("unicode-escape", 'return "caf\\u{e9}"', "café",
           luau=True, flatten=False, closures=False, junk_count=0, dead_code_count=0)
    expect("interp-unicode", 'return `x \\u{48}\\u{69}`', "x Hi", no_base=True,
           luau=True, flatten=False, closures=False, junk_count=0, dead_code_count=0)
    expect("terse-guard-flatten",
           "local function s(n) if n<0 then return -1 end return 1 end return s(-5)", -1,
           flatten=True, closures=False, junk_count=2, dead_code_count=1)

    # --- structural checker must NOT false-flag returning a function value ---
    if _structural_ok("local f\nf=function() return 1 end\nreturn function() return f() end", luau=False) is None:
        res.ok()
    else:
        res.bad("regression/struct-return-function", "false-flagged `return function() end`")

    # --- renamer: Luau if-expression initializers evaluate in the enclosing
    #     scope (the RHS `if ... then x ...` must bind x to the OUTER x).
    #     Tested two ways: end-to-end with --luau (desugars + renames + runs)
    #     and directly on _rhs_end's span scan (raw `if`, no desugar). ---
    expect("ifexpr-shadow",
           'local x=10\nlocal function f() local x = if true then x else 0 return x end\nreturn f()',
           10, no_base=True, luau=True, rename_functions=False, encode_strings=False,
           obfuscate_numbers=False, obfuscate_tables=False, junk_count=0, dead_code_count=0,
           flatten=False, closures=False, minify=False, banner=False)
    expect("ifexpr-nested-elseif",
           'local a=3\nlocal function f() local a = if a>5 then "big" elseif a>1 then "mid" else "low" return a end\nreturn f()',
           "mid", no_base=True, luau=True, rename_functions=False, encode_strings=False,
           obfuscate_numbers=False, obfuscate_tables=False, junk_count=0, dead_code_count=0,
           flatten=False, closures=False, minify=False, banner=False)
    expect("ifexpr-typed-local",
           'local x=5\nlocal function f() local x: number = if true then x else 0 return x end\nreturn f()',
           5, no_base=True, luau=True, rename_functions=False, encode_strings=False,
           obfuscate_numbers=False, obfuscate_tables=False, junk_count=0, dead_code_count=0,
           flatten=False, closures=False, minify=False, banner=False)
    expect("ifexpr-func-in-branch",
           'local x=4\nlocal function f() local g = if true then function() return x end else function() return 0 end return g() end\nreturn f()',
           4, no_base=True, luau=True, rename_functions=False, encode_strings=False,
           obfuscate_numbers=False, obfuscate_tables=False, junk_count=0, dead_code_count=0,
           flatten=False, closures=False, minify=False, banner=False)
    # MULTILINE if-expressions (if begins on a new line after an operator):
    _IFKW = dict(no_base=True, luau=True, rename_functions=False, encode_strings=False,
                 obfuscate_numbers=False, obfuscate_tables=False, junk_count=0,
                 dead_code_count=0, flatten=False, closures=False, minify=False, banner=False)
    expect("ifexpr-multiline-eq",
           'local f = function()\n local x =\n  if true then 1 else 2\n return x\nend\nreturn f()', 1, **_IFKW)
    expect("ifexpr-multiline-and",
           'local a=true\nlocal function f() local x = a and\n  if true then 5 else 6 return x end\nreturn f()', 5, **_IFKW)
    expect("ifexpr-multiline-comma",
           'local function f() local a,b = 1,\n  if false then 2 else 3 return a+b end\nreturn f()', 4, **_IFKW)
    expect("ifexpr-multiline-shadow",
           'local x=10\nlocal function f() local x =\n  if x>5 then x else 0 return x end\nreturn f()', 10, **_IFKW)
    expect("ifexpr-multiline-nested",
           'local function f() local y =\n  if false then 1\n  else if true then 7 else 8\n  return y end\nreturn f()', 7, **_IFKW)
    expect("ifexpr-multiline-return",
           'local function f()\n return\n  if 3>2 then "yes" else "no"\nend\nreturn f()', "yes", **_IFKW)
    _phase_rhs_end(res)
    _phase_varargs(res)

    # --- Roblox XML pipeline ---
    _phase_roblox(res)

    # --- GitHub: branch is URL-encoded in the query (no network) ---
    _phase_github(res)


def _phase_rhs_end(res):
    """Direct unit tests of renamer._rhs_end: the span it returns for a
    `local ... = <rhs>` must cover the whole initializer, including raw
    Luau if-expressions (no desugaring), function literals and nesting --
    and must stop exactly at the next statement."""
    from utils.renamer import _rhs_end
    from utils.lexer import tokenize

    def span(stmt_plus_tail):
        sig = [t for t in tokenize(stmt_plus_tail, luau=True)
               if t.type not in ("SPACE", "NEWLINE")]
        eq = next(i for i, t in enumerate(sig) if t.value == "=")
        end = _rhs_end(sig, eq + 1, len(sig))
        return " ".join(t.value for t in sig[eq + 1:end])

    def check(label, got, want):
        res.ok() if got == want else res.bad(f"regression/rhs_end-{label}", f"got {got!r} want {want!r}")

    check("plain", span("local x = a + 1 return x"), "a + 1")
    check("if-expr", span("local x = if a then b else c return x"), "if a then b else c")
    check("if-elseif", span("local x = if a then b elseif d then e else f local y=1"),
          "if a then b elseif d then e else f")
    check("if-nested-else", span("local x = if a then b else if d then e else f return x"),
          "if a then b else if d then e else f")
    check("if-expr-ops", span("local x = if a then b+1 else c*2 return x"),
          "if a then b + 1 else c * 2")
    check("func-literal", span("local f = function() return 1 end local g=2"),
          "function ( ) return 1 end")
    check("if-with-func", span("local g = if c then function() return 1 end else nil return g"),
          "if c then function ( ) return 1 end else nil")
    # a bare `if` in OPERATOR position (not an if-expr) ends the RHS:
    check("if-after-value", span("local x = foo if cond then end"), "foo")


def _phase_varargs(res):
    """A Luau if-expression whose branch/condition references `...` must
    desugar to a VARIADIC IIFE that forwards the enclosing function's
    varargs -- never capturing varargs from the wrong scope, and preserving
    multiple return values. (Structural check always; runtime when lupa.)"""
    kw = dict(luau=True, rename_vars=False, rename_functions=False,
              encode_strings=False, obfuscate_numbers=False, obfuscate_tables=False,
              junk_count=0, dead_code_count=0, flatten=False, closures=False,
              minify=False, banner=False)
    cases = [
        ("va-passthrough", 'local function f(...)\n return if true then ... else nil\nend\nreturn f(1,2)', (1, 2)),
        ("va-select", 'local function f(...) return if true then select("#", ...) else 0 end\nreturn f(1,2,3)', 3),
        ("va-parens-truncate", 'local function f(...) return if true then (...) else nil end\nreturn f(7,8)', 7),
        ("va-none-nonvariadic", 'local function f() local x = if true then 1 else 2 return x end\nreturn f()', 1),
        ("va-in-condition", 'local function f(...) return if select("#",...)>1 then "many" else "few" end\nreturn f(1,2)', "many"),
        ("va-nested-own", 'local function f(...)\n local g=function(...) return select("#",...) end\n return if true then g(...) else 0\nend\nreturn f(1,2,3,4)', 4),
        ("va-nested-ifexpr", 'local function f(...) return if false then 0 else if true then ... else nil end\nreturn f(5,6)', (5, 6)),
        ("va-else-branch", 'local function f(...) return if false then nil else ... end\nreturn f(9)', 9),
    ]
    for label, src, want in cases:
        try:
            out, _ = obfuscate(src, _clone(ObfuscateOptions(seed=0, **kw)))
        except Exception as e:
            res.bad(f"regression/{label}", f"obfuscate crash {type(e).__name__}: {e}")
            continue
        serr = _structural_ok(out, luau=True)
        if serr:
            res.bad(f"regression/{label}", f"STRUCT {serr}", out)
            continue
        res.ok()
        if not _HAVE_LUPA:
            res.skip("lupa not installed (runtime equivalence)")
            continue
        L = LuaRuntime(unpack_returned_tuples=True)
        try:
            got = L.execute(PRELUDE + "\n" + out)
        except Exception as e:
            res.bad(f"regression/{label}", f"RUNTIME {str(e).splitlines()[0][:110]}", out)
            continue
        got_t = tuple(got) if isinstance(got, tuple) else got
        if got_t == want:
            res.ok()
        else:
            res.bad(f"regression/{label}", f"got={got_t!r} want={want!r}", out)


def _phase_roblox(res):
    from utils import ObfuscateOptions as OO
    doc = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<!-- keep me -->\n'
           '<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" version="4">\n'
           '  <?pi keep ?>\n'
           '  <Item class="ModuleScript"><Properties>'
           '<ProtectedString name="Source"><![CDATA[\nreturn 1 + 2\n]]></ProtectedString>'
           '</Properties></Item>\n'
           '  <Item class="Script"><Properties>'
           '<ProtectedString name="Source"></ProtectedString>'
           '</Properties></Item>\n'
           '</roblox>\n')

    def _check(label, cond):
        res.ok() if cond else res.bad(f"regression/{label}", "assertion failed")

    # plain
    out, rep = roblox.process_roblox_file(doc.encode("utf-8"), OO(seed=1))
    _check("roblox-counts", rep.scripts_found == 2 and rep.scripts_obfuscated == 1
           and rep.scripts_skipped_empty == 1 and rep.scripts_failed == 0 and rep.ok)
    _check("roblox-keep-comment", "keep me" in out)
    _check("roblox-keep-pi", "<?pi keep ?>" in out)
    _check("roblox-keep-decl", out.lstrip().startswith("<?xml"))
    _check("roblox-keep-namespace", "xmlns:xmime" in out)
    import xml.etree.ElementTree as ET
    try:
        ET.fromstring(out)
        _check("roblox-wellformed", True)
    except Exception:
        _check("roblox-wellformed", False)
    if _HAVE_LUPA:
        import re as _re
        body = _re.search(r'name="Source">(.*?)</ProtectedString>', out, _re.DOTALL).group(1)
        _check("roblox-script-runs", _run_lua(roblox._decode_source_body(body)) == 3)
    else:
        res.skip("lupa not installed (runtime equivalence)")

    # BOM accepted + preserved
    out_b, rep_b = roblox.process_roblox_file(("\ufeff" + doc).encode("utf-8"), OO(seed=1))
    _check("roblox-bom", out_b.startswith("\ufeff") and rep_b.scripts_obfuscated == 1)

    # a failing script is surfaced, not silently "succeeded"
    _real = roblox.obfuscate
    try:
        roblox.obfuscate = lambda s, o: (_ for _ in ()).throw(RuntimeError("boom"))
        _out, _rep = roblox.process_roblox_file(doc.encode("utf-8"), OO(seed=1))
        _check("roblox-failure-surfaced", _rep.scripts_failed == 1 and not _rep.ok
               and "return 1 + 2" in _out)
    finally:
        roblox.obfuscate = _real

    # malformed XML -> accurate (not "binary") error
    try:
        roblox.process_roblox_file(b"<roblox><oops></roblox>", OO())
        _check("roblox-malformed", False)
    except roblox.RobloxFormatError as e:
        _check("roblox-malformed", "not well-formed" in str(e))

    # binary rejected
    try:
        roblox.process_roblox_file(b"<roblox!\x89\xff\r\n\x1a\n\x00", OO())
        _check("roblox-binary", False)
    except roblox.RobloxFormatError as e:
        _check("roblox-binary", "BINARY" in str(e))

    # --- CDATA boundary handling: a `</ProtectedString>` that only appears
    #     INSIDE the Lua source (string / comment / long-bracket string, all
    #     inside CDATA) must never be mistaken for the real closing tag; the
    #     output must stay well-formed and the script behave identically. ---
    import xml.etree.ElementTree as _ET

    def _wrap(cdata_body):
        return ('<?xml version="1.0"?>\n<roblox version="4"><Item class="Script">'
                '<Properties><ProtectedString name="Source">' + cdata_body +
                '</ProtectedString></Properties></Item></roblox>\n')

    def _first_src(xml_text):
        sp = roblox._find_source_spans(xml_text)
        t, o, bs, cs, ce = sp[0]
        return roblox._decode_source_body(xml_text[bs:cs])

    cdata_cases = {
        "cdata-closetag-in-string": '<![CDATA[\nlocal s = "</ProtectedString>"\nreturn s\n]]>',
        "cdata-closetag-in-comment": '<![CDATA[\n-- </ProtectedString>\nreturn 42\n]]>',
        "cdata-closetag-in-longstring": '<![CDATA[\nlocal s = [[</ProtectedString>x]]\nreturn #s\n]]>',
        "cdata-multiple-sections": '<![CDATA[\nlocal a=1\n]]><![CDATA[\nreturn a+41\n]]>',
        "cdata-literal-bracket-gt": '<![CDATA[\nreturn "a" .. "]]" .. ">b"\n]]>',
    }
    for label, body in cdata_cases.items():
        doc = _wrap(body)
        out, rep = roblox.process_roblox_file(doc.encode("utf-8"), OO(seed=2))
        ok_struct = (rep.scripts_obfuscated == 1 and rep.scripts_failed == 0 and rep.ok)
        try:
            _ET.fromstring(out)
            wellformed = True
        except Exception:
            wellformed = False
        if not (ok_struct and wellformed):
            res.bad(f"regression/{label}", f"obf={rep.scripts_obfuscated} failed={rep.scripts_failed} wellformed={wellformed}")
            continue
        res.ok()
        if _HAVE_LUPA:
            if str(_run_lua(_first_src(out))) == str(_run_lua(_first_src(doc))):
                res.ok()
            else:
                res.bad(f"regression/{label}", "obf result != original result")
        else:
            res.skip("lupa not installed (runtime equivalence)")

    # prolog comment / PI before root is accepted
    _check("roblox-prolog-comment", roblox.detect_format(b"<!-- c -->\n<roblox></roblox>") == "xml")
    _check("roblox-prolog-pi", roblox.detect_format(b"<?custom x?>\n<roblox></roblox>") == "xml")
    _check("roblox-prolog-not-roblox", roblox.detect_format(b"<!-- c -->\n<html></html>") == "unknown")

    # single-quoted Source attribute + attribute ordering
    sq = ("<?xml version='1.0'?>\n<roblox><Item class='ModuleScript'><Properties>"
          "<ProtectedString name='Source'><![CDATA[\nreturn 1+1\n]]></ProtectedString>"
          "</Properties></Item></roblox>")
    out_sq, rep_sq = roblox.process_roblox_file(sq.encode("utf-8"), OO(seed=1))
    _check("roblox-single-quote-attr", rep_sq.scripts_obfuscated == 1 and rep_sq.ok)

    # --- XML-correct Source extraction: comments / PIs / mixed text+CDATA /
    #     multiple & empty CDATA sections must decode to the EXACT Lua text,
    #     and XML-looking text inside the source must survive untouched. The
    #     extracted source is checked against the expected string exactly. ---
    def _wrap(cd):
        return ('<?xml version="1.0"?>\n<roblox version="4"><Item class="Script">'
                '<Properties><ProtectedString name="Source">' + cd +
                '</ProtectedString></Properties></Item></roblox>')

    def _et_source(xml_text):
        for el in _ET.fromstring(xml_text).iter():
            if el.tag in ("ProtectedString", "string") and el.get("name") == "Source":
                return el.text or ""
        return None

    extract_cases = {
        "extract-comment-between-cdata": ('<![CDATA[return ]]><!-- x --><![CDATA[42]]>', 'return 42'),
        "extract-pi-between-cdata": ('<![CDATA[return ]]><?pi d?><![CDATA[7]]>', 'return 7'),
        "extract-multiple-cdata": ('<![CDATA[a]]><![CDATA[b]]><![CDATA[c]]>', 'abc'),
        "extract-text-mixed-cdata": ('x <![CDATA[y]]> z', 'x y z'),
        "extract-empty-cdata": ('<![CDATA[]]>n<![CDATA[]]>', 'n'),
        "extract-xml-in-string": ('<![CDATA[return "<a></a>"]]>', 'return "<a></a>"'),
        "extract-xml-in-comment": ('<![CDATA[-- </ProtectedString>\nok]]>', '-- </ProtectedString>\nok'),
        "extract-xml-in-longstring": ('<![CDATA[x=[[</ProtectedString>]]]]>', 'x=[[</ProtectedString>]]'),
    }
    for label, (cd, exp) in extract_cases.items():
        doc = _wrap(cd)
        # authoritative (ElementTree) and the helper decoder must both match exactly
        got_et = _et_source(doc)
        got_helper = roblox._decode_source_body(cd)
        _check(label + "-et", got_et == exp)
        _check(label + "-helper", got_helper == exp)
        # end-to-end: the obfuscated document is still well-formed XML, the
        # one script was obfuscated, and re-extracting its source yields the
        # obfuscated Lua (not XML markup). These expected values are source
        # *fragments*, so they're checked by exact string equality, not by
        # execution -- runtime equivalence of complete programs through the
        # CDATA path is covered by the cdata_cases above.
        out_x, rep_x = roblox.process_roblox_file(doc.encode("utf-8"), OO(seed=3))
        try:
            _ET.fromstring(out_x)
            wf = True
        except Exception:
            wf = False
        _check(label + "-valid", wf and rep_x.ok and rep_x.scripts_obfuscated == 1)

    # --- fake Source inside a PI / comment must NOT be matched, and the
    #     document must be returned UNMODIFIED (never partially rewritten). ---
    for label, doc in [
        ("roblox-fake-source-in-pi",
         '<?fake <ProtectedString name="Source"><![CDATA[return 1]]></ProtectedString> ?>\n<roblox></roblox>'),
        ("roblox-fake-source-in-comment",
         '<!-- <ProtectedString name="Source"><![CDATA[x]]></ProtectedString> -->\n<roblox></roblox>'),
    ]:
        out_f, rep_f = roblox.process_roblox_file(doc.encode("utf-8"), OO(seed=1))
        _check(label, rep_f.scripts_obfuscated == 0 and out_f == doc)

    # real Source AFTER a processing instruction is still found & obfuscated
    doc_pi = ('<?xml version="1.0"?>\n<?somepi d?>\n<roblox><Item class="Script"><Properties>'
              '<ProtectedString name="Source"><![CDATA[\nreturn 2+2\n]]></ProtectedString>'
              '</Properties></Item></roblox>')
    out_pi, rep_pi = roblox.process_roblox_file(doc_pi.encode("utf-8"), OO(seed=1))
    _check("roblox-source-after-pi", rep_pi.scripts_obfuscated == 1 and rep_pi.ok
           and "<?somepi d?>" in out_pi)

    # --- quote-aware open-tag parsing: a `>` inside a quoted attribute value
    #     must NOT terminate the tag; both quote styles, any attribute order,
    #     and multiline open tags must work (matching what ElementTree sees). ---
    def _wrap_tag(open_tag, cdata="return 1"):
        return ('<roblox><Item class="Script"><Properties>' + open_tag +
                '<![CDATA[' + cdata + ']]></ProtectedString></Properties></Item></roblox>')
    tag_cases = {
        "tag-dq-gt-in-attr": '<ProtectedString custom="a > b" name="Source">',
        "tag-sq-gt-in-attr": "<ProtectedString custom='a > b' name='Source'>",
        "tag-name-first": '<ProtectedString name="Source" custom="x>y">',
        "tag-multiline": '<ProtectedString\n  custom="a > b"\n  name="Source"\n>',
    }
    for label, open_tag in tag_cases.items():
        doc = _wrap_tag(open_tag)
        et_n = sum(1 for e in _ET.fromstring(doc).iter()
                   if e.tag in ("ProtectedString", "string") and e.get("name") == "Source")
        scan_n = len(roblox._find_source_spans(doc))
        out_t, rep_t = roblox.process_roblox_file(doc.encode("utf-8"), OO(seed=1))
        try:
            _ET.fromstring(out_t)
            wf = True
        except Exception:
            wf = False
        _check(label, et_n == 1 and scan_n == 1 and rep_t.scripts_obfuscated == 1
               and rep_t.ok and wf)

    # --- DOCTYPE before the root: detected, obfuscated, DOCTYPE preserved,
    #     and a fake Source inside the DOCTYPE's internal subset is ignored. ---
    doctype_cases = {
        "doctype-simple": '<!DOCTYPE roblox>\n' + _wrap_tag('<ProtectedString name="Source">', "return 1"),
        "doctype-subset": '<!DOCTYPE roblox [<!ELEMENT roblox ANY>]>\n' + _wrap_tag('<ProtectedString name="Source">', "return 2"),
        "doctype-comment": '<!DOCTYPE roblox [<!-- c --> <!ELEMENT roblox ANY>]>\n' + _wrap_tag('<ProtectedString name="Source">', "return 3"),
        "doctype-quoted-gt": '<!DOCTYPE roblox SYSTEM "a>b.dtd">\n' + _wrap_tag('<ProtectedString name="Source">', "return 4"),
    }
    for label, doc in doctype_cases.items():
        _check(label + "-detect", roblox.detect_format(doc.encode("utf-8")) == "xml")
        out_d, rep_d = roblox.process_roblox_file(doc.encode("utf-8"), OO(seed=1))
        try:
            _ET.fromstring(out_d)
            wf = True
        except Exception:
            wf = False
        _check(label, rep_d.scripts_obfuscated == 1 and rep_d.ok and wf
               and "<!DOCTYPE" in out_d)
    # fake Source inside a DOCTYPE entity must not be matched; doc unchanged
    fake_dt = ('<!DOCTYPE roblox [<!ENTITY x "<ProtectedString name=\'Source\'>'
               '<![CDATA[evil]]></ProtectedString>">]>\n<roblox></roblox>')
    out_fd, rep_fd = roblox.process_roblox_file(fake_dt.encode("utf-8"), OO(seed=1))
    _check("doctype-fake-source-ignored", rep_fd.scripts_obfuscated == 0 and out_fd == fake_dt)
    # a Roblox doc WITHOUT a DOCTYPE still works
    _check("no-doctype", roblox.detect_format(
        _wrap_tag('<ProtectedString name="Source">').encode("utf-8")) == "xml")


def _phase_github(res):
    import json as _json
    import tempfile
    from utils import github_sync as gh

    def _check(label, cond):
        res.ok() if cond else res.bad(f"regression/{label}", "assertion failed")

    p = tempfile.mktemp(suffix=".json")
    open(p, "w").write(_json.dumps({"token": "ghp_" + "A" * 36,
                                    "allowed_repos": ["a/b"], "branch": "feature/new thing"}))
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    cfg = gh.load_and_validate_config(p)

    calls = []
    _real = gh._api_request
    try:
        gh._api_request = lambda url, token, method, body=None: (calls.append((url, method)) or (404, {"message": "x"}))
        out = gh.push_file(cfg, "a/b", "src/my file.lua", "print(1)", "m", dry_run=True)
    finally:
        gh._api_request = _real
    _check("github-dryrun-get-only", all(m == "GET" for _, m in calls))
    _check("github-branch-encoded", "feature/new%20thing" in calls[-1][0])
    _check("github-path-encoded", "src/my%20file.lua" in calls[-1][0])
    _check("github-path-traversal", _traversal_blocked(gh))
    _check("github-offlist-repo", _offlist_blocked(gh, cfg))


def _traversal_blocked(gh):
    for bad in ("/etc/passwd", "../x", "a/../../b", "./x", ""):
        try:
            gh.validate_target_path(bad)
            return False
        except gh.GithubConfigError:
            pass
    return True


def _offlist_blocked(gh, cfg):
    try:
        gh.validate_target_repo(cfg, "someone/else")
        return False
    except gh.GithubConfigError:
        return True


def phase_version(res):
    import io
    import contextlib
    try:
        import check_version as cv
    except Exception as e:
        res.bad("version/import", f"could not import check_version: {e}")
        return
    _real_main = cv.main

    def _quiet_main(argv):
        with contextlib.redirect_stdout(io.StringIO()):
            return _real_main(argv)
    cv.main = _quiet_main

    def check(label, cond):
        res.ok() if cond else res.bad(f"version/{label}", "assertion failed")

    for a, b, e in [("2.0.0", "2.0.0", 0), ("2.0.0", "2.1.0", -1), ("2.1.0", "2.0.0", 1),
                    ("2.10.0", "2.9.0", 1), ("v2.0", "2.0.0", 0), ("1.0", "1.0.0", 0),
                    ("3", "2.9.9", 1), ("2.0.0-beta", "2.0.0", 0)]:
        check(f"compare({a},{b})", cv.compare_versions(a, b) == e)
    check("configured-real", cv._is_configured("Aethyrion-ROBLOX/Aethyrion-Shield"))
    check("configured-placeholder", not cv._is_configured("your-username/your-repo"))
    check("url", cv.version_url("o/r", "main", "VERSION")
          == "https://raw.githubusercontent.com/o/r/main/VERSION")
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
        cv.main = _real_main


def phase_import_robustness(res):
    """main.py must import its local `utils` package even when a DIFFERENT
    `utils` is earlier on the path and the script directory isn't added
    automatically (Python's -P/safe-path mode). Reproduces the reported
    "cannot import name 'obfuscate' from 'utils' (unknown location)" and
    verifies main.py now forces its own directory onto sys.path first."""
    import subprocess
    import tempfile
    conflict = tempfile.mkdtemp()
    os.makedirs(os.path.join(conflict, "utils"), exist_ok=True)
    with open(os.path.join(conflict, "utils", "unrelated.py"), "w") as fh:
        fh.write("# a conflicting namespace 'utils' with no obfuscate\n")
    env = dict(os.environ, PYTHONPATH=conflict)
    main_py = os.path.join(ROOT, "main.py")
    try:
        r = subprocess.run([sys.executable, "-P", main_py, "--help"],
                           cwd=conflict, env=env, capture_output=True, text=True, timeout=60)
        if r.returncode == 0 and "usage:" in (r.stdout + r.stderr):
            res.ok()
        else:
            res.bad("regression/import-robustness",
                    "main.py failed to import local utils with a conflicting utils on the path: "
                    + (r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout) else "(no output)")
        # check_version.py must be equally robust AND still report the real
        # version (read from the VERSION file) rather than the 0.0.0 fallback,
        # even when the utils import is shadowed.
        cv_py = os.path.join(ROOT, "check_version.py")
        r2 = subprocess.run([sys.executable, "-P", cv_py, "your-username/your-repo"],
                            cwd=conflict, env=env, capture_output=True, text=True, timeout=60)
        try:
            with open(os.path.join(ROOT, "VERSION"), encoding="utf-8-sig") as fh:
                expected_v = fh.read().strip().splitlines()[0].strip()
        except OSError:
            expected_v = "2.0.0"
        out2 = r2.stdout + r2.stderr
        if r2.returncode == 0 and f"v{expected_v}" in out2 and "v0.0.0" not in out2:
            res.ok()
        else:
            res.bad("regression/import-robustness-checkversion",
                    f"check_version reported wrong version under shadowed utils "
                    f"(expected v{expected_v}): {out2.strip()[:120]}")
    except Exception as e:
        res.bad("regression/import-robustness", f"{type(e).__name__}: {e}")


# --------------------------------------------------------------------------
# New-feature phases (string encryption, extended numbers, profiles,
# one-line/Luau regressions, 100-seed determinism+polymorphism) and genuine
# Luau runtime equivalence.
# --------------------------------------------------------------------------

# Features/keywords not supported by Luau -> skip those samples for the real
# Luau runner (still fully covered by lupa / Lua 5.5).
_LUAU_UNSUPPORTED = ("goto", "::")


def _luau_can_run(src):
    return not any(tok in src for tok in _LUAU_UNSUPPORTED)


def phase_string_crypt(res):
    """Runtime string ENCRYPTION must reproduce every byte exactly: empty
    strings, embedded quotes/newlines, all byte values, UTF-8, and strings
    used as table keys / API names. Checked in Lua 5.5 (lupa) and, when
    available, in real Luau."""
    cases = [
        ('return ""', ),
        ('return "A".."B".."C"', ),
        ('return "Players".."|".."Workspace"', ),
        ('local t={} t["Name"]="x" return t.Name', ),          # key-as-string
        ('return ("héllo \\226\\152\\131 café")', ),           # utf-8 bytes
        ('return "tab\\tnnew\\nline"', ),                      # escapes
        ('return "quote\\"inside and \'apos\'"', ),            # quotes
        ('local s="" for i=0,255 do if i~=10 then s=s..string.char(i) end end return #s', ),
        ('return string.format("%s=%d","k",7)', ),
    ]
    for (src,) in cases:
        for variant in ("encrypt", "encrypt-split"):
            od = dict(string_mode="encrypt", split_strings=(variant == "encrypt-split"),
                      flatten=False, closures=False, junk_count=0, dead_code_count=0,
                      obfuscate_numbers=False, banner=True)
            for seed in (1, 2, 7):
                out, rep = obfuscate(src, _clone(ObfuscateOptions(seed=seed, **od)))
                if rep.strings_mode != "encrypt":
                    res.bad(f"strcrypt/{variant}/s{seed}", "mode not encrypt")
                    continue
                # plaintext of a recognizable literal must be GONE
                if 'Players' in out or 'Workspace' in out:
                    res.bad(f"strcrypt/{variant}/s{seed}", "plaintext leaked", out)
                    continue
                serr = _structural_ok(out, luau=False)
                if serr:
                    res.bad(f"strcrypt/{variant}/s{seed}", f"STRUCT {serr}", out)
                    continue
                if not _HAVE_LUPA:
                    res.skip("lupa not installed (runtime equivalence)")
                else:
                    try:
                        want = _canon(_run_lua(src))
                        got = _canon(_run_lua(out))
                    except Exception as e:
                        res.bad(f"strcrypt/{variant}/s{seed}", f"RUNTIME55 {e}", out)
                        continue
                    if got != want:
                        res.bad(f"strcrypt/{variant}/s{seed}", f"5.5 MISMATCH got={got} want={want}", out)
                        continue
                if _HAVE_LUAU:
                    try:
                        wl = _run_luau(src)
                        gl = _run_luau(out)
                    except Exception as e:
                        res.bad(f"strcrypt/{variant}/s{seed}", f"RUNTIME_LUAU {e}", out)
                        continue
                    if gl != wl:
                        res.bad(f"strcrypt/{variant}/s{seed}", f"LUAU MISMATCH got={gl!r} want={wl!r}", out)
                        continue
                    res.ok()
                else:
                    res.skip("luau runtime not available (set AETHYRION_LUAU or add luau to PATH)")


def phase_numbers_ext(res):
    """Extended number obfuscation: hex integers, colour maths and masks
    reproduce exactly; floats/scientific are left untouched (precision)."""
    cases = [
        ('return 0xFF + 0x10 - 0x1', ),
        ('local m=0xDEAD return m', ),
        ('return (0xFF*65536)+(0xA0*256)+0x20', ),             # colour int
        ('return 255 + 0x100 * 2', ),
        ('return 3.14159 + 2.5e3 - 0.0', ),                    # floats: exact, untouched
        ('return 0xFFFFFFFFFFFFFFFF', ),                       # too big: left alone
    ]
    for (src,) in cases:
        for seed in (1, 2, 3, 4, 5):
            out, _ = obfuscate(src, _clone(ObfuscateOptions(
                seed=seed, obfuscate_numbers=True, encode_strings=False,
                flatten=False, closures=False, junk_count=0, dead_code_count=0, banner=False)))
            serr = _structural_ok(out, luau=False)
            if serr:
                res.bad(f"numbers/{src[:18]}/s{seed}", f"STRUCT {serr}", out)
                continue
            if not _HAVE_LUPA:
                res.skip("lupa not installed (runtime equivalence)")
                continue
            try:
                if _canon(_run_lua(out)) != _canon(_run_lua(src)):
                    res.bad(f"numbers/{src[:18]}/s{seed}", "5.5 MISMATCH", out)
                    continue
            except Exception as e:
                res.bad(f"numbers/{src[:18]}/s{seed}", f"RUNTIME55 {e}", out)
                continue
            if _HAVE_LUAU:
                try:
                    if _run_luau(src) != _run_luau(out):
                        res.bad(f"numbers/{src[:18]}/s{seed}", "LUAU MISMATCH", out)
                        continue
                except Exception as e:
                    res.bad(f"numbers/{src[:18]}/s{seed}", f"RUNTIME_LUAU {e}", out)
                    continue
                res.ok()
            else:
                res.skip("luau runtime not available (set AETHYRION_LUAU or add luau to PATH)")


def phase_profiles(res):
    """Every named profile must (a) resolve, (b) produce structurally valid
    output, and (c) preserve behaviour. Also verifies the preset semantics
    (basic has no structural passes; strong/extreme actually encrypt)."""
    from utils import profiles as _profiles
    files = sorted(glob.glob(os.path.join(HERE, "samples", "lua", "*.lua")))[:12]
    for prof in ("basic", "standard", "strong", "extreme"):
        base = _profiles.resolve_profile(prof)
        # preset sanity
        if prof == "basic" and (base["flatten"] or base["closures"] or base["junk_count"]):
            res.bad(f"profile/{prof}", "basic should have no structural passes")
        if prof in ("strong", "extreme") and base["string_mode"] != "encrypt":
            res.bad(f"profile/{prof}", "strong/extreme must encrypt strings")
        if prof == "extreme" and not (base["split_strings"] and base["one_line"]):
            res.bad(f"profile/{prof}", "extreme must split + one-line")
        for path in files:
            src = open(path).read()
            name = os.path.splitext(os.path.basename(path))[0]
            for seed in (0, 3):
                out, _ = obfuscate(src, _clone(ObfuscateOptions(
                    seed=seed,
                    string_mode=base["string_mode"], split_strings=base["split_strings"],
                    one_line=base["one_line"], obfuscate_tables=base["obfuscate_tables"],
                    rename_table_keys=base["rename_table_keys"],
                    junk_count=base["junk_count"], dead_code_count=base["dead_code_count"],
                    flatten=base["flatten"], closures=base["closures"])))
                serr = _structural_ok(out, luau=False)
                if serr:
                    res.bad(f"profile/{prof}/{name}/s{seed}", f"STRUCT {serr}", out)
                    continue
                if not _HAVE_LUPA:
                    res.skip("lupa not installed (runtime equivalence)")
                    continue
                try:
                    if _canon(_run_lua(out)) != _canon(_run_lua(src)):
                        res.bad(f"profile/{prof}/{name}/s{seed}", "MISMATCH", out)
                        continue
                except Exception as e:
                    res.bad(f"profile/{prof}/{name}/s{seed}", f"RUNTIME {e}", out)
                    continue
                res.ok()


def phase_oneline_luau(res):
    """Regression for the two one-line minifier defects fixed this pass:
    (1) empty statement after a block opener (`then;`), (2) leading empty
    statement after the banner comment (`--[[..]];`). Luau rejects empty
    statements; Lua tolerates them. Verified structurally always, and in
    real Luau when available."""
    probes = [
        "local x = 0\nif x == 0 then x = 1 end\nreturn x",        # empty-ish blocks
        "local t = {}\nfor i=1,3 do t[i]=i end\nreturn #t",
        "local function f() end\nf()\nreturn 7",
        'local s=""\nif #s==0 then else s="x" end\nreturn s',     # empty then-branch
    ]
    for i, src in enumerate(probes):
        for od in (dict(one_line=True, string_mode="escape"),
                   dict(one_line=True, string_mode="encrypt"),
                   dict(one_line=True, string_mode="encrypt", banner=False)):
            out, _ = obfuscate(src, _clone(ObfuscateOptions(seed=1, **od)))
            # must contain no empty-statement patterns
            flat = out
            bad_pat = next((p for p in (";;", "then;", "do;", "else;", "repeat;")
                            if p in flat.replace(" ", "")), None)
            # leading ';' (ignoring the banner comment + spaces)
            body = flat.split("]]", 1)[-1] if flat.startswith("--[[") else flat
            if body.lstrip().startswith(";"):
                bad_pat = bad_pat or "leading ;"
            if bad_pat:
                res.bad(f"oneline/{i}", f"empty-statement {bad_pat!r}", out)
                continue
            if _HAVE_LUAU:
                try:
                    if _run_luau(src) != _run_luau(out):
                        res.bad(f"oneline/{i}", "LUAU MISMATCH", out)
                        continue
                except Exception as e:
                    res.bad(f"oneline/{i}", f"LUAU {e}", out)
                    continue
                res.ok()
            else:
                res.skip("luau runtime not available (set AETHYRION_LUAU or add luau to PATH)")


def phase_seed_matrix(res):
    """Section 12: >=100 seeds on the core pipeline. For each seed the
    output must (a) run equivalently and (b) be deterministic (same seed =>
    identical bytes). Across seeds the outputs must differ (polymorphism)."""
    src = open(os.path.join(HERE, "samples", "lua", "09_roblox_shape.lua")).read()
    N = 120
    distinct = set()
    want = _canon(_run_lua(src)) if _HAVE_LUPA else None
    for seed in range(N):
        o1, _ = obfuscate(src, _clone(ObfuscateOptions(seed=seed, string_mode="encrypt")))
        o2, _ = obfuscate(src, _clone(ObfuscateOptions(seed=seed, string_mode="encrypt")))
        if o1 != o2:
            res.bad(f"seedmatrix/s{seed}", "non-deterministic for same seed")
            continue
        distinct.add(o1)
        if not _HAVE_LUPA:
            res.skip("lupa not installed (runtime equivalence)")
            continue
        try:
            if _canon(_run_lua(o1)) != want:
                res.bad(f"seedmatrix/s{seed}", "MISMATCH", o1)
                continue
        except Exception as e:
            res.bad(f"seedmatrix/s{seed}", f"RUNTIME {e}", o1)
            continue
        res.ok()
    # polymorphism: expect the vast majority of seeds to yield unique output
    if len(distinct) < int(N * 0.9):
        res.bad("seedmatrix/polymorphism",
                f"only {len(distinct)}/{N} distinct outputs across seeds")
    else:
        res.ok()


def phase_luau_equiv(res):
    """Genuine Luau runtime equivalence: run the ORIGINAL and the obfuscated
    output in a real Luau VM and compare, across a curated option matrix.
    SKIPPED (never passed) if no luau binary is reachable."""
    if not _HAVE_LUAU:
        res.skip("luau runtime not available (set AETHYRION_LUAU or add luau to PATH)")
        return
    variants = [
        ("default", dict()),
        ("basic", dict(obfuscate_tables=False, junk_count=0, dead_code_count=0,
                       flatten=False, closures=False)),
        ("strong", dict(string_mode="encrypt", junk_count=6, dead_code_count=3)),
        ("extreme", dict(string_mode="encrypt", split_strings=True, one_line=True,
                         junk_count=8, dead_code_count=3)),
    ]
    lua_files = sorted(glob.glob(os.path.join(HERE, "samples", "lua", "*.lua")))
    luau_files = sorted(glob.glob(os.path.join(HERE, "samples", "luau", "*.luau")))
    for path, is_luau in ([(p, False) for p in lua_files]
                          + [(p, True) for p in luau_files]):
        src = open(path).read()
        name = os.path.splitext(os.path.basename(path))[0]
        if not _luau_can_run(src):
            res.skip("luau: sample uses goto/label (unsupported in Luau)")
            continue
        try:
            want = _run_luau(src)
        except Exception as e:
            # Original itself won't run under Luau (some lua-only idiom) --
            # not an obfuscator failure; skip honestly.
            res.skip(f"luau: baseline unrunnable ({name})")
            continue
        for vname, od in variants:
            out, _ = obfuscate(src, _clone(ObfuscateOptions(seed=1, luau=is_luau, **od)))
            try:
                got = _run_luau(out, luau_syntax=is_luau)
            except Exception as e:
                res.bad(f"luau/{name}/{vname}", f"LUAU {e}", out)
                continue
            if got != want:
                res.bad(f"luau/{name}/{vname}", f"MISMATCH got={got!r} want={want!r}", out)
                continue
            res.ok()


def phase_decoder_option_removed(res):
    """Regression for finding #1: the dead `obfuscate_decoder` constructor
    param was removed. Constructing with it must now fail, and normal
    construction + encryption must still work."""
    import random as _r
    from utils.string_crypt import StringCrypt
    from utils.namegen import NameGenerator
    ng = NameGenerator(_r.Random(1))
    try:
        StringCrypt(_r.Random(1), ng, obfuscate_decoder=True)
        res.bad("decoder-opt/removed", "obfuscate_decoder is still accepted")
    except TypeError:
        res.ok()
    try:
        sc = StringCrypt(_r.Random(1), NameGenerator(_r.Random(1)), allow_split=True)
        sc.encode_ref(b"hello")
        if sc.preamble():
            res.ok()
        else:
            res.bad("decoder-opt/normal", "no preamble emitted")
    except Exception as e:
        res.bad("decoder-opt/normal", f"{type(e).__name__}: {e}")


def phase_watermark(res):
    """Regression for finding #2: --watermark embeds a PLAIN readable
    comment (NOT encrypted), is injection-safe, deterministic in the seed,
    off by default, and behaviour-preserving."""
    src = 'return "Players".."!"'
    o, rep = obfuscate(src, _clone(ObfuscateOptions(
        seed=5, watermark="Acme ]]Game", string_mode="encrypt")))
    # (a) the watermark text is present as readable plaintext (NOT encrypted)
    if "wm:Acme Game" in o and rep.watermark_embedded:
        res.ok()
    else:
        res.bad("wm/readable", "watermark not present as a readable comment", o)
    # (b) injection-safe: the user's literal ']]' was stripped
    if "]]Game" in o:
        res.bad("wm/inject", "user ']]' not stripped from watermark", o)
    else:
        res.ok()
    # (c) a build fingerprint is present and deterministic in the seed
    o2, _ = obfuscate(src, _clone(ObfuscateOptions(
        seed=5, watermark="Acme ]]Game", string_mode="encrypt")))
    if "build:" in o and o == o2:
        res.ok()
    else:
        res.bad("wm/determinism", "fingerprint missing or non-deterministic")
    # (d) OFF by default -- no marker when not requested
    o3, r3 = obfuscate(src, _clone(ObfuscateOptions(seed=5)))
    if (not r3.watermark_embedded) and "build:" not in o3 and "wm:" not in o3:
        res.ok()
    else:
        res.bad("wm/default", "watermark present when not requested", o3)
    # (e) behaviour-preserving (runtime: Lua 5.5, and Luau if available)
    if not _HAVE_LUPA:
        res.skip("lupa not installed (runtime equivalence)")
    elif _canon(_run_lua(o)) == _canon(_run_lua(src)):
        res.ok()
    else:
        res.bad("wm/runtime55", "watermarked output changed behaviour", o)
    if _HAVE_LUAU:
        try:
            if _run_luau(o) == _run_luau(src):
                res.ok()
            else:
                res.bad("wm/runtimeluau", "MISMATCH", o)
        except Exception as e:
            res.bad("wm/runtimeluau", f"LUAU {e}", o)
    else:
        res.skip("luau runtime not available (set AETHYRION_LUAU or add luau to PATH)")


def phase_crypt_arith_path(res):
    """Regression for finding #3: prove the decoder's pure-arithmetic XOR
    fallback (the path taken when `bit32` is absent) round-trips exactly,
    by executing generated output under Lua 5.1 -- which, unlike 5.2/Luau,
    has no bit32 at all. Complements phase_string_crypt (5.5 + Luau)."""
    import importlib, random as _r
    try:
        l51 = importlib.import_module("lupa.lua51")
    except Exception:
        res.skip("lupa lua51 variant unavailable (arithmetic-path check)")
        return
    from utils.string_crypt import StringCrypt
    from utils.namegen import NameGenerator

    def ck(b):
        n = 0
        for i, c in enumerate(b):
            n = (n + c * (i + 1)) % 2147483647
        return f"{len(b)}:{n}"

    cases = [b"", b"Players", bytes(range(256)), "café ☃".encode(), b'"q\'\n\\\x00]]']
    expected = [ck(c) for c in cases]
    for seed in (1, 2, 3):
        rng = _r.Random(seed)
        sc = StringCrypt(rng, NameGenerator(rng), allow_split=True)
        refs = [sc.encode_ref(c) for c in cases]
        prog = (sc.preamble()
                + "\nlocal function ck(s) local n=0 for i=1,#s do "
                  "n=(n+string.byte(s,i)*i)%2147483647 end return #s..':'..n end\n_R={}\n")
        for k, r in enumerate(refs):
            prog += f"_R[{k+1}]=ck({r})\n"
        try:
            rt = l51.LuaRuntime(unpack_returned_tuples=True)
            rt.execute(prog)
            got = [str(rt.eval(f"_R[{k+1}]")) for k in range(len(cases))]
        except Exception as e:
            res.bad(f"crypt-arith/lua51/s{seed}", f"EXEC {e}")
            continue
        if got == expected:
            res.ok()
        else:
            diff = next(((e, g) for e, g in zip(expected, got) if e != g), None)
            res.bad(f"crypt-arith/lua51/s{seed}", f"arith-path mismatch {diff}")


def main():
    res = Results()
    print("=" * 70)
    if _HAVE_LUPA:
        print(f"Aethyrion Shield test suite -- runtime VM: lupa / {_LUA_VERSION}")
    else:
        print("Aethyrion Shield test suite -- runtime VM: NOT AVAILABLE")
        print("!! `lupa` is not installed, so RUNTIME-EQUIVALENCE checks are")
        print("!! SKIPPED (counted as skipped, NOT as passed). Install it with")
        print("!! `pip install lupa` to actually prove the obfuscator preserves")
        print("!! behaviour. Structural + regression checks still run below.")
    if _HAVE_LUAU:
        print(f"Luau runtime: {_LUAU}  (genuine Luau equivalence ENABLED)")
    else:
        print("Luau runtime: NOT FOUND -- Luau-specific checks are SKIPPED "
              "(counted as skipped, NOT passed).")
        print("   Point the suite at one via AETHYRION_LUAU=/path/to/luau or `luau` on PATH.")
    print("=" * 70)

    phase_samples(res)
    phase_regressions(res)
    phase_version(res)
    phase_import_robustness(res)
    phase_string_crypt(res)
    phase_numbers_ext(res)
    phase_profiles(res)
    phase_oneline_luau(res)
    phase_seed_matrix(res)
    phase_decoder_option_removed(res)
    phase_watermark(res)
    phase_crypt_arith_path(res)
    phase_luau_equiv(res)

    print(f"  passed:  {res.passed}")
    print(f"  failed:  {res.failed}")
    print(f"  skipped: {res.skipped}")
    for reason, n in res.skip_reasons.items():
        print(f"             - {n} x {reason}")
    if res.fails:
        print("-" * 70)
        shown = 0
        for where, msg, extra in res.fails:
            print(f"  FAIL  {where}\n        {msg}")
            if extra and shown < 8:
                print(f"        out: {extra.split(chr(10), 1)[-1][:220]}")
                shown += 1
        print("=" * 70)
        print("RESULT: FAIL")
        return 1
    print("=" * 70)
    if res.skipped and not _HAVE_LUPA:
        print("RESULT: PASS (structural+regression) -- runtime equivalence SKIPPED (install lupa)")
    else:
        print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
