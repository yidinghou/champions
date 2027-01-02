"""The teams I enter (spec 052): each opponent's six from a closed-sheet game, kept in teams/regmd/entered/ with what they
showed. One file per six, whatever order they were named in; the same six again adds a game to its file. They are only as full
as what was seen, so they aren't team files: nothing but the closed sheet's Load a team… menu reads them."""
from __future__ import annotations

import datetime
import json
from pathlib import Path

from ..engine.steps import species_name

FOLDER = Path(__file__).resolve().parents[3] / "teams" / "regmd" / "entered"
REGULATION = "M-D"


def _shown(sheet):
    """What each of the six has shown so far, in the order they were named."""
    return [{"species": sh.slug, "item": sheet.seen_one(sh.slug, "item"), "ability": sheet.seen_one(sh.slug, "ability"),
             "moves": sheet.shown_moves(sh.slug)} for sh in sheet.sheets]


def _merged(games):
    """One set per species: the newest item and ability seen, and every move seen, newest first. Two games against the same
    six may be two people's sets; `games` keeps each as it was."""
    out = {}
    for g in reversed(games):
        for one in g["team"]:
            mon = out.setdefault(one["species"], {"species": one["species"], "item": None, "ability": None, "moves": []})
            mon["item"], mon["ability"] = mon["item"] or one["item"], mon["ability"] or one["ability"]
            mon["moves"] += [m for m in one["moves"] if m not in mon["moves"]]
    return [out[one["species"]] for one in games[-1]["team"]]


def _result(game):
    if getattr(game, "ended", None):
        winner = game.ended["winner"]
        return {0: "won", 1: "lost"}.get(winner, "unfinished")
    last = game.nodes[-1] if game.nodes else {}
    return {0: "won", 1: "lost"}.get(last.get("winner"), "open")


def _read(path):
    """The file as it stands, or an empty one when there is none yet. One that can't be read (a merge left its marks in it) is
    an OSError, so that it is never written over: it holds games I can't get back."""
    try:
        was = json.loads(path.read_text())
        if all(isinstance(g["started"], str) and "turns" in g and isinstance(g["team"], list) for g in was["games"]):
            return was
    except FileNotFoundError:
        return {"games": []}
    except (ValueError, KeyError, TypeError):
        pass
    raise OSError(f"{path} isn't a file of teams I entered: mend it, and the next change is kept in it")


def keep(sheet, game, folder):
    """Write the open game's six as they stand. Returns the file, or None when nothing changed. OSError: it couldn't."""
    folder = Path(folder)
    path = folder / ("-".join(sorted(sh.slug for sh in sheet.sheets)) + ".json")
    started = datetime.datetime.fromtimestamp(game.started).isoformat(timespec="seconds")
    was = _read(path)
    one = {"started": started, "who": sheet.who, "result": _result(game), "turns": len(game.record["turns"]), "team": _shown(sheet)}
    # a game left before its first turn says nothing once there is another
    games = [g for g in was["games"] if g["started"] != started and g["turns"]] + [one]
    games.sort(key=lambda g: g["started"])
    data = {"name": games[-1]["who"], "regulation": REGULATION, "partial": True, "team": _merged(games), "games": games}
    if data == was:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    tmp.replace(path)                                   # whole, or not at all
    return path


def listed(folder):
    """For the closed sheet's menu, newest first: [{name, species: the six names, games}]."""
    out = []
    for path in Path(folder).glob("*.json") if folder else ():
        try:
            data = json.loads(path.read_text())
            out.append((data["games"][-1]["started"], {"name": data["name"], "species": [species_name(m["species"]) for m in data["team"]],
                                                       "games": len(data["games"])}))
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            continue
    return [x for _, x in sorted(out, key=lambda t: t[0], reverse=True)]
