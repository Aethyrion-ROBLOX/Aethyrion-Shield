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
| `--no-rename-vars` | off | Don't rename local variables / parameters. |
| `--no-rename-functions` | off | Don't rename functions defined in this file. |
| `--no-strings` | off | Don't re-encode string literals. |
| `--no-numbers` | off | Don't obfuscate numeric literals. |
| `--no-tables` | off | Don't rewrite table/field access. |
| `--rename-keys` | off *(opt-in)* | Also rename table keys it can prove are safe (never Instance properties). |
| `--junk N` | `4` | Junk statements inserted per block (`0` disables). |
| `--dead-code N` | `2` | Dead-code blocks injected per block (`0` disables). |
| `--no-flatten` | off | Don't flatten control flow into a state machine. |
| `--no-closures` | off | Don't route file-level functions through a dispatch table. |
| `--no-minify` | off | Keep line breaks and re-indent by nesting (readable, not compact). |
| `--no-banner` | off | Don't add the protection banner comment. |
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
- Don't rely on renaming for names that must stay externally reachable (a
  `ModuleScript`'s returned table keys are preserved; names reached via
  `getfenv`/`_G`/strings are not something any renamer can track).
- The Windows `starter.bat` is audited by inspection; it is not executed by the
  automated test suite (which is cross-platform Python).
