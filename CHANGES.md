# Aethyrion Shield — fixes & additions

All changes preserve the existing obfuscation architecture. A new regression
suite (`tests/run_tests.py`) proves behaviour is preserved by running every
sample through many option combinations in a real Lua VM and comparing results
(3400+ checks pass; see below).

## Correctness bugs fixed (these could break a game's source)

1. **Junk / dead-code inserted after a terminal statement** (`blocks.py`)
   A filler statement could be spliced in right after a top-level `return`
   (also `break` / `continue`), which Lua forbids → `'end' expected` syntax
   error. Fixed: insertion points right after a chunk containing a depth-0
   `return`/`break`/`continue` are skipped. Handles terse one-line bodies like
   `local x = 1 return x` too.

2. **Token-gluing: a number glued to `..`** (`minify.py`)
   `5 .. x`, `0xFF .. x`, `3.5 .. x` rendered as `5..x` / `0xFF..x` / `3.5..x`,
   which Lua re-lexes as a malformed number. Fixed: `_needs_space` is now
   token-type aware (a NUMBER/RAW-number before a `.` gets a space) and the
   risky-pair table was widened to every operator the lexer can greedily glue.
   Identifiers ending in a digit (`part1.X`, `Vector3`) are unaffected.

3. **One-line (`--one-line`) block tracking** (`minify.py`)
   The single global `_pending_do` counter could be consumed by a `do` inside a
   nested function literal, desyncing frame tracking and dropping statement
   separators (merging statements). Rewritten to a per-function-frame model: a
   frame's own block stack reaching empty identifies that function's matching
   `end`, so a nested function's `do`/`end` can never consume an enclosing
   loop's pending `do`.

4. **`\u{XXXX}` unicode escapes corrupted** (`constants.py`, `luau_syntax.py`,
   `lexer.py`) — `"caf\u{e9}"` became `caf u{e9}`, and inside a backtick string
   `\u{48}` was mis-parsed as an interpolation hole `{48}`. Fixed: `\u{...}` is
   decoded to UTF-8 bytes, and a shared `skip_escape` keeps the lexer/splitter
   from mistaking the escape's `{` for a hole.

5. **Terse `... end <statement>` on one line** (`blocks.py`)
   `split_top_level_statements` only broke on newlines/`;`, so
   `if c then return 1 end return x` stayed one chunk and control-flow
   flattening then appended a state transition after the inner `return`
   (syntax error). Fixed: it now also splits after a depth-0 block `end` when a
   new statement follows — but never where `end` closes a function *value* used
   in a larger expression (`a and function() end or b`, IIFEs).

6. **`//` floor division** (`lexer.py`) — now recognised in stock-Lua mode too
   (was Luau-only), so 5.3+/Roblox-adjacent code isn't mis-lexed into `/ /`.

7. **Luau `for` loop-variable type annotations** (`luau_syntax.py`) —
   `for i: number = 1, n` / `for k: K, v: V in t` now have their annotations
   stripped (previously only `local` and function-parameter annotations were).

8. **Control-flow flattening safety** (`control_flow.py`) — refuses to flatten
   a body with duplicate hoisted names (only possible with `--no-rename-vars`),
   which would otherwise merge two shadowed locals into one binding.

9. **`tables.py` docstring** now a raw string (removes the `\d` SyntaxWarning).

## New: Roblox place/model support (`utils/roblox.py`)

- `python main.py Game.rbxlx` obfuscates **every embedded** Script /
  LocalScript / ModuleScript `Source` in a Roblox **XML** place/model
  (`.rbxlx` / `.rbxmx`), leaving all other structure byte-for-byte intact.
  Luau mode is forced on for embedded scripts.
- Binary `.rbxl` / `.rbxm` are detected and refused with instructions to
  re-save as XML (safe — the binary format isn't guessed at).

## New: regression test suite (`tests/`)

Run with `python tests/run_tests.py` (install `lupa` for the in-VM behavioural
checks; structural + regression checks run without it). Covers 19 plain-Lua and
6 Luau "game-shaped" scripts across the full option matrix, plus a targeted
regression test for every bug above and the Roblox pipeline.

## Note
`github_config.json` is intentionally **excluded** from this package (it held a
real token). Keep real tokens out of any shared archive; see `.gitignore`.

## New: GitHub version / update check

For publishing the tool publicly: on launch, `starter.bat` checks your public
GitHub repo and tells whoever's running it whether they're on the latest
version.

- **Single source of truth:** a plain-text `VERSION` file at the project root
  (now `2.0.0`). The obfuscation banner, the launcher's title/header, and the
  update check all read it — bump that one file to cut a release.
- **`check_version.py`** reads the local `VERSION` and fetches the latest from
  your repo's raw `VERSION` file
  (`https://raw.githubusercontent.com/OWNER/REPO/BRANCH/VERSION`). Read-only,
  public, **no token**. It prints one of: up to date / update available (with
  the releases link) / ahead (dev build) / not configured / couldn't reach
  GitHub — and **never blocks the launcher**: offline, repo not set up, GitHub
  down, or a missing/garbage VERSION file all just print a note and continue.
- **New settings** (in `aethyrion_settings.bat`, menu, defaults, and save):
  `UPDATE_CHECK` (on/off), `UPDATE_REPO` (owner/repo of your public repo),
  `UPDATE_BRANCH` (default `main`), `UPDATE_VERSION_PATH` (default `VERSION`).
  Menu adds **19** (toggle auto-check), **20** (set the repo), and **U** (check
  now). The version is shown in the window title and the settings header.

### To turn it on for your public repo
1. Put a `VERSION` file in the repo (it's already in this package).
2. In the launcher press **20** and enter your repo as `owner/repo` (e.g.
   `Fedxrxl/Aethyrion-Shield`), or set `UPDATE_REPO` in `aethyrion_settings.bat`.
3. Each release: bump the `VERSION` file and commit it. Older copies will see
   "UPDATE AVAILABLE" on next launch.

---

# Engineering audit — second pass

A full correctness/robustness audit driven by a real runtime-equivalence harness
(every sample obfuscated under ~25 option combinations × multiple seeds, then run in a
Lua VM and compared to the original). Bugs found, reproduced, fixed, and locked with
regression tests:

## Core transforms
1. **Renamer: `local x = <expr using x>` bound the RHS to the new name** (serious,
   default path). `local x = x + 1`, `local parent = parent or W`, `local x = x or 0`
   all read the just-declared (nil) binding instead of the outer/global one. Fixed by
   deferring each `local`'s declaration until after its initializer is renamed (new
   `_rhs_end` expression-list scanner finds where the initializer ends, since the
   renamer's token stream has no newlines).
2. **Renamer pre-scan mis-recorded the 2nd+ name of `local a, b = …` as a global**
   (and `for a, b in …`). With `--no-rename-functions` this renamed references the
   matching definition didn't rename, breaking the script. Fixed: a comma-continuation
   name no longer starts a fresh global-assignment scan.
3. **control_flow: hoisting a self-referential `local y = y + 1` (or swap
   `local a, b = b, a`) changed scoping** when `--no-rename-vars` left names colliding.
   Fixed: such a body is left unflattened (it still gets every other pass).

## Roblox XML (rewritten rewrite strategy)
4. **UTF-8 BOM** files were rejected; now detected, decoded (utf-8-sig) and preserved.
5. **Comments and processing instructions were dropped**, and namespaced root
   attributes risked `ns0:` mangling, because the doc was round-tripped through a DOM
   serializer. The rewrite is now targeted text surgery on `Source` blocks only, so the
   declaration, comments, PIs, namespaces, attribute order and formatting are preserved
   byte-for-byte.
6. **Silent partial success:** a script that failed to obfuscate was written unchanged
   with no clear signal. Now `scripts_failed` is tracked, each failure prints `[FAILED]`
   (even with `--quiet`), GitHub push is skipped, and `main.py` exits `2`.
7. CDATA `]]>` splitting retained; malformed-XML now reports an accurate error (no
   longer implies "binary"); non-UTF-8 reported clearly.

## GitHub / security
8. The `?ref=` **branch is now URL-encoded** (an unusual-but-valid branch name can't
   corrupt the request URL). A socket **timeout** is now caught and reported instead of
   crashing. (Token handling, allow-list, path-traversal and dry-run were already sound;
   the real `github_config.json` is excluded from the package.)

## Test suite
9. Runtime-equivalence checks are now **never counted as passed when skipped** (lupa
   absent) — they are reported as skipped with a reason. The structural checker's
   **false positive on `return function() … end`** is fixed (statement-only keywords
   only), and NEWLINE handling is correct (DepthTracker ignores non-structural tokens).
   The corpus gained 16 adversarial scripts (shadowing, upvalues, recursion, multiple
   returns, varargs, metatables, dynamic indexing, precedence, goto/break/continue,
   token-gluing) and regression tests for every bug above, plus the Roblox and GitHub
   pipelines. With lupa present: all checks run and pass.

## Code quality
10. Removed stale `__pycache__`/`.pyc`; removed unused imports (`Optional` in
    constants/luau_syntax, `_LONG_OPEN_RE`) and dead locals (`function_bindings`,
    `start`, a redundant `changed`); fixed the stale `--no-minify` help text; confirmed
    no circular imports; restored the `README.md` that was missing from the archive.

---

# Engineering audit — third pass (independent review findings)

Six issues reported by an independent tester, all reproduced, fixed, and covered by
new regression tests (the full suite now runs 7,858 checks in a real Lua VM, 0 failed).

1. **CRITICAL — Roblox CDATA boundaries.** The old `_SOURCE_BLOCK_RE` matched the first
   `</ProtectedString>` even when it occurred inside the Lua source (a string literal,
   a `--` comment, or a `[[ ]]` long string — all inside CDATA), producing malformed XML
   while reporting success. Replaced with `_find_source_spans()`, a scan that treats
   CDATA sections and comments as opaque at the top level AND while locating each
   element's close tag, so XML-looking text inside CDATA is never mistaken for markup.
   The rebuilt document is now re-validated with ElementTree before returning; if it is
   ever not well-formed the run aborts without writing. Covered: close tags in strings /
   comments / long strings, multiple CDATA sections, `]]>` splitting, output validity,
   and failure-never-success.
2. **HIGH — Luau if-expressions in the renamer.** `_rhs_end()` treated `if` as the end
   of an initializer, so `local x = if c then x else 0` bound the branch's `x` to the
   new local instead of the outer one (masked on the default path because `--luau`
   desugars if-expressions to a function literal before renaming; it bit when desugaring
   was skipped). `_rhs_end` now recognises if-expressions (an `if` in operand position
   starts one; `then`/`elseif`/`else` are internal separators), including nesting,
   function literals in branches, typed locals and multi-name locals.
3. **MEDIUM — Roblox format detection.** `detect_format()` rejected valid XML when a
   comment or processing instruction preceded the root (`<!-- … --> <roblox>`). It now
   skips BOM + XML prolog (whitespace, comments, PIs) before looking for `<roblox>`,
   while still rejecting binary and unrelated files.
4. **MEDIUM — single-quoted attributes.** The Source matcher now accepts both
   `name="Source"` and `name='Source'`, with any attribute ordering.
5. **LOW — packaged `.pyc` files.** The previous archive was zipped after the test run
   regenerated `__pycache__`. Caches are now purged as the final step before zipping;
   `.gitignore` already excludes them. The archive contains zero `.pyc`/`__pycache__`.
6. **LOW — safer GitHub defaults.** The distributable `aethyrion_settings.bat` and the
   launcher defaults now ship with publishing OFF and dry-run ON. An existing user's
   `aethyrion_settings.bat` still overrides these on launch, so no one's saved settings
   are changed.

---

# Engineering audit — fourth pass (independent review findings)

Three more issues from independent testing. The XML ones were fixed at the root by
separating *what the source is* (now the real XML parser) from *where to splice it*
(the scanner), and requiring the two to agree. Suite now runs 7,897 checks in a real
Lua VM, 0 failed.

1. **HIGH — multiline Luau if-expressions broke renaming** (`utils/luau_syntax.py`).
   `_prev_signals_expr_start` used a lookup that stopped at a NEWLINE, so an `if` that
   began on the line *after* `=` / `and` / `,` wasn't recognised as an if-EXPRESSION and
   wasn't desugared; the renamer then treated the bare `if` as a block and mis-tracked
   the enclosing function's `end`. Added `_prev_real_significant` (skips SPACE, NEWLINE
   and COMMENT) for expression-start detection, so if-expressions are recognised across
   line breaks and after any operator, while statement-boundary detection still treats
   newlines as boundaries. Verified for single-line, multiline, nested, named/anonymous
   functions, shadowed/outer locals, and after `=`/`and`/`,`/`return`.

2. **CRITICAL — XML comments/PIs injected into Lua source** (`utils/roblox.py`).
   `_decode_source_body` treated a `<!-- comment -->` (or PI) between CDATA sections as
   character data, so `<![CDATA[return ]]><!-- x --><![CDATA[42]]>` decoded to
   `return <!-- x -->42`. Fixed two ways: (a) the main pipeline now takes each Source
   element's text from **ElementTree** (`element.text` — correct XML character data:
   text+CDATA merged in order, comments/PIs excluded, entities unescaped) as the
   authoritative source; (b) the helper decoder was also made XML-correct (skips
   comments and PIs). Verified against comments/PIs between CDATA, multiple/empty CDATA,
   text mixed with CDATA, and XML-looking text inside Lua strings/comments/long strings.

3. **MEDIUM — scanner didn't skip processing instructions** (`utils/roblox.py`).
   `_find_source_spans` skipped CDATA and comments but not `<? ... ?>`, so a fake Source
   inside a PI was matched. Added PI skipping at the top level and inside element bodies.

4. **Root fix for the XML pipeline (the general requirement).** The parser and the
   scanner must now AGREE: the pipeline parses with ElementTree (authoritative content +
   element count) and scans for splice positions, and if the two disagree on how many
   Source elements exist, the document is returned **completely unmodified** with an
   error — a partially-rewritten document is never returned as success. The rebuilt
   document is still re-validated with ElementTree before returning. Net result: comments,
   PIs, CDATA (including multiple adjacent and empty sections), escaped entities, both
   quote styles, and any attribute order are all handled, and a fake tag inside CDATA /
   a comment / a PI is never matched.

Packaging unchanged from the third pass: caches purged last, no real token, safe GitHub
publishing defaults (`GITHUB_PUSH=OFF`, `GITHUB_DRYRUN=ON`).

---

# Engineering audit — fifth pass (independent review findings)

Three more bugs + a packaging/template issue. Suite now runs 7,927 checks in a real Lua
VM, 0 failed.

1. **CRITICAL — varargs inside desugared if-expressions** (`utils/luau_syntax.py`).
   `if c then ... else nil` desugared to a NON-variadic IIFE `(function() ... end)()`, so
   `...` landed inside a function with no varargs -> "cannot use '...' outside a vararg
   function". Fix: the desugarer now checks whether the if-expression's own expressions
   reference `...` at this function level (via `_range_has_bare_vararg`, which skips
   nested function literals so a nested function's `...` isn't miscounted); if so it emits
   a VARIADIC IIFE that forwards them -- `(function(...) ... end)(...)`. When no `...` is
   present it keeps the plain `()` form (adding `(...)` in a non-variadic scope would
   itself be an error). Multiple return values are preserved (the branch value is still
   `return`ed from the IIFE). Verified: passthrough, `select("#",...)`, parenthesised
   truncation, varargs in the condition, nested functions with their own varargs, nested
   if-expressions, else-branch varargs, and the no-vararg non-variadic case.

2. **MEDIUM — `>` inside a quoted attribute broke open-tag matching** (`utils/roblox.py`).
   `_OPEN_TAG_RE` (keyed on `[^>]`) stopped at the first `>`, so
   `<ProtectedString custom="a > b" name="Source">` was missed and valid XML rejected.
   Replaced the regex with `_match_source_open_tag`, a quote-aware tag parser that reads
   `attr="v"` / `attr='v'` pairs (any order, any whitespace/newlines, either quote style)
   and finds the tag's real `>` -- a `>` inside a quoted value never terminates it.

3. **MEDIUM — DOCTYPE declarations rejected** (`utils/roblox.py`). `detect_format` didn't
   recognise a `<!DOCTYPE ...>` before the root, and the scanner didn't skip it. Added
   `_skip_bracketed_decl` (honours quoted strings containing `>`, an internal subset
   `[ ... ]`, and comments within it) and wired it into both `detect_format` (via a new
   `_skip_prolog`) and `_find_source_spans`. DOCTYPEs are now accepted and preserved
   verbatim, a fake Source inside a DOCTYPE entity is never matched, and ElementTree's
   default parser is used unchanged (no external-entity resolution introduced).

4. **LOW — machine-specific path in the template.** `aethyrion_settings.bat` shipped with
   `LAST_INPUT_FILE=G:\Aeth\24_58_Plants.luau`; it is now blank. GitHub publishing
   defaults remain safe (`GITHUB_PUSH=OFF`, `GITHUB_DRYRUN=ON`), and a user's own saved
   settings still override the template on launch.
