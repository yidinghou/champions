"""Saved games (spec 020): every game I play is written when it ends, and `champions games` reads them back. A game's file
is the record it can be replayed from, with what MCTS thought each turn."""
from __future__ import annotations

import datetime
import json
import re
import subprocess
from pathlib import Path

from ..engine.actions import from_dict
from ..engine.replay import restore
from . import api, real

ROOT_DIR = Path(__file__).resolve().parents[3]
RUNS = ROOT_DIR / "runs" / "play"
SURPRISE = 0.3          # the value moved toward me by this much over one turn
VERSION = 1


def label(views):
    """A pair's words, as the page writes them."""
    out = []
    for v in views:
        if v.get("switch"):
            out.append(f"{v['mon']} ⇄ {v['switch']}")
            continue
        text = f"{v['mon']}{' (Mega)' if v.get('mega') else ''} {v['move']}"
        if v.get("target"):
            text += f" → {v['target']}"
        if v.get("pivot"):
            text += f", sending in {v['pivot']}"
        out.append(text)
    return " + ".join(out)


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-") or "team"


def _commit():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT_DIR, capture_output=True, text=True,
                              timeout=5).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def replays_to_the_same_end(record, final_snap, early=False):
    """Does the record, played again from its opening, end where the game ended? No search is rerun: only the choices."""
    from .play import turn_seed
    opening, _ = real.open_recorded(record["teams"], turn_seed(record["seed"], 0), record.get("told"), "the record")
    battle = opening.battle
    for turn in record["turns"]:
        reply = real.play_recorded(battle, turn, turn["seed"])
        if reply.get("replace") is not None:
            if "replace" not in turn:
                return False
            reply = api.replace(restore(reply["state"]), 0, turn["replace"])
        battle = restore(reply["state"])
    return (early or battle.winner is not None or battle.turn >= api.game.MAX_TURNS) and reply["state"] == final_snap


def _result(winner, ended):
    """Side 1's result; a game stopped with no winner named is "unfinished"."""
    return {0: "won", 1: "lost"}.get(winner, "unfinished" if ended else "drew")


def file_for(play, game, winner, started, ended=None):
    """The file's name: when the game started, the teams, a case's name and the result."""
    result = _result(winner, ended)
    mine = _slug(Path(play.team_path).stem if not play.case else (play.team.get("name") or "team"))
    theirs = _slug(re.sub(r"^\d+-", "", Path(play.vs_path).stem))
    case = f"-case-{_slug(play.case['_name'])}" if play.case else ""
    return f"{started:%Y-%m-%d-%H%M}-{mine}-vs-{theirs}{case}-{result}.json"


def data_of(play, game, ended):
    """(the file's name, what it holds) for a game. ended: {winner} for one stopped before the last faint, else None.
    Raises ValueError when the record doesn't play again to where the game stands."""
    node, record = game.nodes[-1], game.record
    winner = ended["winner"] if ended else node["winner"]
    if not replays_to_the_same_end(record, game.snaps[-1], early=bool(ended)):
        raise ValueError("the record doesn't play again to the same end, so it was not saved")
    started = datetime.datetime.fromtimestamp(game.started)
    return file_for(play, game, winner, started, ended), {
        "version": VERSION, "format": "doubles", "seed": record["seed"], "teams": record["teams"],
        "turns": record["turns"], **{k: record[k] for k in ("closed", "told") if record.get(k)},
        "title": f"{play.team.get('name') or 'My team'} against {play.vs.get('name') or 'MCTS'}"
                 + (" (a real game, watched)" if getattr(game, "real", False) else ""),
        "look_for": play.case["look_for"] if play.case else [],
        "analysis": game.analysis,
        "play": {"me": 0, "team": play.team.get("name"), "team_file": play.shown_team(), "vs": play.vs.get("name"),
                 "case": play.case["_name"] if play.case else None,
                 "sixes": [play.team["team"], play.vs["team"]], "bring": game.bring, "watched": bool(getattr(game, "real", False)), "engine": "per-slot",
                 "preview": game.preview, "floor": play.floor, "cap_mb": play.cap_mb, "iterations": play.iterations,
                 "commit": _commit(), "started": started.isoformat(timespec="seconds"),
                 "ended": datetime.datetime.now().isoformat(timespec="seconds"), "winner": winner,
                 "result": _result(winner, ended), "ended_early": bool(ended), "went_back": list(getattr(game, "went_back", [])), "turns": len(record["turns"]),
                 "each_turn": [{"replace": t.get("replace"), "hints": t.get("hints", []),
                                "preplayed": bool(t.get("preplayed")), "log": n["log"]}
                               for t, n in zip(record["turns"], [n for n in game.nodes if n.get("mine")])]}}


def download(play):
    """The game as it stands, as the file `save` would write: {name, data}. Nothing is written here (043)."""
    game = play.game
    if game is None or not game.record["turns"]:
        raise api.ApiError("there is no turn to save yet")
    if game.waiting is not None:
        raise api.ApiError("choose who comes in first")
    ended = getattr(game, "ended", None) or (None if game.nodes[-1]["winner"] is not None else {"winner": None})
    try:
        name, data = data_of(play, game, ended)
    except ValueError as e:
        raise api.ApiError(str(e)) from None
    return {"name": name, "data": data}


def save(play, game, directory=None):
    """Write the finished game. Returns {at: path} or {error: why}; it never raises."""
    try:
        try:
            name, data = data_of(play, game, getattr(game, "ended", None))
        except ValueError as e:
            return {"error": str(e)}
        out = Path(directory) if directory else RUNS
        out.mkdir(parents=True, exist_ok=True)
        path = out / name
        before, n = getattr(game, "filed", None), 1
        while path.exists() and path != before:             # another game that began in the same minute, or the one I went back from
            n += 1
            path = out / name.replace(".json", f"-{n}.json")
        path.write_text(json.dumps(data, ensure_ascii=False))
        if before and before != path:
            before.unlink(missing_ok=True)                  # a turn was redone: this file replaces the one it was in
        game.filed = path
        return {"at": str(path.relative_to(ROOT_DIR)) if path.is_relative_to(ROOT_DIR) else str(path)}
    except Exception as e:                      # a failure to save must not lose the finished game on screen
        return {"error": f"couldn't save the game: {type(e).__name__}: {e}"}


# ---- the report ----

def load(directory=None):
    out = []
    for path in sorted(Path(directory or RUNS).glob("*.json")):
        try:
            data = json.loads(path.read_text())
            if data.get("version") == VERSION and "play" in data:
                out.append((path, data))
        except (OSError, ValueError):
            continue
    return out


def surprises(data):
    """[(turn, value before, value after)]: the turns after which MCTS's value moved toward me by SURPRISE or more. Only
    the turns the game searched itself count; the last turn is judged against how the game ended."""
    searched = [a for a in data["analysis"] if a]
    values = [(a["turn"], a["value"]) for a in searched]
    end = {"won": 1.0, "lost": -1.0}.get(data["play"]["result"], 0.0)
    out = []
    for k, (turn, value) in enumerate(values):
        if k + 1 == len(values) and data["play"]["result"] == "unfinished":
            continue                                        # nothing to judge the last turn against
        nxt = values[k + 1][1] if k + 1 < len(values) else end
        if nxt - value >= SURPRISE - 1e-12:
            out.append((turn, value, nxt))
    return out


def drifted(data, search=None):
    """The first turn of the game whose search, rerun at its count, no longer gives what was saved; None if it replays
    exactly. A game another engine played can't be rerun."""
    from . import play as play_mod
    if data["play"]["engine"] != "per-slot":
        return "not rerun"
    saved = {a["turn"]: a for a in data["analysis"] if a}
    record = {k: data[k] for k in ("seed", "teams", "turns", "told") if k in data}
    record["preview"] = data["play"].get("preview")
    try:
        for turn, (reply, result) in zip(data["turns"], play_mod.replay(record, **({"search": search} if search else {}))):
            if result is None:
                continue
            a = saved.get(turn["turn"])
            if a is None or abs(result.value - a["value"]) > 1e-9:
                return turn["turn"]
    except ValueError:
        return 0
    return None


def report(directory=None, replay=False, out=print):
    games = load(directory)
    if not games:
        out(f"no saved games in {directory or RUNS}")
        return 0
    order = sorted(games, key=lambda g: (g[1]["play"]["result"] != "won", g[1]["play"]["started"]))
    won = sum(1 for _, d in games if d["play"]["result"] == "won")
    lost = sum(1 for _, d in games if d["play"]["result"] == "lost")
    open_ = sum(1 for _, d in games if d["play"]["result"] == "unfinished")
    out(f"{len(games)} games: {won} won, {lost} lost, {len(games) - won - lost - open_} drawn" + (f", {open_} unfinished" if open_ else ""))
    for path, data in order:
        p = data["play"]
        out(f"\n{path.name}  ({p['result']}, {p['turns']} turns, {p['team']} vs {p['vs']})"
            + (f"  went back to turn {', '.join(map(str, p['went_back']))}" if p.get("went_back") else ""))
        marks = surprises(data)
        for turn, before, after in marks:
            a = next(x for x in data["analysis"] if x and x["turn"] == turn)
            who = p["team"] if p.get("watched") else "you"
            out(f"  surprise after turn {turn}: value {before:+.2f} → {after:+.2f}; {who} played {a.get('mine_label', '?')}")
        if not marks:
            out("  no surprises")
        if replay:
            d = drifted(data)
            out("  replays exactly" if d is None else "  not rerun (another engine played it)" if d == "not rerun"
                else f"  drifted at turn {d}")
    return 0


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="champions games", description="Read the games saved in runs/play: won and lost, and "
                                 "the turns where MCTS was surprised.")
    ap.add_argument("--dir", help="the folder of saved games (default runs/play)")
    ap.add_argument("--replay", action="store_true", help="replay every game and rerun each turn's search at its count")
    args = ap.parse_args(argv)
    raise SystemExit(report(args.dir, args.replay))
