"""
utils/profiles.py
===================
Named protection profiles -- presets that bundle the individual
transformation switches into four escalating strength levels, so a user
can pick one word instead of juggling a dozen flags.

    basic     Fast, light. Rename + static string re-encode + number
              obfuscation only. No structural rewriting (no flatten,
              closures, junk, dead code, table rewrite). Smallest output,
              lowest runtime overhead; a quick deterrent, not a wall.

    standard  The long-standing default. Everything basic does PLUS table
              /field rewriting, junk + dead code, control-flow flattening
              and closure indirection. Static decimal-escape strings (no
              runtime decoder).

    strong    standard PLUS real runtime string ENCRYPTION (XOR/additive
              pooled decoder, see utils/string_crypt.py) and heavier junk
              /dead-code. Strings no longer appear in the file at all.

    extreme   strong PLUS runtime string SPLITTING, single-line output,
              and the heaviest junk/dead-code. Biggest + slowest to load;
              deliberately NOT the default.

Design rules honoured here:
  * The default is `standard`, never `extreme`.
  * `standard` reproduces the historical built-in defaults EXACTLY, so
    nothing changes for anyone who never passes --profile.
  * A profile only sets a BASELINE. Explicit CLI flags layer on top and
    win (see main.py), so e.g. `--profile strong --no-flatten` works.
  * Every value here is also a field of ObfuscateOptions, so profiles
    stay in lock-step with the real option set.
"""

from typing import Dict

DEFAULT_PROFILE = "standard"

# Keys mirror the ObfuscateOptions fields the profiles are allowed to set.
_PROFILE_KEYS = (
    "rename_vars", "rename_functions", "encode_strings", "obfuscate_numbers",
    "obfuscate_tables", "rename_table_keys", "junk_count", "dead_code_count",
    "flatten", "closures", "one_line", "string_mode", "split_strings",
)

_STANDARD: Dict[str, object] = dict(
    rename_vars=True, rename_functions=True, encode_strings=True,
    obfuscate_numbers=True, obfuscate_tables=True, rename_table_keys=False,
    junk_count=4, dead_code_count=2, flatten=True, closures=True,
    one_line=False, string_mode="escape", split_strings=False,
)

_BASIC: Dict[str, object] = dict(
    _STANDARD,
    obfuscate_tables=False, junk_count=0, dead_code_count=0,
    flatten=False, closures=False,
)

_STRONG: Dict[str, object] = dict(
    _STANDARD,
    string_mode="encrypt", junk_count=6, dead_code_count=3,
)

_EXTREME: Dict[str, object] = dict(
    _STRONG,
    split_strings=True, one_line=True, junk_count=10, dead_code_count=4,
)

PROFILES: Dict[str, Dict[str, object]] = {
    "basic": _BASIC,
    "standard": _STANDARD,
    "strong": _STRONG,
    "extreme": _EXTREME,
}


def resolve_profile(name: str) -> Dict[str, object]:
    """Return a fresh copy of the named profile's option baseline.
    Raises ValueError for an unknown name (callers surface it as a CLI
    error)."""
    key = (name or DEFAULT_PROFILE).lower()
    if key not in PROFILES:
        raise ValueError(
            f"unknown profile {name!r}; choose one of: "
            + ", ".join(sorted(PROFILES))
        )
    return dict(PROFILES[key])
