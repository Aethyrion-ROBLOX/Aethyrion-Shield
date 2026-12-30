# Security Policy

## Supported Versions

Aethyrion Shield follows the latest release. Security fixes land on the current
minor line only — please upgrade before reporting an issue, as it may already be
fixed. The version lives in the `VERSION` file, and the launcher checks GitHub
for newer releases on startup.

| Version | Supported          |
| ------- | ------------------ |
| 2.1.1   | :white_check_mark: |

The current release is **2.1.1**.

## Reporting a Vulnerability

**Please do not open a public issue for a security problem.** Public issues are
visible to everyone and can expose users before a fix is out.

Instead, report it privately:

1. **Preferred:** use GitHub's private reporting — go to the repo's
   **Security** tab → **Report a vulnerability** (GitHub Security Advisories).
   This opens a private thread with the maintainers.
2. **Alternative:** reach a maintainer privately on the
   [Discord](https://discord.gg/m5Tda5WSU5) and ask for a private channel to
   share details — don't post the details in a public channel.

Please include:

- A clear description of the issue and its impact.
- Steps to reproduce (a minimal input file, the exact command/flags, and the
  version — `VERSION` or the launcher banner).
- Any proof-of-concept, logs, or stack traces.

### What to expect

This is a free, community-maintained project, so responses are best-effort:

- **Acknowledgement:** within about 5 days.
- **Assessment:** we'll confirm whether it's in scope and reproduce it, and keep
  you updated roughly weekly while it's open.
- **If accepted:** we'll work on a fix, release it on the current line, and
  credit you in the release notes / advisory unless you'd rather stay anonymous.
- **If declined:** we'll explain why (for example, if it falls under the
  out-of-scope items below) and close the report.

Please give us a reasonable chance to ship a fix before disclosing publicly.

## Scope

Aethyrion Shield is a local, offline command-line tool with **no runtime
dependencies and no telemetry**. The security-relevant surface is small, so it
helps to know what counts.

**In scope** (please report):

- Anything in the optional **GitHub auto-push** path (`utils/github_sync.py`):
  the personal access token being printed, logged, leaked, or sent anywhere
  unexpected; the `allowed_repos` allow-list being bypassed; path traversal via
  the in-repo `--file` destination (`..`, absolute paths, etc.).
- **Path traversal or unexpected file writes** anywhere the tool chooses an
  output path (including Roblox `.rbxlx`/`.rbxmx` handling).
- Processing a **crafted input file** causing anything worse than a clean error
  — e.g. a crash that escapes as something exploitable, or any code execution
  (the tool parses text and must never `eval`/execute input).
- A **real secret committed to this repository** (e.g. an exposed token in
  history). Report it privately and we'll rotate/scrub it.

**Out of scope** (these are expected behaviour, not vulnerabilities):

- **"I deobfuscated / reversed the output."** Obfuscation is not encryption. By
  design the output must decode itself at runtime with no server, so string
  keys and the decoder ship inside the script. That it can be reversed with
  effort is a known, documented limitation, not a bug. Anything that must stay
  *secret* belongs on the server, not in client code.
- The obfuscation being "not strong enough," or a request to make it
  unbreakable.
- Generated code behaving differently from the input — that's a **correctness**
  bug, not a security one. Please file it as a normal issue (see
  `CONTRIBUTING.md`) with a minimal repro.
- Issues in Roblox, Luau, Python, or other third-party software themselves.

## A note on the GitHub token

If you use the auto-push feature, your token lives in `github_config.json` —
which is git-ignored and **must never be committed**. If you ever expose a real
token (in a commit, a log, a screenshot, or a bug report), **rotate it
immediately** on GitHub; removing it from a later commit is not enough, because
the old value remains in history. The tool keeps `GITHUB_PUSH=OFF` and
`GITHUB_DRYRUN=ON` by default specifically to avoid accidental pushes.
