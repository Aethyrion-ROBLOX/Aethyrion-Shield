---
name: Bug report
about: Report incorrect obfuscation, a crash, or broken output
title: "[Bug] "
labels: bug
assignees: ''

---

<!--
Thanks for the report! Aethyrion Shield's job is to rewrite code WITHOUT
changing what it does, so the single most useful thing you can give us is a
small input that reproduces the problem. A minimal snippet usually becomes the
regression test for the fix.

Please do NOT paste an entire game here. Trim it to the smallest script that
still shows the bug.

Security issue (token leak, etc.)? Do not file it here — see SECURITY.md.
-->

**Describe the bug**
A clear, concise description of what's wrong (wrong output, a crash, a file that
won't load in Studio, etc.).

**Minimal input**
The smallest `.lua` / `.luau` / `.rbxlx` snippet that reproduces it:

```lua
-- paste the minimal input here
```

**Command / options used**
The exact command, including profile, flags and seed (a fixed `--seed` makes it
reproducible for us):

```bash
python main.py input.lua --luau --profile strong --seed 123
```

**Expected behavior**
What the code should do.

**Actual behavior**
What actually happens — wrong result, error, or a script that errors/behaves
differently after obfuscation.

**Where it happens (which runtime)**
- [ ] Roblox Studio / Luau
- [ ] Lua 5.x standalone (which version? ____)
- [ ] The tool itself crashes during obfuscation (Python error)

**Error output / traceback**
If there's a Python traceback or a Luau/Lua runtime error, paste it verbatim:

```
-- paste error output here
```

**Does it still happen if you simplify?** (optional, but speeds up triage)
- [ ] Reproduces with `--profile basic`
- [ ] Reproduces with structural passes off (`--no-flatten --no-closures --junk 0 --dead-code 0`)
- [ ] Reproduces with string encryption off (`--string-mode escape`)
- [ ] Only happens with a specific option: ____

**Environment**
- Aethyrion Shield version: <!-- the VERSION file / launcher banner, e.g. 2.1.1 -->
- Python version: <!-- python --version -->
- OS: <!-- e.g. Windows 11, macOS 14, Ubuntu 24.04 -->
- Running via: <!-- starter.bat / direct `python main.py` / other -->

**Additional context**
Anything else — screenshots of the Studio error, when it started, a link to a
larger repro, etc.
