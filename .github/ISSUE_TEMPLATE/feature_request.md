---
name: Feature request
about: Suggest a new transform, option, or improvement
title: "[Feature] "
labels: enhancement
assignees: ''

---

<!--
Thanks for the idea! A quick heads-up on what Aethyrion Shield can and can't
be, so the request lands well:

  * Every transform must be BEHAVIOUR-PRESERVING — obfuscated code has to run
    identically to the input.
  * Output must run in Roblox Luau (and ideally stock Lua) with NO runtime
    dependency on Python, DLLs, native modules, or a server.
  * New features are opt-in / toggleable, with sensible defaults.

Obfuscation is not encryption, so "make the output impossible to reverse" isn't
a feature we can build — anything that must stay secret belongs on the server.
Ideas that push in that direction are welcome, just know that's the ceiling.
-->

**What's the problem or use case?**
What are you trying to achieve, or what's frustrating today? (e.g. "strings used
as RemoteEvent names are easy to spot in the output".)

**Describe the feature you'd like**
A clear description of the new transform, option, profile, or behaviour.

**What kind of feature is it?**
- [ ] A new obfuscation transform / technique
- [ ] A new CLI option or protection-profile tweak
- [ ] Roblox / Luau support (file formats, syntax, APIs)
- [ ] Launcher (`starter.bat`) or config quality-of-life
- [ ] Docs / tests / tooling
- [ ] Other: ____

**Example (optional but helpful)**
Show roughly what the input and the desired output would look like:

```lua
-- input
-- -> desired output / effect
```

**Describe alternatives you've considered**
Other ways to solve the same problem, or existing options/profiles you've tried.

**Compatibility check** (your best guess — we'll verify)
- [ ] I believe this can be done while preserving runtime behaviour
- [ ] I believe this works in Roblox Luau with no extra runtime dependency
- [ ] Not sure — would like input on feasibility

**Additional context**
Anything else — links, prior art in other obfuscators, how important this is to
your workflow, etc.
