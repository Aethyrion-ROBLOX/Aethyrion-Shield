<h1 align="center">Aethyrion Shield</h1>

<p align="center">
  <b>A fast, ready-to-use Lua / Luau (Roblox) code protector.</b><br>
  Aethyrion Shield compiles your game scripts into a working-but-unreadable form —
  renaming, encrypting, scrambling and restructuring them — so your code keeps doing
  exactly what it did, while being far harder for anyone to steal, read, or reuse.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.8%2B-blue" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/dependencies-none%20(stdlib%20only)-brightgreen" alt="No dependencies">
  <img src="https://img.shields.io/badge/target-Lua%205.1%2B%20%2F%20Luau-9cf" alt="Lua 5.1+ / Luau">
  <a href="https://discord.gg/m5Tda5WSU5">
    <img src="https://img.shields.io/badge/discord-server-5865F2?logo=discord&logoColor=white" alt="Official DISCORD">
  </a>
  <a href="https://aethyrion.xyz">
    <img src="https://img.shields.io/badge/aethyrion.xyz-808080?logo=googlechrome&logoColor=white"" alt="Official Website">
</a>
</p>
---

## What it does

Takes a `.lua` / `.luau` file (or a whole Roblox XML place/model) and applies a stack
of **behaviour-preserving** transformations: renames locals/parameters/file functions,
re-encodes string literals, obfuscates numbers into equivalent arithmetic, rewrites
table/field access, injects junk and unreachable dead code, flattens function control
flow into a state machine, routes functions through a dispatch table, and minifies.

The output is proven to run identically to the original by an automated
runtime-equivalence test suite (see [Tests](#tests)).

> Targets **Lua 5.1+ and Luau**. For Roblox use `--luau` (the launcher sets it, and it's
> forced on for scripts inside Roblox files).

---

## Requirements

- **Python 3.8+.** Nothing to install — the tool uses only the Python standard library.
- `lupa` is used **only** by the optional test suite, never by the tool itself.

---

## Quick start (Windows) — `starter.bat`

Put `starter.bat` next to `main.py` and double-click it. It finds Python, loads your
saved settings, checks your GitHub repo for a newer version, shows a menu to toggle
**every** option on/off, asks for your input file (any path, drag-and-drop, or spaces),
runs `main.py` with the matching flags, and optionally pushes the result to GitHub.
Choices are saved to `aethyrion_settings.bat` for next time.

---

## Command-line usage

```bash
python main.py input.lua                       # -> ./output/input_obf.lua
python main.py input.lua -o out.lua            # choose the output path
python main.py input.luau --luau -o out.luau   # Roblox / Luau source
python main.py MyGame.rbxlx -o MyGame_obf.rbxlx # a whole Roblox place/model
```

> On Windows you may need `py main.py …` or `python main.py …`. Output defaults to
> `./output/<name>_obf.lua` when `-o` is omitted.

### Options (every transform is ON by default; switch off what you don't want)

| Option | Default | What it does |
|---|---|---|
| `input` | *(required)* | `.lua` / `.luau` file, or a Roblox `.rbxlx` / `.rbxmx` place/model. |
| `-o`, `--output PATH` | `./output/<name>_obf.lua` | Where to write the result. |
| `--profile NAME` | `standard` | Preset strength: `basic`, `standard`, `strong`, `extreme` (see [Protection profiles](#protection-profiles)). Explicit flags below override the profile. |
| `--no-rename-vars` | off | Don't rename local variables / parameters. |
| `--no-rename-functions` | off | Don't rename functions defined in this file. |
| `--no-strings` | off | Don't touch string literals at all (keep them readable). |
| `--string-mode MODE` | profile | `escape` = static `\ddd` re-encoding (no decoder); `encrypt` = **real runtime decryption** (XOR/additive, per-string keys, pooled, lazy) so plaintext never appears in the output. `strong`/`extreme` use `encrypt`. |
| `--split-strings` | off | With `encrypt`, split some strings into runtime-concatenated encrypted chunks (implied by `extreme`). |
| `--no-numbers` | off | Don't obfuscate numeric literals. |
| `--no-tables` | off | Don't rewrite table/field access. |
| `--rename-keys` | off *(opt-in)* | Also rename table keys it can prove are safe (never Instance properties). |
| `--junk N` | `4` | Junk statements inserted per block (`0` disables). |
| `--dead-code N` | `2` | Dead-code blocks injected per block (`0` disables). |
| `--no-flatten` | off | Don't flatten control flow into a state machine. |
| `--no-closures` | off | Don't route file-level functions through a dispatch table. |
| `--no-minify` | off | Keep line breaks and re-indent by nesting (readable, not compact). |
| `--no-banner` | off | Don't add the protection banner comment. |
| `--watermark TEXT` | off | Embed a benign build fingerprint + custom watermark as a comment (no network, no runtime effect, no tamper traps). |
| `--one-line` | off | Flatten the whole output to one physical line (implies string encryption). |
| `--luau` | off | Parse Luau syntax (`+=`/`continue`, string interpolation, type annotations, `::` casts, if-expressions). Types are stripped; interpolation & if-expressions are rewritten to plain Lua. |
| `--seed N` | random | Fix the RNG seed for reproducible output. |
| `--quiet` | off | Suppress the stage-by-stage report. |
| `--github OWNER/REPO` | — | Push the result to this repo (needs `--file`). |
| `--file PATH` | — | Destination path **inside** the repo (relative, no `..`). |
| `--github-config PATH` | `github_config.json` | Path to the GitHub config JSON. |
| `--github-message MSG` | auto | Commit message. |
| `--github-dry-run` | off | Validate & report what would happen, without pushing. |

**Exit codes:** `0` success · `1` aborted (bad input, config, or push error) · `2` a
Roblox run finished but one or more embedded scripts could not be obfuscated (the
affected scripts are written **unchanged** and listed as `[FAILED]`).

---

## Protection profiles

Pick a strength with `--profile` instead of juggling flags. Any explicit flag
overrides the profile's choice for that one setting.

| Profile | Strings | Structure (flatten/closures/junk/dead) | Notes |
|---|---|---|---|
| `basic` | static escape | none | Rename + encode + numbers only. Smallest, fastest, lowest runtime overhead. A deterrent, not a wall. |
| `standard` *(default)* | static escape | full | The long-standing defaults: tables, junk (4), dead code (2), flattening, closures. |
| `strong` | **runtime encryption** | full, heavier (junk 6 / dead 3) | Strings no longer appear in the file; decoded lazily at runtime (pure Lua / Luau). |
| `extreme` | **runtime encryption + splitting** | heaviest (junk 10 / dead 4), one-line | Biggest and slowest to load. Deliberately **not** the default. |

```bash
python main.py game.luau --luau --profile strong      # real string encryption
python main.py game.luau --luau --profile extreme      # maximum, one-line
python main.py game.luau --luau --profile strong --no-flatten   # profile + override
```

**Encoding vs encryption.** `escape` mode (used by `basic`/`standard`) only
rewrites strings as `\ddd` byte escapes — no decoder, and anyone can read a
byte back by hand; it just removes readable text. `encrypt` mode
(`strong`/`extreme`, or `--string-mode encrypt`) is real runtime decryption:
the plaintext is gone from the file and reconstructed at runtime by an
injected pure-Lua decoder (XOR/additive, per-string random keys, pooled,
decoded lazily and cached). Neither is a substitute for server-side secrecy —
see [Notes & limitations](#notes--limitations).

---

## Roblox place / model files

Point `main.py` at a Roblox **XML** file (`.rbxlx` / `.rbxmx`) and it obfuscates every
embedded Script / LocalScript / ModuleScript in place, leaving everything else —
declaration, comments, processing instructions, namespaces, a UTF-8 BOM, attribute
order and formatting — intact. Luau mode is forced on for embedded scripts. Binary
`.rbxl` / `.rbxm` are detected and refused with instructions to re-save as XML. If any
embedded script fails to obfuscate, it is left unchanged, reported, and the tool exits
non-zero — a partial result is never reported as a clean success.

---

## GitHub auto-push *(optional)*

Copy `github_config.example.json` to `github_config.json`, add a real personal access
token and an `allowed_repos` list, `chmod 600 github_config.json`, then run with
`--github OWNER/REPO --file path/in/repo.lua` (the repo must be in `allowed_repos`).
The token never goes on the command line and is never printed or logged.

> **Never commit `github_config.json`** — it holds a real token. The included
> `.gitignore` already excludes it.

---

## Update check

The version lives in one file: **`VERSION`** (plain text) — the banner, the launcher,
and the update check all read it, so bump that one file to cut a release. On launch,
`starter.bat` fetches the `VERSION` file from your public repo (read-only, public, no
token) and compares. It never blocks: offline / not set up / GitHub down all just print
a note and continue. Configure via launcher menu options 19/20 or in
`aethyrion_settings.bat` (`UPDATE_CHECK`, `UPDATE_REPO`, `UPDATE_BRANCH`,
`UPDATE_VERSION_PATH`). Check from the CLI with
`python check_version.py OWNER/REPO main VERSION`.

---

## Tests

```bash
python tests/run_tests.py          # full suite
python tests/run_tests.py -q       # summary only
```

The suite obfuscates a corpus of game-shaped scripts under a wide matrix of option
combinations and seeds, then runs **both** the original and the obfuscated version in a
real Lua VM and compares results — plus targeted regression tests and the Roblox/GitHub
pipelines. Runtime-equivalence checks need `pip install lupa`; if it isn't installed
they are reported as **skipped** (never as passed), and the structural + regression
checks still run.

---

## Notes & limitations

- Obfuscation protects against casual reading and copying; it is **not** encryption.
  Any client-side code can, with enough effort, still be reverse engineered.
- **String encryption hides strings from a static read, not from a determined
  attacker.** The per-string key ships in the output right next to its
  ciphertext and the decoder is plain Lua — it has to be, since the script must
  decode itself at runtime with no server. Anything that must stay *secret*
  (real keys, tokens, server logic) belongs on the server, not in client code.
- The `--watermark` text is a **plain, readable comment** for build
  identification. It is not encrypted or hidden.
- Don't rely on renaming for names that must stay externally reachable (a
  `ModuleScript`'s returned table keys are preserved; names reached via
  `getfenv`/`_G`/strings are not something any renamer can track).
- The Windows `starter.bat` is audited by inspection; it is not executed by the
  automated test suite (which is cross-platform Python).

---

## Intentionally unimplemented / out of scope

These are deliberate decisions, documented so nothing is implied that isn't
there. None is a bug; each is a scope/risk choice.

- **Numeric constant pooling** — *evaluated, feasible, not shipped.* Storing a
  number's verbatim literal in a pool table and referencing it by index is
  value-, precision- and subtype-exact (verified across Lua 5.1/5.3/5.5 and
  Luau). It is deferred because it only relocates constants rather than hiding
  them, and would add a second preamble-injecting pass to the verified set for
  little protection gain.
- **Decoder-body scrambling** — the string decoder's *names* are randomised, but
  its body is not itself control-flow-obfuscated. (The unused `obfuscate_decoder`
  flag was removed rather than left as a false promise.)
- **Full function virtualization** — not implemented. `--no-closures`' dispatch
  table is a partial, safe form of function indirection; compiling bodies to a
  custom bytecode VM is out of scope (large, high runtime cost, high risk).
- **Rich opaque predicates** — the dead-code pass uses simple constant always-
  false guards (a basic opaque-predicate form); input-dependent-looking but
  provably-constant predicates are not implemented.
- **AST/IR pipeline** — the obfuscator is token-based by design; a full
  AST/IR rewrite is deliberately not attempted (it would risk the whole
  verified transform set for no behavioural gain).
- **Destructive anti-tamper / integrity traps** — not implemented. Only the
  benign, readable watermark/fingerprint is provided; nothing self-modifies,
  phones home, or breaks execution on "tamper".

## Runtime vs structural testing, and Luau

The suite distinguishes two kinds of check and labels them in its output:
**runtime** checks actually execute the original and obfuscated code in a VM and
compare results; **structural** checks statically validate the output when no VM
is available. Lua 5.5 runs via `lupa`. **Luau compatibility is only reported as
verified when an actual Luau runtime executed the generated scripts** — point
the suite at one with `AETHYRION_LUAU=/path/to/luau` or `luau` on `PATH`. With
no Luau binary, Luau checks are reported **skipped, never passed**.
