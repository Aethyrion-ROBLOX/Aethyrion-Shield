# Contributing to Aethyrion Shield

Thanks for taking the time to contribute! Aethyrion Shield is a Lua / Luau
(Roblox) source-code protector. Because its entire job is to rewrite other
people's game code **without changing what that code does**, correctness is not
negotiable here — a subtly wrong transform can silently break someone's game.
This guide explains the rules that keep that from happening.

If anything here is unclear, open an issue or ask on the
[Discord](https://discord.gg/n8Hg9rnjAQ) before sinking time into a PR.

---

## Table of contents

- [Ground rules](#ground-rules)
- [Getting set up](#getting-set-up)
- [Running the tests](#running-the-tests)
- [The non-negotiable testing rules](#the-non-negotiable-testing-rules)
- [Making a change](#making-a-change)
- [Project layout](#project-layout)
- [Coding style](#coding-style)
- [Security & secrets](#security--secrets)
- [Opening a pull request](#opening-a-pull-request)
- [Reporting bugs](#reporting-bugs)

---

## Ground rules

1. **Behaviour preservation is the whole point.** Any transform you add or
   change must produce output that runs *identically* to the input. "It looks
   right" is not evidence — a runtime test is.
2. **Roblox Luau compatibility is mandatory.** The output must run in Roblox
   Studio / standard Luau. Never emit executor-specific functions, and never
   require Python, DLLs, native modules, or a server at runtime. Python is
   allowed *at compile time only*.
3. **Don't break what works.** Don't rewrite, remove, weaken, or skip existing
   transforms or tests to make a change pass. If something genuinely needs to
   change, say so explicitly in the PR and explain why.
4. **Be honest about test results.** See
   [the testing rules](#the-non-negotiable-testing-rules) — they are the heart
   of this project.

---

## Getting set up

You need **Python 3.8+**. The tool itself has **no dependencies** (standard
library only). You only need extras to run the test suite:

```bash
git clone https://github.com/Aethyrion-ROBLOX/Aethyrion-Shield
cd Aethyrion-Shield

# Optional, for runtime-equivalence tests on Lua 5.5:
pip install lupa
```

### Optional but strongly encouraged: a real Luau runtime

The suite can run generated scripts in an **actual Luau runtime** to prove
Luau compatibility for real (not just on a Lua VM). Grab the `luau` CLI from
the [luau-lang releases](https://github.com/luau-lang/luau/releases) and either
put it on your `PATH` or point the suite at it:

```bash
export AETHYRION_LUAU=/path/to/luau
```

If no Luau binary is found, the Luau-specific checks are reported as
**skipped — never as passed** (see below).

---

## Running the tests

```bash
python -m compileall -q .      # must be clean (no syntax errors)
python tests/run_tests.py      # the full suite
python tests/run_tests.py -q   # summary only
```

The runner distinguishes two kinds of check, and so should you when you talk
about results:

- **Runtime tests** actually *execute* the original and the obfuscated code in
  a VM (Lua 5.5 via `lupa`, and real Luau when available) and compare results.
  This is the only thing that proves behaviour was preserved.
- **Structural tests** statically validate the generated output when no VM is
  available. Useful, but they do **not** prove runtime equivalence.

---

## The non-negotiable testing rules

These exist because it is very easy to *think* a transform is safe and be
wrong. Every one of these has caught a real bug in this project.

1. **Run the whole suite before and after your change.** Not just the test for
   the thing you touched.
2. **Every bug you fix gets a regression test** that fails before your fix and
   passes after. Every feature you add gets tests (syntax + runtime + a spread
   of seeds).
3. **Never count a skipped test as passed.** If a runtime (e.g. `lupa` or Luau)
   isn't installed, those tests are *skipped*, and skipped ≠ passed. Say
   "skipped", report the count honestly, and don't paper over it.
4. **Never claim Luau compatibility unless an actual Luau runtime executed the
   generated script.** Lua 5.5 passing is *not* proof of Luau behaviour — the
   two differ (e.g. Luau has no empty statements, no `~` bitwise operator, no
   `goto`, and sandboxes `os`/globals as read-only). If you didn't run it in
   Luau, say so.
5. **Never weaken, delete, or `skip` an existing test to get green.** If a test
   is genuinely wrong, fix the test *and* explain why in the PR.
6. **Fix the underlying problem, not the one example.** Prefer correct parsing
   / tokenisation over a regex patch that only covers the case in the bug
   report. If you find yourself adding a special-case exception, step back.
7. **Determinism & polymorphism:** the same input + config + `--seed` must
   produce byte-identical output; different seeds should differ without
   changing behaviour. If your change affects output generation, keep both true
   (the suite checks this across many seeds).

---

## Making a change

A good workflow:

1. Open an issue first for anything non-trivial, so we can agree on the
   approach before you write code.
2. Add or change the transform in the relevant `utils/` module.
3. **Add tests** (`tests/run_tests.py`, with samples under `tests/samples/`).
   Reproduce the bug or exercise the feature across several seeds, and add a
   runtime-equivalence check if a VM is available.
4. Run `python -m compileall -q .` and the full suite — in **both**
   configurations if you can (with and without a Luau binary present).
5. Update docs: `README.md` for user-facing options/behaviour, `CHANGES.md`
   for what changed. If a feature is only partially done, say so — don't
   advertise something that isn't implemented or tested.
6. Keep the diff focused. One logical change per PR.

---

## Project layout

```
main.py                 CLI entry point (argparse) + file I/O
check_version.py        Update checker (reads the VERSION file)
VERSION                 Single source of truth for the version string
starter.bat             Windows launcher / settings menu
utils/
  lexer.py              Tokeniser (Lua + Luau lexical forms)
  renamer.py            Scope-aware identifier renaming
  strings.py            Static string re-encoding ("escape" mode)
  string_crypt.py       Runtime string encryption ("encrypt" mode)
  mathematics.py        Number obfuscation
  control_flow.py       Control-flow flattening
  closures.py           Function dispatch-table indirection
  tables.py             Table / field-access rewriting
  junk.py, dead_code.py Junk + dead-code injection
  luau_syntax.py        Luau desugaring (type strip, interpolation, if-exprs)
  minify.py             Whitespace/one-line renderer
  roblox.py             .rbxlx / .rbxmx place/model handling
  profiles.py           Protection profiles (basic/standard/strong/extreme)
  pipeline.py           Orchestrates the passes; ObfuscateOptions
tests/
  run_tests.py          The suite
  samples/              Lua + Luau sample inputs
  prelude.lua           Roblox-stub environment for runtime tests
```

Every pass should have clearly defined inputs/outputs, validation, and be
individually toggleable via `ObfuscateOptions`.

---

## Coding style

- Standard-library Python only in the tool itself (no new runtime deps). Test-
  only deps are fine and must stay test-only.
- Follow the style already in the file you're editing; keep functions small and
  commented where the *why* isn't obvious.
- Comments should explain reasoning and edge cases, not restate the code.
- No machine-specific paths, absolute paths, or personal config in committed
  files.

---

## Security & secrets

- **Never commit `github_config.json`** — it holds a real personal access
  token. Only `github_config.example.json` (placeholder) belongs in the repo;
  `.gitignore` already excludes the real one. If you ever commit a real token by
  accident, **rotate it immediately** — rewriting history is not enough.
- Keep the safe GitHub defaults: `GITHUB_PUSH=OFF` and `GITHUB_DRYRUN=ON`.
- Don't add telemetry, network calls, or data collection to the tool or to
  generated output. The watermark/fingerprint feature is intentionally benign
  (a plain comment, no network, no runtime effect) — keep it that way.

---

## Opening a pull request

Please include:

- **What** changed and **why**.
- **Test results**, stated honestly: how many passed / failed / skipped, which
  runtimes you ran (Lua 5.5? real Luau? neither?), and the regression test(s)
  you added.
- Confirmation that `python -m compileall -q .` is clean and the full suite
  passes.
- Any limitation or known gap — partial work is welcome as long as it's
  labelled as partial.

Small, focused PRs get reviewed faster than large ones.

---

## Reporting bugs

Open an issue with:

- The **input** (a minimal `.lua`/`.luau` snippet that reproduces it — the
  smaller the better).
- The **command / options** you ran (profile, flags, `--seed`).
- What you **expected** vs. what **happened** (error, or wrong runtime
  behaviour), and the runtime involved (Roblox/Luau, Lua 5.x).

A snippet that reliably reproduces the problem is the single most helpful thing
you can provide — it usually becomes the regression test for the fix.

---

Thanks again for contributing. By submitting a contribution you agree to license
it under the same license as this project.
