"""Seeded cases and team files: loading them, with errors that name the file and the problem."""
from __future__ import annotations

import json
from pathlib import Path

from ..engine import game

CASES = Path(__file__).resolve().parents[3] / "cases"


def _p(species, ability, *moves):
    return {"species": species, "ability": ability, "moves": list(moves)}


# The built-in 4v4. Every Pokemon carries Protect, because Protect is on most doubles sets.
DEFAULT_TEAMS = [
    [_p("incineroar", "intimidate", "fakeout", "flamethrower", "nightslash", "protect"),
     _p("garchomp", "sandveil", "earthquake", "dragonclaw", "rockslide", "protect"),
     _p("venusaur", "overgrow", "gigadrain", "sludgebomb", "sleeppowder", "protect"),
     _p("rotom", "levitate", "surf", "shadowball", "willowisp", "protect")],
    [_p("gengar", "cursedbody", "shadowball", "sludgebomb", "thunderwave", "protect"),
     _p("dragonite", "innerfocus", "dragonclaw", "extremespeed", "icebeam", "protect"),
     _p("gyarados", "intimidate", "surf", "icebeam", "earthquake", "protect"),
     _p("salamence", "intimidate", "dragonclaw", "flamethrower", "earthquake", "protect")],
]


class CaseError(ValueError):
    pass


def names():
    return sorted(p.stem for p in CASES.glob("*.json"))


def _read(path):
    try:
        return json.loads(Path(path).read_text())
    except OSError as e:
        raise CaseError(f"{path}: {e.strerror or e}") from None
    except ValueError as e:
        raise CaseError(f"{path}: not JSON ({e})") from None


def build(teams, seed, where, starter=game.start):
    """Start a doubles battle from team specs, or raise a CaseError that names `where` and the problem. starter:
    `game.start`, or `recorder.record_start` to get the battle with its opening recorded."""
    if not (isinstance(teams, list) and len(teams) == 2 and all(isinstance(t, list) and t for t in teams)):
        raise CaseError(f"{where}: teams must be two non-empty lists of Pokémon, Player 1 first")
    try:
        return starter(teams, seed, "doubles")
    except KeyError as e:
        raise CaseError(f"{where}: unknown species or move, or a missing field: {e}") from None
    except (TypeError, AttributeError, IndexError, ValueError) as e:        # Unsupported is a ValueError
        raise CaseError(f"{where}: {e}") from None


def load_teams(path, seed=1, starter=game.start):
    return build(_read(path), seed, path, starter)


def load_case(name, starter=game.start):
    """name: a case in cases/, or a path ending in .json. Returns (case, what `starter` gives)."""
    if name.endswith(".json"):
        path = Path(name)
    else:
        path = CASES / f"{name}.json"
        if name not in names():
            raise CaseError(f"no case '{name}'; cases: {', '.join(names())}")
    case = _read(path)
    if not isinstance(case, dict):
        raise CaseError(f"{path}: a case is a JSON object")
    if case.get("mode") == "play":
        raise CaseError(f"{path.stem} is a play case: open it with champions play --case {path.stem}")
    for key in ("title", "look_for", "teams"):
        if key not in case:
            raise CaseError(f"{path}: the case has no '{key}'")
    if not (isinstance(case["look_for"], list) and all(isinstance(x, str) for x in case["look_for"])):
        raise CaseError(f"{path}: look_for must be a list of strings")
    if case.get("turns"):
        raise CaseError(f"{path}: this build can't open a case with pre-played turns yet (spec 010 adds them)")
    seed = case.get("seed", 1)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise CaseError(f"{path}: seed must be an integer")
    return case, build(case["teams"], seed, path, starter)


def describe(case):
    return "\n".join(["", case["title"], *(f"  {n}. {line}" for n, line in enumerate(case["look_for"], 1)), ""])
