"""The play rules: a person's team against the engine's search. Everything the play page needs to know about the game
comes from here, and from the engine through here: the page works out no rule.

A game is the page's state, as in the explorer. The one thing this module keeps is the searches that are running
(`Game`): the engine thinks while its opponent chooses, and `lock` ends the search and plays the turn.
"""
from __future__ import annotations

import itertools
import json
import os
import random
import secrets
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from .. import rustbin
from ..engine import decisions, game, labels, volatiles
from ..engine.actions import Move, Switch, from_dict
from ..engine.effects_table import move_effects
from ..engine.errors import Unsupported
from ..engine.replay import restore
from ..engine.steps import ARENA_NAMES, board_mon, species_name
from ..engine.recorder import mon_record
from ..engine.teams import build_mon, moves_data
from ..solver import native, slot
from ..solver import preview as previewing
from ..solver.actions import refusal, slot_choices
from . import api, board, cases, closed, edit, entered, lines, playon, real, saved

RANDOM_SEEDS = 9999             # a case with "seed": "random" starts each run on one of these (073)
SEED_STRIDE = 100               # turn t of a game with seed S uses seed S * 100 + t
FLOOR, CAP_MB, PORT, PREVIEW = 1.0, 2000, 8003, 30.0
MAX_THINK = 120.0               # a live search that nobody stops ends itself after this many seconds
LISTED = 4                      # the engine's options the reveal shows
SHOWN = 6                       # my rows the hint shows
TABLED, KEPT = 120, 30          # the Matrix's rows and columns: while it searches, and kept with a played turn (048)
PLAYERS = ("Me", "Opp")         # what the page calls player 1 and player 2, whatever the team files say (019)
ROOT_DIR = Path(__file__).resolve().parents[3]
TEAMS = ROOT_DIR / "teams"
META = TEAMS / "meta"
PLAY_DIR = ROOT_DIR / ".tmp" / "play"
BRING, MIN_TEAM, MAX_TEAM = 4, 4, 6
SHOW_FROM = 100_000             # a fixed count's Matrix shows from here on: before it, the shares are mostly noise (070)
BRINGS = (2, 4)                 # how many a side brings: four, or only the two that lead (048)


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


def saved_teams():
    """The team files under teams/ for the page's Load a saved team… menu (040): DD first, then teams/, regmd, meta."""
    out = []
    for folder in (TEAMS, TEAMS / "regmd", META):
        for path in sorted(folder.glob("*.json")):
            try:
                data = read_team(path)
            except (PlayError, ValueError, OSError):
                continue
            out.append({"path": shown(path), "name": data.get("name") or path.stem})
    out.sort(key=lambda t: t["path"] != "teams/dd.json")
    return out


def saved_team_path(given):
    """A path from the menu, as a file under teams/; anything else is refused."""
    if not isinstance(given, str) or not given.endswith(".json"):
        raise api.ApiError("send the path of a team file under teams/")
    path = (ROOT_DIR / given).resolve()
    if not path.is_relative_to(TEAMS.resolve()) or not path.is_file():
        raise api.ApiError(f"{given}: not a team file under teams/")
    return path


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


def prefill(data, size=BRING):
    """My bring as the file gives it, or nothing: only a file's own `bring` pre-fills the order."""
    return brought(data, size) if data.get("bring") and data["team"] else []


def brought(data, size=BRING):
    """The indexes into a team of the Pokémon it brings, leads first: its `bring` species, else the first `size`."""
    team = data["team"]
    species = [s.get("species") for s in team]
    if data.get("bring"):
        try:
            picked = [species.index(name) for name in data["bring"]][:size]
        except ValueError:
            picked = []
        if len(picked) == size and len(set(picked)) == size:
            return picked
    return list(range(min(size, len(team))))


# ---- the cards ----

def cards_for(sets, side, held=()):
    """A board card for each set, as the explorer's cards are, so the page draws and edits them the same way. A set that
    can't be built gets a stand-in card marked `broken`, so the problem shows in place."""
    out = []
    for i, wanted in enumerate(sets):
        try:
            spec = {**wanted, "moves": [m for m in wanted["moves"] if m is not None]}
            mon = build_mon(spec, side, i)
            card = {**board_mon(mon_record(mon, None)), **board.card_fields(mon), "evolves": board.evolves(mon)}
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


# ---- searches that are running ----

class Fixed:
    """A stand-in search run to a fixed number of iterations on its own thread."""
    stopped_by, tree_mb = "fixed", None

    def __init__(self, battle, iterations, search, sets=None, seed=api.SEARCH_SEED):
        self.result = self.error = self.seconds = None
        self._started = time.monotonic()
        more = {} if sets is None else {"sets": sets}

        def run():
            try:
                self.result = search(battle, iterations=iterations, seed=seed, **more)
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


def _effects(battle, side, slot):
    """{move id: one entry per foe on the field, left to right, {i: the foe's team index, x: the multiplier}, or None for a
    move with no matchup}: the engine's own rule, asked of the battle as it stands."""
    user = battle.sides[side].mon_at(slot)
    foes = [(slot_, battle.sides[1 - side].team[idx]) for slot_, idx in enumerate(battle.sides[1 - side].active)
            if idx is not None and not battle.sides[1 - side].team[idx].fainted]
    out = {}
    for mv in user.moves:
        mults = [decisions.type_multiplier(battle, user, mv, foe) for _, foe in foes]
        if {"fixed", "hits_back"} & set(move_effects(mv)):           # set damage: a type stops it or doesn't (053)
            mults = [m and 1 for m in mults]
        out[mv] = None if all(m is None for m in mults) else [{"i": foe.idx, "x": m} for (_, foe), m in zip(foes, mults)]
    return out


def _unusable(battle, side, slot):
    """{move id: why the engine won't let it be chosen} for the moves the Pokémon knows and can't choose now."""
    mon = battle.sides[side].mon_at(slot)
    locked = game.locked_move(mon)
    out = {}
    for mv in mon.moves:
        if locked and mv != locked[0]:
            how = "charging" if decisions.CHARGING in mon.volatiles else "in the middle of"
            out[mv] = f"{how} {locked[0].replace('-', ' ').title()}: it must use it"
            continue
        why = volatiles.refusal(mon, mv, moves_data()[mv])
        if why:
            out[mv] = why
    return out


def _same(a, b):
    return all(x == y for x, y in zip(a, b)) and len(a) == len(b)


class Game:
    """The game the server holds: the states from the opening on (`nodes`, as the page draws them, and `snaps`, the engine's
    own, which never leave), the turn that is open (`entry`: its search and menu) or the question of who comes in
    (`waiting`), and the record the game is replayed from."""

    def __init__(self, seed, bring, teams, preview, opening, snap):
        self.seed, self.bring, self.teams, self.preview = seed, bring, teams, preview
        self.nodes, self.snaps = ([opening], [snap]) if opening is not None else ([], [])
        self.real, self.stage = False, "play"                           # a real game (021, 024): watched, both sides told
        self.vs_bring, self.unseen = [], [set(), set()]                 # per side, the guesses not seen yet
        self.known = set()                      # where my back ones sit that I named at team preview: never a guess (077)
        self.entry = self.waiting = None
        self.record = {"seed": seed, "teams": teams, "preview": preview, "turns": []}
        self.analysis = []                      # per searched turn, what MCTS thought (020)
        self.started, self.saved = time.time(), None
        self.owed = []                          # a watched game: those fainted whose replacement hasn't been said
        self.ended, self.filed = None, None     # a watched game stopped before the last faint {winner}; the file it is in
        self.locked = []                        # vs Engine, per turn: what its lock-in rested on, to draw again (050)
        self.lines, self.went_back = [], []     # vs Engine: the lines set aside, and the turns I went back to (050)
        self.closed = False                     # a closed-sheet game (027): the opponent's sets are stand-ins


class Play(real.RealMixin, closed.ClosedMixin, lines.LinesMixin):
    """One play session: the team, the opponent, and how the engine thinks. Held by the explorer's server."""

    def __init__(self, team_path, team, vs_path, vs, seed=1, floor=FLOOR, cap_mb=CAP_MB, iterations=None, case=None,
                 search=None, preview=PREVIEW, preview_iterations=None, size=BRING):
        self.team_path, self.team, self.vs_path, self.vs = Path(team_path), team, vs_path, vs
        self.vs_file, self.closed = vs, None            # a closed-sheet game (027) plays stand-ins in place of the file's
        self.seed, self.floor, self.cap_mb, self.iterations = seed, floor, cap_mb, iterations
        self.case, self.size = case, size
        self.game = None
        self.entered_dir = None                                 # where the six I enter are kept (052); the command sets it
        self.preview_seconds, self.preview_iterations = preview, preview_iterations
        self._preview = None                                    # {key, search, born}: the engine's bring, being searched
        self.fixed_search = search                              # a stand-in for a fixed count's search (tests)

    # -- what the page starts with

    def page_data(self):
        sets = self.team["team"]
        vs = self.vs if self.game else self.vs_file     # no game open: the file's six, not a closed sheet's stand-ins (040)
        return {"team": {"path": shown(self.team_path), "name": self.team.get("name") or "Your team", "sets": sets,
                         "bring": prefill(self.team, self.size),
                         "problems": edit.team_problems(sets, sets) if sets else [], "cards": cards_for(sets, 0, sets)},
                "vs": {"name": vs.get("name") or "MCTS", "sets": vs["team"],
                       "bring": [] if self.searching else brought(vs, self.size), "hidden": self.searching,
                       "cards": cards_for(vs["team"], 1)},
                "size": self.size, "knows": bool((self.case or {}).get("knows_my_two")), "players": list(PLAYERS), "arenas": {**ARENA_NAMES, "side": labels.SIDE_WORDS},
                "saved": saved_teams(), "entered": entered.listed(self.entered_dir),
                "closed": self.closed.who if self.closed else None,
                "seed": self.seed, "case": {"title": self.case["title"], "look_for": self.case["look_for"], "blank": bool(self.case.get("blank")), "walk": self.case.get("walk") or []} if self.case else None,
                "think": {"floor": self.floor, "cap_mb": self.cap_mb, "iterations": self.iterations}}

    # -- the engine's bring

    @property
    def searching(self):
        """True when the engine chooses its bring by search (the file's bring is shown otherwise)."""
        return bool(self.preview_iterations or self.preview_seconds)

    def _known(self, request):
        """My two, when the engine is told them: two a side, with the page's switch on (072). Else None."""
        if self.size != 2 or not request.get("knows"):
            return None
        self.teams_for(request.get("bring"))              # refuses what isn't two of mine
        return list(request["bring"])

    def _ensure_preview(self, sets, known=None):
        key = json.dumps([sets, known], sort_keys=True)
        if self._preview and self._preview["key"] == key:
            return self._preview
        if self._preview:
            self._preview["search"].kill()
        try:
            found = previewing.PreviewSearch(sets, self.vs["team"], budget=self.preview_seconds or PREVIEW,
                                             iterations=self.preview_iterations, seed=api.SEARCH_SEED, size=self.size, known=known)
        except (Unsupported, rustbin.RustUnavailable) as e:
            raise api.ApiError(str(e)) from None
        self._preview = {"key": key, "search": found, "born": time.monotonic(), "sets": sets}
        return self._preview

    def preview(self, request):
        """Start (or keep) the engine's bring search on my six as they are. Replies at once with how far it is:
        `done`, 0 to 1, and the `games` it has played. `done` is null when the file's bring is used.
        Two a side, where it runs only after Start, also its `top` three: {bring, p, value: my mean result against it}.
        {knows: true, bring} tells it my two. {stop: true} ends the search and forgets it."""
        if request.get("stop"):
            entry, self._preview = self._preview, None
            if entry:
                entry["search"].kill()
            return {"done": None}
        sets = request.get("sets", self.team["team"])
        if not (isinstance(sets, list) and all(isinstance(s, dict) for s in sets)):
            raise api.ApiError("send the sets as a list")
        if not self.searching:
            return {"done": None}
        problems = edit.team_problems(sets, self.team["team"])
        if problems:
            raise api.ApiError(problems[0])
        entry = self._ensure_preview(sets, self._known(request))
        try:
            done, games = entry["search"].progress()
        except (Unsupported, rustbin.RustUnavailable) as e:
            self._preview = None
            raise api.ApiError(str(e)) from None
        out = {"done": done, "games": games}
        if self.size == 2:                          # four a side it runs while I choose, and this would give its plan away
            top = sorted(entry["search"].latest.cols, key=lambda c: (-round(c.p, 2), c.worth))[:3]
            out["of"] = entry["search"].latest.of
            out["top"] = [{"bring": c.bring, "p": c.p, "value": c.worth} for c in top]
        return out

    def _engine_bring(self, sets, seed, known=None):
        """(the engine's four in bring order, what the search thought), or the file's four and None. A search still
        running is stopped once it has had the floor's seconds, and its choice is made from what it has (069)."""
        if not self.searching:
            return [dict(self.vs["team"][i]) for i in brought(self.vs, self.size)], None
        entry = self._ensure_preview(sets, known)
        try:
            while entry["search"].progress()[0] < 1 and time.monotonic() - entry["born"] < self.floor:
                time.sleep(.02)
            result = entry["search"].stop()
        except (Unsupported, rustbin.RustUnavailable) as e:
            raise api.ApiError(str(e)) from None
        finally:
            self._preview = None
        k, contending = previewing.plays(result, seed, self.size)
        top = sorted(range(len(result.cols)), key=lambda j: (-result.cols[j].p, j))[:SHOWN]
        six = self.vs["team"]
        thought = {"iterations": result.iterations, "seconds": result.seconds, "seed": api.SEARCH_SEED, "size": self.size, "known": known, "teams": [sets, six],
                   "top": [{"bring": [six[i]["species"] for i in result.cols[j].bring], "p": result.cols[j].p} for j in top],
                   "played": {"bring": [six[i]["species"] for i in result.cols[k].bring], "p": result.cols[k].p,
                              "contenders": contending}}
        return [dict(six[i]) for i in result.cols[k].bring], thought

    # -- a game

    def teams_for(self, bring, theirs=None):
        """([my sets, then the opponent's], in bring order)."""
        mine = self.team["team"]
        if (not isinstance(bring, list) or len(bring) != self.size or len(set(bring)) != self.size
                or not all(isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(mine) for i in bring)):
            raise api.ApiError(f"bring exactly {self.size} different Pokémon of your {len(mine)}, leads first")
        picked = [dict(mine[i]) for i in bring]
        theirs = theirs if theirs is not None else [dict(self.vs["team"][i]) for i in brought(self.vs, self.size)]
        for spec in theirs:                      # a case may leave some of theirs hurt
            if spec["species"] in (self.case or {}).get("vs_hp", {}):
                spec["hp"] = self.case["vs_hp"][spec["species"]]
        return [picked, theirs]

    def start(self, request):
        seed = request.get("seed", self.seed)
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise api.ApiError("seed must be an integer")
        sets = self.team["team"]
        problems = edit.team_problems(sets, sets) if sets else ["there is no team"]
        if problems:
            raise api.ApiError(problems[0])
        if self.size != BRING and (request.get("closed") or request.get("real")):
            raise api.ApiError("two a side is only played vs Engine")
        self.drop()
        want = (self.case or {}).get("bring")
        if (self.case or {}).get("preplay") and list(request.get("bring") or []) != list(want or []):
            names = [sets[i]["species"] for i in want or []]
            raise api.ApiError(f"this case plays turns for one bring: {', '.join(names)}, in that order")
        if request.get("closed"):
            self._closed_start(request)
            out = self._start_real(seed)
            self.game.closed = True
            return {**out, "vs": self.page_data()["vs"], "game": self.view(0)}
        self._closed_off()
        if request.get("real"):
            return self._start_real(seed)
        theirs, thought = self._engine_bring(sets, seed, self._known(request))
        teams = self.teams_for(request.get("bring"), theirs)
        try:
            from ..engine.recorder import record_start
            opening = cases.build(teams, turn_seed(seed, 0), "the teams", record_start)
        except cases.CaseError as e:
            raise api.ApiError(str(e)) from None
        first = api.start_node(opening)
        snap = first.pop("state")
        self.game = Game(seed, list(request["bring"]), teams, thought, first, snap)
        self._preplay()
        self._open()
        return {"game": self.view(0)}

    def _preplay(self):
        """A case's pre-played turns: each is played from the choices the case gives, with the engine's own, and marked so."""
        g = self.game
        for turn in (self.case or {}).get("preplay", []):
            battle = restore(g.snaps[-1])
            mine, theirs = ([from_dict(d) for d in turn[side]] for side in ("row", "col"))
            seed = turn_seed(g.seed, battle.turn + 1)
            try:
                reply = api.play(battle, mine + theirs, seed, hold=0)
            except ValueError as e:
                raise api.ApiError(f"the case's pre-played turn {battle.turn + 1}: {e}") from None
            if reply["replace"]:
                raise api.ApiError(f"the case's pre-played turn {battle.turn + 1} leaves someone to replace")
            g.nodes.append(self._node(reply, mine={"choices": [c.to_dict() for c in mine], "view": [_view(battle, c) for c in mine]},
                                      engine={"choices": [c.to_dict() for c in theirs], "view": [_view(battle, c) for c in theirs],
                                              "p": None, "contenders": None},
                                      thought=None, reveal=None, analysis=None, hinted=[], preplayed=True))
            g.snaps.append(reply["state"])
            g.record["turns"].append({"turn": battle.turn + 1, "seed": seed, "row": [c.to_dict() for c in mine],
                                      "col": [c.to_dict() for c in theirs], "iterations": 0, "preplayed": True})
            g.locked.append(None)

    def shown_team(self):
        return shown(self.team_path)

    def drop(self):
        """End the game and its search."""
        if self.game and self.game.entry:
            self.game.entry["search"].kill()
        self.game = None

    def new_game(self, request):
        self.drop()
        return {"game": None}

    def load_team(self, request):
        """Load a saved team as one side's six (040). Any open game, and any bring search, ends."""
        side = request.get("side")
        if side not in (0, 1):
            raise api.ApiError("send side 0 (mine) or 1 (theirs)")
        path = saved_team_path(request.get("path"))
        try:
            data = read_team(path)
        except PlayError as e:
            raise api.ApiError(str(e)) from None
        self.drop()
        if self._preview:
            self._preview["search"].kill()
            self._preview = None
        if side == 0:
            self.team_path, self.team = path, data
        else:
            self.vs_path, self.vs, self.vs_file = path, data, data
        return self.start_data()

    def view(self, at):
        g = self.game
        return {"at": at, "nodes": [real.mask_node(n) for n in g.nodes[at:]], "now": self._now(), "seed": g.seed,
                "bring": g.bring, "preview": g.preview, "saved": g.saved, "real": g.real, "lines": self.lines_view(),
                "unseen": self._hidden() if g.real else [[], []],
                "closed": {**self.closed.view(g), "mine": closed.mine_view(g.teams[0])} if self.is_closed else None}

    def _new_game(self, seed, bring, teams, preview, opening, snap):
        return Game(seed, bring, teams, preview, opening, snap)

    def _now(self):
        g = self.game
        if g.ended is not None:
            return {"kind": "over", "winner": g.ended["winner"], "early": True}
        if g.real and g.stage == "leads":
            return {"kind": "leads"}
        if g.nodes[-1]["winner"] is not None or g.nodes[-1]["turn"] >= api.game.MAX_TURNS:
            return {"kind": "over", "winner": g.nodes[-1]["winner"]}
        if g.real and g.owed:
            return self._now_sends()
        if g.waiting is not None:
            return {"kind": "replace", **g.waiting}
        e = g.entry
        if g.real:
            return self._now_record()
        return {"kind": "choose", "menu": e["menu"], "pairs": e["pairs"], "refused": e["refusals"], "eff": e["eff"],
                "unusable": e["unusable"]}

    # -- a turn

    def _open(self):
        """Open the turn the game stands at: a search for my choice, or the question of who comes in."""
        g = self.game
        battle = restore(g.snaps[-1])
        g.entry = g.waiting = None
        if api.over(battle) or g.owed:                  # nothing to search until who came in is said
            return
        waiting = None if g.real else game.waiting_options(battle, 0)      # a real game says who came in with the turn
        if waiting is not None:
            g.waiting = api.replace_view(battle, 0)
            return
        per_slot = [per for _, per in sorted(slot_choices(battle, 0).items())]
        if not per_slot or any(not per for per in per_slot):
            raise api.ApiError("nobody of yours can choose")
        index = [{c: k for k, c in enumerate(per)} for per in per_slot]
        pairs = []
        for ks in itertools.product(*[range(len(per)) for per in per_slot]):
            if refusal(battle, [per_slot[s][k] for s, k in enumerate(ks)]) is None:
                pairs.append(list(ks))
        running = self._start_search(battle, api.SEARCH_SEED)
        legal = {tuple(ks) for ks in pairs}
        g.entry = {"search": running, "search_seed": api.SEARCH_SEED, "eff_of": None, "per_slot": per_slot, "pairs": pairs, "index": index, "turn": battle.turn + 1,
                   "battle": battle, "born": time.monotonic(), "hinted": [],
                   "menu": [[{"choice": c.to_dict(), "view": _view(battle, c)} for c in per] for per in per_slot],
                   "eff": [_effects(battle, 0, slot) for slot, _ in sorted(slot_choices(battle, 0).items())],
                   "unusable": [_unusable(battle, 0, slot) for slot, _ in sorted(slot_choices(battle, 0).items())],
                   "refusals": {",".join(map(str, ks)): refusal(battle, [per_slot[s][k] for s, k in enumerate(ks)])
                                for ks in itertools.product(*[range(len(per)) for per in per_slot]) if ks not in legal}}

    def _start_search(self, battle, seed):
        try:
            sets = self._search_sets(battle)          # a closed-sheet game draws their sets each iteration (029)
            if self.iterations and self.fixed_search:
                return Fixed(battle, self.iterations, self.fixed_search, sets, seed)
            if self.iterations:
                return native.CountedSearch(battle, self.iterations, seed, sets)
            return native.start_slot(battle, budget=MAX_THINK, cap_mb=self.cap_mb, seed=seed, sets=sets)
        except (Unsupported, rustbin.RustUnavailable) as e:
            raise api.ApiError(str(e)) from None

    def research(self, request):
        """The open turn's search again from nothing (046), on the next seed: the same one would only say the same again."""
        entry = self._turn()
        running = self._start_search(entry["battle"], entry["search_seed"] + 1)
        entry["search"].kill()
        entry.update(search=running, search_seed=entry["search_seed"] + 1, born=time.monotonic(), hinted=[])
        return {}

    def _turn(self):
        g = self.game
        if g is None:
            raise api.ApiError("no game is open: start one")
        if g.real and g.stage == "leads":
            raise api.ApiError("say who each side led with first")
        if g.entry is None:
            raise api.ApiError("choose who comes in first" if g.waiting is not None else "no turn is open")
        return g.entry

    def _picked(self, entry, picks):
        """My choices from an option index per slot, or an ApiError that says what is wrong."""
        per_slot = entry["per_slot"]
        if (not isinstance(picks, list) or len(picks) != len(per_slot)
                or not all(isinstance(k, int) and not isinstance(k, bool) for k in picks)):
            raise api.ApiError("choose once for each of your Pokémon")
        if any(not 0 <= k < len(per) for k, per in zip(picks, per_slot)):
            raise api.ApiError("that isn't one of your choices")
        if list(picks) not in entry["pairs"]:
            raise api.ApiError(refusal(entry["battle"], [per[k] for k, per in zip(picks, per_slot)])
                               or "that isn't a legal pair of choices")
        return [per[k] for k, per in zip(picks, per_slot)]

    def _wait_floor(self, entry):
        if self.iterations is None:
            wait = self.floor - (time.monotonic() - entry["born"])
            if wait > 0:
                time.sleep(wait)

    def lock(self, request):
        if self.game is not None and self.game.real:
            raise api.ApiError("a real game has no lock-in: say what happened")
        entry = self._turn()
        g = self.game
        mine = self._picked(entry, request.get("picks"))          # the engine's mix isn't read until this is settled
        running, battle = entry["search"], entry["battle"]
        self._wait_floor(entry)
        try:
            result = running.stop()
        except (Unsupported, rustbin.RustUnavailable) as e:
            raise api.ApiError(str(e)) from None
        shares = [c.p for c in result.cols]
        k, _ = slot.plays(shares, turn_seed(g.seed, entry["turn"]))
        among = slot.contenders(shares)
        total = sum(shares[j] for j in among)
        mix = [{"view": [_view(battle, c) for c in result.cols[j].choices], "p": shares[j], "odds": shares[j] / total, "drawn": 0} for j in among]
        return self._settle({"entry": entry, "result": result, "running": running, "mine": mine, "among": among, "mix": mix}, k)

    @staticmethod
    def _tally(steps, rolls):
        """Count this play of the turn into `rolls`: {user, target: [side, index], species, move, hit, missed} for each
        move that rolled for accuracy, against each of its targets."""
        for step in steps:
            for h in step.get("hits", ()):
                if not h.get("rolled"):
                    continue
                key = {"user": step["user"], "target": h["mon"], "move": step["move"]["move"]}
                row = next((r for r in rolls if all(r[x] == v for x, v in key.items())), None)
                if row is None:
                    looks = [step["board"][s][i]["species"] for s, i in (step["user"], h["mon"])]
                    row = {**key, "species": looks, "hit": 0, "missed": 0}
                    rolls.append(row)
                row["hit" if h["out"] == "hit" else "missed"] += 1

    def _settle(self, locked, k, seed=None):
        """Play the turn that was locked in, the engine's pick being its column `k`. seed: a reroll's dice, else the turn's own."""
        g = self.game
        entry, result, running, mine, among, mix = (locked[x] for x in ("entry", "result", "running", "mine", "among", "mix"))
        battle, seed, contending = entry["battle"], seed or turn_seed(g.seed, entry["turn"]), len(among)
        theirs = result.cols[k].choices
        mix[among.index(k)]["drawn"] += 1               # one list for the turn, however often it is drawn again
        rolls = locked.setdefault("rolls", [])         # and one of how its moves that could miss came out (075)
        reply = api.play(battle, mine + list(theirs), seed, hold=0)
        stopped = {"stop": "you", "nodes": "cap", "budget": "cap", "fixed": "fixed"}[running.stopped_by]
        reveal = self._reveal(battle, result, entry, mine, k)
        node = self._node(reply, mine={"choices": [c.to_dict() for c in mine], "view": [_view(battle, c) for c in mine]},
                          engine={"choices": [c.to_dict() for c in theirs], "view": [_view(battle, c) for c in theirs],
                                  "p": result.cols[k].p, "contenders": contending},
                          thought={"seconds": running.seconds, "iterations": result.iterations, "tree_mb": running.tree_mb,
                                   "stopped_by": stopped},
                          reveal=reveal, analysis={"value": reveal["value"], "best": reveal["best"], "table": reveal["table"]},
                          hinted=list(entry["hinted"]), turn_no=entry["turn"], mix={"options": mix, "played": among.index(k), "rolls": rolls})
        self._tally(node["steps"], rolls)
        g.record["turns"].append({"turn": entry["turn"], "seed": seed, "row": [c.to_dict() for c in mine],
                                  "col": [c.to_dict() for c in theirs], "iterations": result.iterations,
                                  "hints": list(entry["hinted"]), "search_seed": entry["search_seed"]})
        g.locked.append(locked)
        at = len(g.nodes)
        g.nodes.append(node)
        g.snaps.append(reply["state"])
        g.analysis.append(self._analysis(entry, result, running, mine, theirs, k, reveal, node))
        g.entry = None
        if reply["replace"]:
            g.waiting = reply["replace"]
        else:
            self._open()
            self._finish()
        return {"game": self.view(at)}

    def _analysis(self, entry, result, running, mine, theirs, played, reveal, node):
        """What MCTS thought this turn, for the saved game (020)."""
        battle = entry["battle"]
        top = lambda pairs: [[saved.label([_view(battle, c) for c in pairs[j].choices]), pairs[j].p]
                             for j in sorted(range(len(pairs)), key=lambda j: (-pairs[j].p, j))[:3]]
        best = reveal["best"]
        row = reveal["yours"]
        return {"turn": entry["turn"], "value": result.value, "iterations": result.iterations, "seconds": running.seconds,
                "stopped_by": node["thought"]["stopped_by"], "played_p": node["engine"]["p"], "p1": top(result.rows),
                "p2": top(result.cols), "played": saved.label(node["engine"]["view"]),
                "mine": ({"p": next(r.p for r in result.rows if r.choices == mine), "score": row["score"]} if row else None),
                "mine_label": saved.label(node["mine"]["view"]),
                "best": {"label": saved.label(best["view"]), "score": best["score"]} if best else None,
                "table": reveal["table"]}

    def _finish(self):
        """When the game has ended, write it to runs/play."""
        g = self.game
        last = g.nodes[-1]
        if g.saved is None and (last["winner"] is not None or last["turn"] >= api.game.MAX_TURNS):
            g.saved = saved.save(self, g)

    def replace(self, request):
        """Send in my pick (and the engine's waiting replacements, in the order the game sends them)."""
        g = self.game
        if g is None or g.waiting is None:
            raise api.ApiError("nobody is waiting to come in")
        pick = request.get("pick")
        if isinstance(pick, bool) or not isinstance(pick, int) or not 0 <= pick < len(g.waiting["options"]):
            raise api.ApiError("send the pick as an index into the options")
        chosen = g.waiting["options"][pick]
        reply = api.replace(restore(g.snaps[-1]), 0, chosen["pick"])
        last = g.nodes[-1]
        last.update(board=reply["after"], field=reply["field"], winner=reply["winner"], turn=reply["turn"],
                    log=last["log"] + reply["log"],
                    replaced={"view": chosen["view"], "before": reply["before"], "arena_before": reply["arena_before"],
                              "steps": reply["steps"], "log": reply["log"]})
        g.snaps[-1] = reply["state"]
        g.record["turns"][-1]["replace"] = chosen["pick"]
        g.waiting = None
        self._open()
        self._finish()
        return {"game": self.view(len(g.nodes) - 1)}

    @staticmethod
    def _node(reply, **extra):
        """A state as the page holds it. The engine's own state stays here."""
        out = {"board": reply["after"], "field": reply["field"], "before": reply["before"],
               "arena_before": reply["arena_before"], "steps": reply["steps"], "log": reply["log"],
               "winner": reply["winner"], "turn": reply["turn"]}
        out.update(extra)
        return out

    def _read(self, entry):
        self._wait_floor(entry)
        try:
            return entry["search"].peek()
        except (Unsupported, rustbin.RustUnavailable) as e:
            raise api.ApiError(str(e)) from None

    def hint(self, request):
        """The running search as it stands, for me: up to six of the pairs it tried for my side, biggest share first, each
        with its share and its score, the best reply among them, and the turn's Matrix as it stands. The search runs on,
        exactly as it was. The engine's own pairs are in the Matrix only."""
        entry = self._turn()
        result, stopped_by, seconds = self._read(entry)
        entry["hinted"].append(result.iterations)
        order = self._top(result.rows)
        options = self._rows(result, entry, order)
        for row in options:
            row["picks"] = row["combo"]
        return {"iterations": result.iterations, "seconds": seconds, "stopped_by": stopped_by, "value": result.value,
                "options": options, "best": self._best(result.rows, order),
                "table": self._table(entry["battle"], result)}

    def value(self, request):
        """The open turn's running search, for the bar: the value from my side, how far it has got, the Matrix, and the
        best reply. It counts as no hint. {live: true} reads a fixed count on its way (070): `of` is the count, and until
        SHOW_FROM iterations there is no value and no Matrix yet."""
        entry, running = self._turn(), None
        if request.get("live") and isinstance(entry["search"], native.CountedSearch):
            try:
                running = entry["search"].progress()
            except (Unsupported, rustbin.RustUnavailable) as e:
                raise api.ApiError(str(e)) from None
            if running[1] == "peek" and running[0].iterations < SHOW_FROM:
                return {"value": None, "iterations": running[0].iterations, "of": self.iterations, "seconds": running[2],
                        "stopped_by": "peek", "table": None, "best": None}
        result, stopped_by, seconds = running or self._read(entry)
        order = self._top(result.rows)
        best = self._best(result.rows, order)
        table = self._table(entry["battle"], result)
        if self.game.real:
            table = real.mask_table(table, self.game.unseen)
        return {"value": result.value, "iterations": result.iterations, "of": self.iterations, "seconds": seconds,
                "stopped_by": stopped_by, "table": table,
                "best": {"view": table["rows"][best]["view"]} if best is not None else None}

    def play_on(self, request):
        """A cell of the matrix, played on (049): {row, col: each side's choices, view: a past turn's place among the turns,
        or null for the open one}. A watched game's (077) is played on with the stand-ins, and `guesses` names those of each
        side not seen yet."""
        g = self.game
        if g is None:
            raise api.ApiError("no game is open: start one")
        at = request.get("view")
        if at is None:
            battle = self._turn()["battle"]
        else:
            played = [k for k, n in enumerate(g.nodes) if n.get("mine")]
            if isinstance(at, bool) or not isinstance(at, int) or not 0 <= at < len(played):
                raise api.ApiError("no such turn")
            battle = restore(g.snaps[played[at] - 1])
        pair, sets = [], self._search_sets(battle)
        for side, name in enumerate(("row", "col")):
            try:
                chosen = [from_dict(c) for c in request[name]]
            except (KeyError, TypeError, ValueError, AttributeError):
                raise api.ApiError(f"send {name}: a choice for each slot") from None
            if side and sets:                        # a closed sheet's column may be of a set its stand-in doesn't have
                battle = playon.dressed(battle, chosen, sets, random.Random(0))
            legal = [per for _, per in sorted(slot_choices(battle, side).items())]
            if len(chosen) != len(legal) or any(c not in per for c, per in zip(chosen, legal)) or refusal(battle, chosen):
                raise api.ApiError("that isn't a legal pair of choices")
            pair.append(chosen)
        self.playing_on = me = object()
        out = playon.play_on(battle, *pair, _view, stopped=lambda: self.playing_on is not me, sets=sets)
        out["drawn"] = bool(sets)
        out["guesses"] = [[species_name(battle.sides[s].team[i].species) for i in sorted(g.unseen[s])] for s in (0, 1)]
        if g.real:                                   # HP in percent, as on the rest of its page (024)
            for game in out["games"]:
                for turn in game["turns"]:
                    turn["steps"] = [real.percent_step(st) for st in turn["steps"]]
        return out

    @staticmethod
    def _top(pairs, most=SHOWN):
        """The pairs shown: the ones the search tried, biggest share first (the search's order breaks a tie), at most `most`."""
        return sorted((i for i, p in enumerate(pairs) if p.n), key=lambda i: (-pairs[i].p, i))[:most]

    @staticmethod
    def _best(rows, order):
        """The best reply: the highest score of the pairs shown, then the higher share, then the search's order. Its
        position in `order`; None when nothing was tried."""
        if not order:
            return None
        return max(range(len(order)), key=lambda k: (rows[order[k]].score, rows[order[k]].p, -order[k]))

    @staticmethod
    def _rows(result, entry, order):
        out = []
        for i in order:
            pair = result.rows[i]
            out.append({"combo": [entry["index"][s][c] for s, c in enumerate(pair.choices)],
                        "choices": [c.to_dict() for c in pair.choices], "p": pair.p, "score": pair.score})
        return out

    @staticmethod
    def _table(battle, result, mine=None, played=None, most=TABLED):
        """The turn's Matrix: my rows against its columns, biggest share first, at most `most` of
        each; the mean result and the tries of each cell, and where my pick's row and its played column sit (added at the
        end when they fall outside). `tried` counts every pair the search tried, each side."""
        ranked = Play._top(result.rows, most)
        rows = ranked + ([mine] if mine is not None and mine not in ranked else [])
        top = Play._top(result.cols, most)
        cols = top + ([played] if played is not None and played not in top else [])

        def mean(i, j):
            n, total = result.cells.get((i, j), (0, 0.0))
            return total / n if n else None

        def shown(pair):
            out = {"choices": [c.to_dict() for c in pair.choices], "view": [_view(battle, c) for c in pair.choices],
                   "p": pair.p}
            if pair.in_set is not None:
                out["in_set"] = pair.in_set
            return out
        return {"value": result.value,
                "rows": [{**shown(result.rows[i]), "score": result.rows[i].score} for i in rows],
                "cols": [shown(result.cols[j]) for j in cols],
                "cells": [[mean(i, j) for j in cols] for i in rows],
                "tried": [sum(1 for p in pairs if p.n) for pairs in (result.rows, result.cols)],
                "tries": [[result.cells.get((i, j), (0, 0.0))[0] for j in cols] for i in rows],
                "played": {"row": rows.index(mine) if mine is not None else None,
                           "col": cols.index(played) if played is not None else None}}

    def _reveal(self, battle, result, entry, mine, played):
        """What MCTS thought, once the turn is locked: its mix, my pick's score, the best reply among my shown rows, and
        the Matrix."""
        order = self._top(result.rows)
        row = next((i for i, r in enumerate(result.rows) if mine is not None and _same(r.choices, mine)), None)
        top = sorted(range(len(result.cols)), key=lambda j: (-result.cols[j].p, j))[:LISTED]
        shown = top if played is None or played in top else top + [played]
        options = [{"choices": [c.to_dict() for c in result.cols[j].choices],
                    "view": [_view(battle, c) for c in result.cols[j].choices], "p": result.cols[j].p, "played": j == played}
                   for j in shown]
        best = self._best(result.rows, order)
        best_row = result.rows[order[best]] if best is not None else None
        return {"value": result.value, "options": options,
                "yours": {"score": result.rows[row].score} if row is not None and result.rows[row].n else None,
                "best": {"choices": [c.to_dict() for c in best_row.choices], "view": [_view(battle, c) for c in best_row.choices],
                         "score": best_row.score} if best_row else None,
                "table": self._table(battle, result, row, played, KEPT)}

    # -- the endpoints

    def start_data(self):
        """What a page starts from: the page data, and the game if one is open."""
        data = self.page_data()
        data["game"] = self.view(0) if self.game else None
        return data

    def post(self, path, request):
        name = path[len("/api/play/"):] if path.startswith("/api/play/") else None
        if name == "new":
            return self.new_game(request)
        if name == "download":                   # the game so far, as a file (043)
            return saved.download(self)
        if name == "species":                    # the closed sheet's start screen: a typed species' usual set (027)
            if not isinstance(request.get("name"), str):
                raise api.ApiError("send a species name")
            return closed.preview(request["name"])
        if name == "team":                       # Load a saved team… (040)
            return self.load_team(request)
        if name == "lead-search":                # the closed sheet's start screen: my best bring against their six (035)
            return self.lead_search(request)
        if name in ("preview", "start", "lock", "replace", "hint", "value", "research", "play_on", "go_back", "take_line", "reroll", "leads", "reveal", "release", "reopen", "finish", "send", "expect", "record", "seen", "illusion", "trace", "relead", "unsend"):
            reply = getattr(self, name)(request)
            if name in ("record", "send", "reopen", "trace", "unsend") and self.is_closed:
                reply = self._closed_after(name, request, reply)
            if self.entered_dir and self.is_closed and not self.case and name not in ("expect", "hint", "value", "play_on"):
                try:                                     # their six, with what they have shown (052)
                    if entered.keep(self.closed, self.game, self.entered_dir):
                        reply = {**reply, "entered": entered.listed(self.entered_dir)}
                except OSError as e:
                    print(f"couldn't keep the team you entered: {e}", file=sys.stderr)      # the game goes on
            return reply
        return None


def replay(record, search=native.solve_slot):
    """A finished game's record played again. record: {seed, teams: [my sets, theirs] in bring order, turns: [{row, col,
    iterations}]}. Yields (the turn's step reply, the search's result) for each turn: the same turns, and each search
    rerun at the iterations it reached gives the same mix."""
    thought = record.get("preview")
    if thought:                                  # the engine's bring, searched again at its count, must be the same four
        again = previewing.solve_preview(*thought["teams"], iterations=thought["iterations"], seed=thought["seed"],
                                         size=thought.get("size", BRING), known=thought.get("known"))
        k, _ = previewing.plays(again, record["seed"], thought.get("size", BRING))
        six = thought["teams"][1]
        if [six[i]["species"] for i in again.cols[k].bring] != thought["played"]["bring"]:
            raise ValueError("the engine's bring has drifted: searched again, it brings other Pokémon")
    opening, _ = real.open_recorded(record["teams"], turn_seed(record["seed"], 0), record.get("told"), "the record")
    battle = opening.battle
    for turn in record["turns"]:
        result = None if turn.get("preplayed") else search(battle, iterations=turn["iterations"], seed=turn.get("search_seed", api.SEARCH_SEED))
        reply = real.play_recorded(battle, turn, turn["seed"])          # a rerolled turn has dice of its own (075)
        if reply.get("replace") is not None:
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
        if seed == "random":                     # new dice each run (073); the game's record keeps the seed
            seed = random.randint(1, RANDOM_SEEDS)
        mine = {"name": data.get("team_name"), "team": data["team"],
                "bring": [data["team"][i]["species"] for i in data["bring"]] if data.get("bring") else None}
        vs_path = find_team(data["vs"])
        think = {**think, "iterations": data.get("think_iterations"), "preview_iterations": data.get("preview_iterations"),
                 "preview": 0, "size": data.get("bring_size", think.get("size", BRING))}
        if think["size"] not in BRINGS:
            raise PlayError(f"{case}: 'bring_size' is 2 or 4")
        return Play(cases.CASES / f"{data['_name']}.json", mine, vs_path, read_team(vs_path), seed, case=data, **think)
    path = Path(team_arg)
    if not path.is_file():
        raise PlayError(f"{path}: no such team file")
    vs_path = find_team(vs) if vs else draw_team(seed)
    return Play(path, read_team(path), vs_path, read_team(vs_path), seed, **think)
