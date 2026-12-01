"""The play rules: a person's team against the engine's search. Everything the play page needs to know about the game
comes from here, and from the engine through here: the page works out no rule.

A game is the page's state, as in the explorer. The one thing this module keeps is the searches that are running
(`Searches`): the engine thinks while its opponent chooses, and `lock` ends the search and plays the turn.
"""
from __future__ import annotations

import itertools
import json
import os
import random
import secrets
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from .. import rustbin
from ..engine import game
from ..engine.actions import Move, Switch, from_dict
from ..engine.effects_table import move_effects
from ..engine.errors import Unsupported
from ..engine.replay import restore
from ..engine.steps import board_mon, species_name
from ..engine.recorder import mon_record
from ..engine.teams import build_mon
from ..solver import native, prior
from ..solver.actions import refusal, slot_choices
from ..solver.rollout import ROOT
from . import api, board, cases, edit

SEED_STRIDE = 100               # turn t of a game with seed S uses seed S * 100 + t
FLOOR, CAP_MB, WORKERS, PORT = 1.0, 2000, 1, 8003
MAX_THINK = 120.0               # a live search that nobody stops ends itself after this many seconds
KEEP_SECONDS = 600              # a stopped search is kept this long, then dropped
LISTED = 4                      # the options the reveal shows
ROOT_DIR = Path(__file__).resolve().parents[3]
META = ROOT_DIR / "teams" / "meta"
PLAY_DIR = ROOT_DIR / ".tmp" / "play"
BRING, MIN_TEAM, MAX_TEAM = 4, 4, 6


class PlayError(ValueError):
    """Something wrong with how play was started: a team file, a name. The command prints it."""


# ---- team files ----

def _read_json(path):
    try:
        return json.loads(Path(path).read_text())
    except OSError as e:
        raise PlayError(f"{path}: {e.strerror or e}") from None
    except ValueError as e:
        raise PlayError(f"{path}: not JSON ({e})") from None


def check_team_file(data, where):
    """The team file's shape, or a PlayError naming the file."""
    if not isinstance(data, dict):
        raise PlayError(f"{where}: a team file is a JSON object")
    team = data.get("team")
    if not (isinstance(team, list) and all(isinstance(s, dict) for s in team)):
        raise PlayError(f"{where}: 'team' must be a list of sets")
    if not MIN_TEAM <= len(team) <= MAX_TEAM:
        raise PlayError(f"{where}: a team has {MIN_TEAM} to {MAX_TEAM} Pokémon, this one has {len(team)}")
    bring = data.get("bring")
    if bring is not None and not (isinstance(bring, list) and all(isinstance(b, str) for b in bring)):
        raise PlayError(f"{where}: 'bring' must be a list of species")
    return data


def read_team(path):
    return check_team_file(_read_json(path), str(path))


def team_names():
    return sorted(p.stem for p in META.glob("*.json"))


def find_team(name):
    """A team in teams/meta by file stem, with or without its number, or a path to a file."""
    if name.endswith(".json") or os.sep in name:
        return Path(name)
    stems = team_names()
    for stem in stems:
        if name in (stem, stem.split("-", 1)[-1]):
            return META / f"{stem}.json"
    raise PlayError(f"no team '{name}' in teams/meta; teams: {', '.join(stems)}")


def draw_team(seed):
    """The opponent when --vs isn't given: the seed picks one of the meta teams."""
    stems = team_names()
    if not stems:
        raise PlayError(f"no teams in {META}")
    return META / f"{random.Random(seed).choice(stems)}.json"


def save_team(path, sets):
    """Write `sets` as the file's `team`, keeping every other field and the key order. Atomic: the file is whole or
    unchanged. Only ever called with the one path the command allows."""
    path = Path(path)
    data = json.loads(path.read_text()) if path.exists() else {}
    data["team"] = sets
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def prefill(data):
    """My bring as the file gives it, or nothing: only a file's own `bring` pre-fills the order."""
    return brought(data) if data.get("bring") and data["team"] else []


def brought(data):
    """The indexes into a team of the Pokémon it brings, leads first: its `bring` species, else the first four."""
    team = data["team"]
    species = [s.get("species") for s in team]
    if data.get("bring"):
        try:
            picked = [species.index(name) for name in data["bring"]][:BRING]
        except ValueError:
            picked = []
        if len(picked) == BRING and len(set(picked)) == BRING:
            return picked
    return list(range(min(BRING, len(team))))


# ---- the cards ----

def cards_for(sets, side, held=()):
    """A board card for each set, as the explorer's cards are, so the page draws and edits them the same way. A set that
    can't be built gets a stand-in card marked `broken`, so the problem shows in place."""
    out = []
    for i, wanted in enumerate(sets):
        try:
            spec = {**wanted, "moves": [m for m in wanted["moves"] if m is not None]}
            mon = build_mon(spec, side, i)
            card = {**board_mon(mon_record(mon, None)), **board.card_fields(mon)}
            was = held[i] if i < len(held) and isinstance(held[i], dict) else {}
            stand_in = SimpleNamespace(species=was.get("species", mon.species), moves=was.get("moves", []))
            for move in card["moves"]:
                if edit._unlearnable(stand_in, mon.species, move["id"]):
                    move["bad"] = True
            out.append(card)
        except Exception:                                   # whatever is wrong is in the set's problems
            species = wanted.get("species") if isinstance(wanted, dict) else None
            out.append({"broken": True, "name": species_name(str(species)), "species": str(species), "types": [],
                        "ability": str((wanted or {}).get("ability")), "item": (wanted or {}).get("item"), "hp": 0, "max": 1,
                        "status": None, "active": False, "slot": None, "boosts": {}, "mega": False, "effects": [],
                        "moves": [{"id": str(m), "move": str(m), "type": "normal", "cat": "status", "bp": 0, "pp": 0, "max": 0}
                                  for m in (wanted or {}).get("moves", []) if m],
                        "set": {k: (wanted or {}).get(k) for k in ("ability", "item", "nature", "sp")}})
    return out


# ---- play cases ----

def load_case(name):
    """A play case from cases/, or a path ending in .json. Returns the case."""
    path = Path(name) if name.endswith(".json") else cases.CASES / f"{name}.json"
    if not path.is_file():
        raise PlayError(f"no case '{name}'; cases: {', '.join(cases.names())}")
    case = _read_json(path)
    if not isinstance(case, dict) or case.get("mode") != "play":
        raise PlayError(f"{path}: not a play case")
    for key in ("title", "look_for", "team", "vs"):
        if key not in case:
            raise PlayError(f"{path}: the case has no '{key}'")
    case["_name"] = path.stem
    check_team_file({"team": case["team"]}, str(path))
    return case


def is_play_case(name):
    try:
        path = Path(name) if name.endswith(".json") else cases.CASES / f"{name}.json"
        return path.is_file() and json.loads(path.read_text()).get("mode") == "play"
    except (OSError, ValueError, AttributeError):
        return False


# ---- the draw ----

def turn_seed(game_seed, turn):
    return game_seed * SEED_STRIDE + turn


def draw(mix, seed):
    """The column the engine plays: the first whose running total of `mix` passes the seed's first random number."""
    x, total = random.Random(seed).random(), 0.0
    for k, share in enumerate(mix):
        total += share
        if x < total:
            return k
    return len(mix) - 1


# ---- searches that are running ----

class Fixed:
    """A search that runs to a fixed number of iterations on its own thread (a case fixes the engine's thinking)."""
    stopped_by, tree_mb = "fixed", None

    def __init__(self, battle, iterations, workers, search=native.solve_mcts):
        self.result = self.error = self.seconds = None
        self._started = time.monotonic()

        def run():
            try:
                self.result = search(battle, iterations=iterations, seed=api.SEARCH_SEED, root=ROOT, workers=workers)
            except Exception as e:                                  # reported when the turn is locked
                self.error = e
            self.seconds = time.monotonic() - self._started

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def stop(self):
        self._thread.join()
        if self.error:
            raise self.error
        return self.result

    def peek(self):
        return self.stop(), "fixed", self.seconds

    def kill(self):
        pass


class Searches:
    """{id: a running search and what it was asked}. The only state the server keeps."""

    def __init__(self, keep=KEEP_SECONDS):
        self.items, self.keep, self.lock = {}, keep, threading.Lock()

    def _sweep(self):
        now = time.monotonic()
        for key in [k for k, e in self.items.items() if now - e["born"] > self.keep + MAX_THINK]:
            self.items.pop(key)["search"].kill()

    def add(self, entry):
        with self.lock:
            for key in list(self.items):
                self.items.pop(key)["search"].kill()            # one person plays: the page starts one search at a time
            key = secrets.token_hex(8)
            self.items[key] = {**entry, "born": time.monotonic()}
            return key

    def get(self, key):
        with self.lock:
            self._sweep()
            entry = self.items.get(key)
        if entry is None:
            raise api.ApiError("that search has gone: open the turn again")
        return entry

    def take(self, key):
        with self.lock:
            return self.items.pop(key, None)

    def __len__(self):
        return len(self.items)


# ---- the game ----

def shown(path):
    """A path as the page shows it: from the project's root when it is inside it."""
    try:
        return str(Path(path).resolve().relative_to(ROOT_DIR))
    except ValueError:
        return str(path)


def _view(battle, choice):
    view = board.slot_view(battle, choice)
    pivot = battle.sides[choice.side].team[choice.pivot_to].species if getattr(choice, "pivot_to", None) is not None else None
    out = {**view, "pivot": species_name(pivot) if pivot else None, "pivot_to": getattr(choice, "pivot_to", None)}
    if isinstance(choice, Move) and move_effects(choice.move).get("pivot") and choice.pivot_to is None:
        side = battle.sides[choice.side]                    # the one waiting Pokémon that a pivot move sends in
        waiting = [m for i, m in enumerate(side.team) if not m.fainted and i not in side.active]
        out["pivot_default"] = species_name(waiting[0].species) if waiting else None
    return out


def _same(a, b):
    return all(x == y for x, y in zip(a, b)) and len(a) == len(b)


class Play:
    """One play session: the team, the opponent, and how the engine thinks. Held by the explorer's server."""

    def __init__(self, team_path, team, vs_path, vs, seed=1, floor=FLOOR, cap_mb=CAP_MB, workers=WORKERS,
                 iterations=None, case=None, new=False, search=None):
        self.team_path, self.team, self.vs_path, self.vs = Path(team_path), team, vs_path, vs
        self.seed, self.floor, self.cap_mb, self.workers, self.iterations = seed, floor, cap_mb, workers, iterations
        self.case, self.new = case, new
        self.searches = Searches()
        self.fixed_search = search or native.solve_mcts

    # -- what the page starts with

    def page_data(self):
        sets = self.team["team"]
        return {"team": {"path": shown(self.team_path), "name": self.team.get("name") or "Your team", "sets": sets,
                         "bring": prefill(self.team), "new": self.new,
                         "problems": edit.team_problems(sets, sets) if sets else [], "cards": cards_for(sets, 0, sets)},
                "vs": {"name": self.vs.get("name") or "MCTS", "sets": self.vs["team"], "bring": brought(self.vs),
                       "cards": cards_for(self.vs["team"], 1)},
                "seed": self.seed, "case": {"title": self.case["title"], "look_for": self.case["look_for"]} if self.case else None,
                "think": {"floor": self.floor, "cap_mb": self.cap_mb, "workers": self.workers,
                          "iterations": self.iterations}}

    # -- the team

    def check(self, request):
        sets = request.get("sets")
        if not (isinstance(sets, list) and all(isinstance(s, dict) for s in sets)):
            raise api.ApiError("send the sets as a list")
        side = request.get("side", 0)
        side = side if side in (0, 1) else 0
        held = self.team["team"]
        by_set = edit.set_problems(sets, held)
        return {"problems": [text for texts in by_set for text in texts], "each": by_set,
                "cards": cards_for(sets, side, held)}

    def save(self, request):
        sets = request.get("sets")
        if not (isinstance(sets, list) and all(isinstance(s, dict) for s in sets)):
            raise api.ApiError("send the sets as a list")
        if not MIN_TEAM <= len(sets) <= MAX_TEAM:
            raise api.ApiError(f"a team has {MIN_TEAM} to {MAX_TEAM} Pokémon")
        problems = edit.team_problems(sets, self.team["team"])
        if problems:
            raise api.ApiError(problems[0])
        try:
            save_team(self.team_path, sets)
        except OSError as e:
            raise api.ApiError(f"can't save {self.team_path}: {e.strerror or e}") from None
        self.team = {**self.team, "team": sets}
        self.new = False
        return {"saved": shown(self.team_path)}

    # -- a game

    def teams_for(self, bring, sets=None):
        """([my sets, then the opponent's], in bring order). The sets I send win over the file's, but a case-only hp
        stays with its Pokémon."""
        mine = sets if sets is not None else self.team["team"]
        if (not isinstance(bring, list) or len(bring) != BRING or len(set(bring)) != BRING
                or not all(isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(mine) for i in bring)):
            raise api.ApiError(f"bring exactly {BRING} different Pokémon of your {len(mine)}, leads first")
        held = {s.get("species"): s for s in self.team["team"]}
        picked = []
        for i in bring:
            spec = dict(mine[i])
            if "hp" in held.get(spec.get("species"), {}) and "hp" not in spec:
                spec["hp"] = held[spec["species"]]["hp"]
            picked.append(spec)
        theirs = [dict(self.vs["team"][i]) for i in brought(self.vs)]
        return [picked, theirs]

    def start(self, request):
        sets = request.get("sets", self.team["team"])
        if not (isinstance(sets, list) and all(isinstance(s, dict) for s in sets)):
            raise api.ApiError("send the sets as a list")
        problems = edit.team_problems(sets, self.team["team"])
        if problems:
            raise api.ApiError(problems[0])
        seed = request.get("seed", self.seed)
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise api.ApiError("seed must be an integer")
        teams = self.teams_for(request.get("bring"), sets)
        try:
            from ..engine.recorder import record_start
            opening = cases.build(teams, turn_seed(seed, 0), "the teams", record_start)
        except cases.CaseError as e:
            raise api.ApiError(str(e)) from None
        return {**api.start_node(opening), "seed": seed, "teams": teams}

    # -- a turn

    def _options(self, battle):
        """([the options per active slot of mine], the set of choices the engine's search for me contains)."""
        per_slot = [per for _, per in sorted(slot_choices(battle, 0).items())]
        rows = prior.candidate_joint_actions(battle, 0, **ROOT)
        return per_slot, {c for row in rows for c in row}

    def think(self, request):
        battle = api.load(request)
        if game.waiting_options(battle, 0) is not None:
            raise api.ApiError("choose who comes in first")
        seed = request.get("seed", self.seed)
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise api.ApiError("seed must be an integer")
        per_slot, expected = self._options(battle)
        if not per_slot or any(not per for per in per_slot):
            raise api.ApiError("nobody of yours can choose")
        index = [{c: k for k, c in enumerate(per)} for per in per_slot]
        pairs = []
        for ks in itertools.product(*[range(len(per)) for per in per_slot]):
            if refusal(battle, [per_slot[s][k] for s, k in enumerate(ks)]) is None:
                pairs.append(list(ks))
        try:
            if self.iterations:
                running = Fixed(battle, self.iterations, self.workers, self.fixed_search)
            else:
                running = native.start_mcts(battle, budget=MAX_THINK, cap_mb=self.cap_mb, seed=api.SEARCH_SEED,
                                            root=ROOT, workers=self.workers)
        except (Unsupported, rustbin.RustUnavailable) as e:
            raise api.ApiError(str(e)) from None
        key = self.searches.add({"search": running, "state": request["state"], "per_slot": per_slot, "pairs": pairs,
                                 "index": index, "seed": seed, "turn": battle.turn + 1, "battle": battle})
        menu = [[{"choice": c.to_dict(), "view": _view(battle, c), "expected": c in expected} for c in per]
                for per in per_slot]
        legal = {tuple(ks) for ks in pairs}
        refusals = {",".join(map(str, ks)): refusal(battle, [per_slot[s][k] for s, k in enumerate(ks)])
                    for ks in itertools.product(*[range(len(per)) for per in per_slot]) if ks not in legal}
        return {"search": key, "menu": menu, "pairs": pairs, "refusals": refusals}

    def _picked(self, entry, row):
        """The indexes of my choices in the menu, or an ApiError that says what is wrong."""
        try:
            choices = sorted((from_dict(d) for d in row), key=lambda c: c.slot)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            raise api.ApiError(f"bad choices ({type(e).__name__}: {e})") from None
        per_slot = entry["per_slot"]
        slots = sorted(c.slot for per in per_slot for c in per[:1])
        if [c.slot for c in choices] != slots:
            raise api.ApiError("choose once for each of your Pokémon")
        ks = []
        for s, c in enumerate(choices):
            if c not in entry["index"][s]:
                raise api.ApiError("that isn't one of your choices")
            ks.append(entry["index"][s][c])
        if ks not in entry["pairs"]:
            raise api.ApiError(refusal(entry["battle"], choices) or "that isn't a legal pair of choices")
        return choices

    def lock(self, request):
        key = request.get("search")
        entry = self.searches.get(key) if isinstance(key, str) else None
        if entry is None:
            raise api.ApiError("that search has gone: open the turn again")
        if request.get("state") != entry["state"]:
            raise api.ApiError("that search was for another position")
        mine = self._picked(entry, request.get("row"))                 # the engine's mix isn't read until this is settled
        self.searches.take(key)
        running, battle = entry["search"], entry["battle"]
        if self.iterations is None:
            wait = self.floor - (time.monotonic() - entry["born"])
            if wait > 0:
                time.sleep(wait)
        try:
            result = running.stop()
        except (Unsupported, rustbin.RustUnavailable) as e:
            raise api.ApiError(str(e)) from None
        seed = turn_seed(entry["seed"], entry["turn"])
        k = draw(result.col_mix, seed)
        theirs = result.col_actions[k]
        reply = api.play(battle, mine + list(theirs), seed, hold=0)
        stopped = {"stop": "you", "nodes": "cap", "budget": "cap", "fixed": "fixed"}[running.stopped_by]
        reply["engine"] = {"choices": [c.to_dict() for c in theirs], "view": [_view(battle, c) for c in theirs],
                           "p": result.col_mix[k]}
        reply["thought"] = {"seconds": running.seconds, "iterations": result.stats.iterations,
                            "tree_mb": running.tree_mb, "stopped_by": stopped}
        reply["reveal"] = self._reveal(battle, result, mine, k)
        reply["record"] = {"turn": entry["turn"], "seed": seed, "row": [c.to_dict() for c in mine],
                           "col": [c.to_dict() for c in theirs], "iterations": result.stats.iterations}
        return reply

    def hint(self, request):
        """The running search as it stands, for me: every pair it scored for my side, each with its share of its mix
        for me and its score against the engine's mix. The search runs on, exactly as it was. The engine's own options
        and mix are not in the reply."""
        key = request.get("search")
        entry = self.searches.get(key) if isinstance(key, str) else None
        if entry is None:
            raise api.ApiError("that search has gone: open the turn again")
        if request.get("state") != entry["state"]:
            raise api.ApiError("that search was for another position")
        running = entry["search"]
        if self.iterations is None:
            wait = self.floor - (time.monotonic() - entry["born"])
            if wait > 0:
                time.sleep(wait)
        try:
            result, stopped_by, seconds = running.peek()
        except (Unsupported, rustbin.RustUnavailable) as e:
            raise api.ApiError(str(e)) from None
        mix, matrix = result.col_mix, result.matrix
        rows = []
        for i, combo in enumerate(result.row_actions):
            pick = [entry["index"][s].get(c) for s, c in enumerate(sorted(combo, key=lambda c: c.slot))]
            if None in pick or len(pick) != len(entry["per_slot"]):
                continue                                    # a pair with no menu entry (an empty search): nothing to show
            rows.append({"pick": pick, "p": result.row_mix[i], "score": sum(q * v for q, v in zip(mix, matrix[i]))})
        return {"iterations": result.stats.iterations, "seconds": seconds, "stopped_by": stopped_by,
                "value": result.value, "rows": rows}

    def replace(self, request):
        """Send in my pick (and the engine's waiting replacements, in the order the game sends them)."""
        battle = api.load(request)
        pick = request.get("pick")
        if not isinstance(pick, list):
            raise api.ApiError("send the pick as a list of choices")
        return api.replace(battle, 0, pick)

    @staticmethod
    def _reveal(battle, result, mine, played):
        mix, matrix = result.col_mix, result.matrix
        scores = [sum(q * v for q, v in zip(mix, matrix[i])) for i in range(len(result.row_actions))]
        order = sorted(range(len(mix)), key=lambda j: -mix[j])[:LISTED]
        shown = order if played in order else order + [played]
        options = [{"choices": [c.to_dict() for c in result.col_actions[j]],
                    "view": [_view(battle, c) for c in result.col_actions[j]], "p": mix[j], "played": j == played}
                   for j in shown]
        row = next((i for i, r in enumerate(result.row_actions) if _same(r, mine)), None)
        best = max(range(len(scores)), key=scores.__getitem__)
        return {"value": result.value, "options": options,
                "yours": {"score": scores[row]} if row is not None else None,
                "best": {"choices": [c.to_dict() for c in result.row_actions[best]],
                         "view": [_view(battle, c) for c in result.row_actions[best]], "score": scores[best]}}

    # -- the endpoints

    def post(self, path, request):
        if path == "/api/play/check":
            return self.check(request)
        if path == "/api/play/save":
            return self.save(request)
        if path == "/api/play/start":
            return self.start(request)
        if path == "/api/play/think":
            return self.think(request)
        if path == "/api/play/lock":
            return self.lock(request)
        if path == "/api/play/hint":
            return self.hint(request)
        if path == "/api/play/replace":
            return self.replace(request)
        return None


def replay(record, search=native.solve_mcts):
    """A finished game's record played again. record: {seed, teams: [my sets, theirs] in bring order, turns: [{row, col,
    iterations}]}. Yields (the turn's step reply, the search's result) for each turn: the same turns, and each search
    rerun at the iterations it reached gives the same mix."""
    from ..engine.recorder import record_start
    opening = cases.build(record["teams"], turn_seed(record["seed"], 0), "the record", record_start)
    battle = opening.battle
    for turn in record["turns"]:
        result = search(battle, iterations=turn["iterations"], seed=api.SEARCH_SEED, root=ROOT, workers=1)
        choices = [from_dict(d) for d in turn["row"]] + [from_dict(d) for d in turn["col"]]
        reply = api.play(battle, choices, turn_seed(record["seed"], battle.turn + 1), hold=0)
        if reply["replace"] is not None:
            if "replace" not in turn:
                raise ValueError(f"turn {battle.turn + 1} waited on a replacement pick that the record doesn't have")
            reply = api.replace(restore(reply["state"]), 0, turn["replace"])
        yield reply, result
        battle = restore(reply["state"])


def make_play(team_arg=None, case=None, vs=None, seed=1, **think):
    """The session for `champions play`: from a team file, or a play case. Raises PlayError."""
    if case:
        data = load_case(case)
        seed = data.get("seed", seed)
        mine = {"name": data.get("team_name"), "team": data["team"]}
        saved = PLAY_DIR / f"{data['_name']}.json"
        if saved.exists():                                      # a saved edit: the case file itself is never written
            mine = read_team(saved)
        vs_path = find_team(data["vs"])
        think = {**think, "iterations": data.get("think_iterations")}
        return Play(saved, mine, vs_path, read_team(vs_path), seed, case=data, **think)
    path = Path(team_arg)
    if path.exists():
        mine, new = read_team(path), False
    else:
        mine, new = {"name": path.stem, "team": []}, True
    vs_path = find_team(vs) if vs else draw_team(seed)
    return Play(path, mine, vs_path, read_team(vs_path), seed, new=new, **think)
