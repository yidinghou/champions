"""A real game (spec 021): the opponent is a person, so after I lock in I say what happened, in the order it happened, and
the engine replays that, forced. This is the server's half: what is asked, and what the engine makes of what I said."""
from __future__ import annotations

from ..engine import arena, labels
from ..engine import told as told_marks
from ..engine.actions import Move, Switch, from_dict
from ..engine.effects_table import move_effects
from ..engine.replay import restore
from ..engine.rng import TellingRng
from ..engine.teams import moves_data
from ..engine.turn import move_priority
from ..solver.actions import refusal, slot_choices
from . import api, cases

MASK = {"name": "?", "species": "?", "moves": [], "item": None, "ability": "", "types": [], "set": None, "effects": [],
        "boosts": {}, "status": None, "hp": 1, "max": 1}


def masked(board, unseen):
    """A board with their unseen Pokémon shown as '?': the engine's guess is never on the page."""
    if not unseen:
        return board
    out = [list(side) for side in board]
    for i in unseen:
        if i < len(out[1]):
            out[1][i] = {**out[1][i], **MASK, "active": out[1][i].get("active", False), "slot": out[1][i].get("slot")}
    return out


def mask_node(node):
    unseen = node.get("unseen")
    if not unseen:
        return node
    out = dict(node)
    for key in ("board", "before"):
        if node.get(key) is not None:
            out[key] = masked(node[key], unseen)
    out["steps"] = [{**st, "board": masked(st["board"], unseen)} if st.get("board") else st for st in node.get("steps", [])]
    if node.get("replaced"):
        rep = node["replaced"]
        out["replaced"] = {**rep, "before": masked(rep["before"], unseen),
                           "steps": [{**st, "board": masked(st["board"], unseen)} if st.get("board") else st for st in rep["steps"]]}
    return out


def play_recorded(battle, turn, seed):
    """One recorded turn played again: the choices of both sides, and for a real game's turn what I told (its dice, the
    order it happened in and who was sent in). Returns the step reply."""
    choices = [from_dict(d) for d in turn["row"]] + [from_dict(d) for d in turn["col"]]
    for c in choices:                                      # a release's aim was told when it hit: the charge is held there
        mon = battle.mon(c.side, c.slot)
        if c.side == 1 and isinstance(c, Move) and mon is not None and "charging" in mon.volatiles and c.target:
            mon.volatiles["charging"]["target"] = list(c.target)
    told = turn.get("real")
    if not told:
        return api.play(battle, choices, seed, hold=0)
    return api.play(battle, choices, seed, hold=0, rng=TellingRng(told["told"]),
                    order=[tuple(o) for o in told["order"]] or None,
                    sends={int(k): v for k, v in told["sends"].items()}, fixes=told.get("fixes", {}))


CARD_FIELDS = ("hp", "status", "boosts", "item", "confused")


def _fixes(battle, said):
    """My corrections from a record body, checked: {action key: {"side:index": fields}}, or an ApiError in words."""
    def bad(what):
        raise api.ApiError(f"a correction {what}")

    def whole(v, low, high):
        return isinstance(v, int) and not isinstance(v, bool) and low <= v <= high

    said = said or {}
    if not isinstance(said, dict):
        bad("is a map from an action to the Pokémon it changed")
    refs = {f"{s}:{i}": m for s, side in enumerate(battle.sides) for i, m in enumerate(side.team)}
    for key, fix in said.items():
        if key != "end" and key not in ("0,0", "0,1", "1,0", "1,1"):
            bad(f"belongs to an action, not '{key}'")
        if not isinstance(fix, dict):
            bad("is a map from a Pokémon to what it shows")
        for ref, f in fix.items():
            if ref not in refs or not isinstance(f, dict):
                bad(f"names a Pokémon in the game, not '{ref}'")
            for name, v in f.items():
                if name == "hp" and whole(v, 0, 10 ** 4):
                    continue
                if name == "status" and (v is None or v in told_marks.STATUSES):
                    continue
                if name == "boosts" and isinstance(v, dict) and all(k in told_marks.STATS and whole(n, -6, 6) for k, n in v.items()):
                    continue
                if name == "item" and v is False:
                    continue
                if name == "confused" and isinstance(v, bool):
                    continue
                bad(f"can't set {name} to {v!r}")
    return said


def _can(card, mons):
    """Mark each Pokémon on a card with what this action can have done to it: `hurt` (its HP is worth asking about) and
    `can` {status [], stats {stat: stages}, confused, item}: the move's own effects on those it reached, and whatever did
    change."""
    by_ref = {f"p{int(k[0]) + 1}:{v['species']}": k for k, v in card["after"].items()}
    used = next(((by_ref.get(mon), move) for kind, mon, move in card["marks"] if kind == "move"), None)
    user, move = used or (None, None)
    reached = {by_ref.get(mon) for kind, mon, _ in card["marks"] if kind == "hit"}
    reached -= {by_ref.get(mon) for kind, mon, _ in card["marks"] if kind in ("missed", "protected", "immune")}
    fx = move_effects(move) if move else {}
    damaging = bool(move) and moves_data()[move]["category"] != "Status"
    secondary = [x for x in fx.get("secondary", []) if not x.get("self")]
    statuses = [x["status"] for x in secondary if "status" in x] + [s for x in secondary for s in x.get("status_one_of", [])]
    statuses += [fx["status"]] if fx.get("status") else []
    drops = dict(fx.get("target_boost", {}))
    for x in secondary:
        drops.update(x.get("boost", {}))
    confuses = fx.get("volatile") == "confusion" or any(x.get("volatile") == "confusion" for x in secondary)
    for m in mons:
        ref, was = m["ref"], m["was"]
        hit, own = ref in reached and ref != user, ref == user
        can = {"status": list(statuses) if hit else [], "stats": dict(drops) if hit else {},
               "confused": hit and confuses, "item": hit and bool(fx.get("knock_off")) and bool(was["item"])}
        if own:
            can["stats"].update(fx.get("self_drop", {}))
        for seen in (m["engine"], m):                                   # what the engine had change, and what I set
            if seen["status"] != was["status"] and (seen["status"] or was["status"]) not in can["status"]:
                can["status"].append(seen["status"] or was["status"])
            for stat, n in seen["boosts"].items():
                if n != was["boosts"][stat]:
                    can["stats"][stat] = n - was["boosts"][stat]
            can["confused"] = can["confused"] or seen["confused"] != was["confused"]
            can["item"] = can["item"] or (bool(was["item"]) and not seen["item"])
        if own and any(k.startswith("able|") for k in card["draws"]):          # waking to move was already answered
            can["status"] = [s for s in can["status"] if not (s in ("slp", "frz") and not m["status"])]
        if not m["hp"]:                                  # nothing more happens to one that fainted
            can = {"status": [], "stats": {}, "confused": False, "item": False}
        m["can"] = can
        m["hurt"] = (hit and damaging) or m["engine"]["hp"] != was["hp"] or m["hp"] != was["hp"]


def _stand_in(battle, options):
    """What an unsaid move of theirs plays as: one of normal priority, so the order the engine suggests goes by Speed."""
    for c in options:
        if isinstance(c, Move) and not c.mega and not starts_charge(battle, c) and moves_data()[c.move]["category"] != "Status" \
                and move_priority(battle, battle.mon(c.side, c.slot), c.move) == 0:
            return c
    return options[0]


def _after(card, draw):
    """A die that belongs with an action's after effects says what it does (`after`) and to whom (`on`)."""
    base = draw["key"].split("|")[0].split(":")[0]
    move = next((m for kind, _, m in card["marks"] if kind == "move"), None)
    effects = move_effects(move).get("secondary", []) if move else []
    if base == "flamebody":
        return {**draw, "after": "Burned by Flame Body", "on": draw["user"], "instead": "status"}
    if base == "secondary" and any(x.get("self") for x in effects):
        return {**draw, "after": "All stats +1", "on": draw["user"], "instead": "stats"}
    if base == "secondary" and any(x.get("volatile") == "flinch" for x in effects):
        return {**draw, "after": "Flinched", "on": draw["target"]}
    return draw


def starts_charge(battle, choice):
    """Does this choice start a charge now: a charge move, not the release of one, that this weather doesn't skip?"""
    if not isinstance(choice, Move):
        return False
    user = battle.mon(choice.side, choice.slot)
    entry = move_effects(choice.move).get("charge")
    if not entry or "charging" in user.volatiles:
        return False
    return not (entry.get("skip") and arena.weather_for(battle, user) == entry["skip"])


def releases(battle, side=1):
    """[(slot, mon)] of `side` releasing a charge this turn."""
    return [(slot, m) for slot, m in battle.sides[side].alive_active() if "charging" in m.volatiles]


class RealMixin:
    """The real-game half of `Play`."""

    # -- start: who they led with

    def _start_real(self, request, seed):
        sets = self.team["team"]
        teams = self.teams_for(request.get("bring"), [])
        g = self._new_game(seed, list(request["bring"]), teams, None, None, None)
        g.real, g.stage = True, "leads"
        self.game = g
        return {"game": self.view(0)}

    def leads(self, request):
        g = self.game
        if g is None or not g.real or g.stage != "leads":
            raise api.ApiError("no game is waiting for their leads")
        six = self.vs["team"]
        picked = request.get("leads")
        if (not isinstance(picked, list) or len(picked) != 2 or len(set(picked)) != 2
                or not all(isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(six) for i in picked)):
            raise api.ApiError("say which two they led with")
        guess = [i for i in [*self._file_bring(), *range(len(six))] if i not in picked]
        bring = [*picked, *dict.fromkeys(guess)][:4]
        g.vs_bring, g.unseen, g.stage = bring, {2, 3}, "play"
        g.teams[1] = [dict(six[i]) for i in bring]
        for spec in g.teams[1]:
            if spec["species"] in (self.case or {}).get("vs_hp", {}):
                spec["hp"] = self.case["vs_hp"][spec["species"]]
        g.record["teams"] = g.teams
        try:
            from ..engine.recorder import record_start
            opening = cases.build(g.teams, self._turn_seed(g.seed, 0), "the teams", record_start)
        except cases.CaseError as e:
            raise api.ApiError(str(e)) from None
        first = api.start_node(opening)
        g.snaps.append(first.pop("state"))
        first["unseen"] = sorted(g.unseen)
        g.nodes.append(first)
        self._open()
        return {"game": self.view(0)}

    def _file_bring(self):
        from .play import brought
        return brought(self.vs)

    # -- the turn: lock in plays nothing

    def _lock_real(self, request):
        g = self.game
        entry = self._turn()
        if g.pending is not None:
            raise api.ApiError("the turn is being recorded: unlock it to change your picks")
        g.pending = self._picked(entry, request.get("picks"))
        return {"game": self.view(len(g.nodes) - 1)}

    def unlock(self, request):
        g = self.game
        if g is None or g.pending is None:
            raise api.ApiError("nothing is locked in")
        g.pending = None
        return {"game": self.view(len(g.nodes) - 1)}

    def _theirs(self, battle):
        """Their options per active slot as the record offers them: a switch to a Pokémon of theirs not seen yet is one
        option, 'a Pokémon not seen yet', so the guess behind it never shows."""
        from .play import _view
        g = self.game
        per = [per for _, per in sorted(slot_choices(battle, 1).items())]
        menu = []
        for options in per:
            seen, out = set(), []
            for c in options:
                if starts_charge(battle, c):                    # nobody sees where it is aimed: one option, with no target
                    key = ("charge", c.move, c.mega)
                    if key in seen:
                        continue
                    seen.add(key)
                    out.append({"choice": c.to_dict(), "view": {**_view(battle, c), "target": None, "target_side": None,
                                                                "target_species": None, "charges": True}})
                    continue
                if isinstance(c, Move) and c.pivot_to in g.unseen:          # a pivot sending in one not seen: one option
                    key = ("pivot", c.move, c.target, c.mega)
                    if key in seen:
                        continue
                    seen.add(key)
                    out.append({"choice": c.to_dict(), "view": {**_view(battle, c), "pivot": "a Pokémon not seen yet", "pivot_to": None}})
                    continue
                if isinstance(c, Switch) and c.to in g.unseen:
                    if "unseen" in seen:
                        continue
                    seen.add("unseen")
                    out.append({"choice": c.to_dict(), "view": {**_view(battle, c), "switch": "a Pokémon not seen yet", "to": "?",
                                                                "unseen": True}})
                    continue
                out.append({"choice": c.to_dict(), "view": _view(battle, c)})
            menu.append(out)
        return per, menu

    def _now_record(self):
        g = self.game
        battle = restore(g.snaps[-1])
        per, menu = self._theirs(battle)
        from .play import _view
        return {"kind": "record", "picks": [_view(battle, c) for c in g.pending], "menu": menu,
                "slots": [sorted(slot_choices(battle, 1))[i] for i in range(len(per))],
                "mine": [c.to_dict() for c in g.pending]}

    # -- what I said, and what the engine makes of it

    def _said(self, request):
        """(their choices, the told draws, the order, the sends) from a record body, or an ApiError in words."""
        g = self.game
        if g is None or g.pending is None:
            raise api.ApiError("lock in your picks first")
        battle = restore(g.snaps[-1])
        per, menu = self._theirs(battle)
        said = request.get("theirs") or [None] * len(per)
        if not isinstance(said, list) or len(said) != len(per):
            raise api.ApiError("say what each of theirs used, or leave it out")
        mega = request.get("mega") or {}
        theirs = []
        for s, k in enumerate(said):
            options = per[s]
            if k is None or not isinstance(k, int) or isinstance(k, bool) or not 0 <= k < len(menu[s]):
                theirs.append(_stand_in(battle, options))        # a move of theirs not said plays as a stand-in
                continue
            choice = from_dict(menu[s][k]["choice"])
            if isinstance(choice, Move) and mega.get(str(s)):
                choice = Move(choice.side, choice.slot, choice.move, choice.target, mega=True, pivot_to=choice.pivot_to)
            theirs.append(choice)
        told = request.get("told") or {}
        if not isinstance(told, dict):
            raise api.ApiError("told is a map of what happened")
        for key in told:
            if key.startswith("aim|") and not (key[4:].isdigit() and told[key] in (0, 1)):
                raise api.ApiError(f"{key}: an aim is told as my slot, 0 or 1")
        order = [tuple(o) for o in request.get("order") or []]
        sends = {int(k): v for k, v in (request.get("sends") or {}).items()}
        return battle, theirs, told, order, sends, _fixes(battle, request.get("fixes"))

    def _aims(self, battle, theirs, told):
        """The aim of each release of theirs with two of mine to choose from: the choice's target and the charge's own are set to
        the aim I told (the left one until I do). Returns the aim draws for the page."""
        mine = [slot for slot, _ in battle.sides[0].alive_active()]
        draws = []
        if len(mine) < 2:
            return draws
        for slot, m in releases(battle):
            aim = int(told.get(f"aim|{slot}", mine[0]))
            m.volatiles["charging"]["target"] = [0, aim]
            for k, c in enumerate(theirs):
                if isinstance(c, Move) and c.slot == slot:
                    theirs[k] = Move(c.side, c.slot, c.move, (0, aim), mega=c.mega, pivot_to=c.pivot_to)
            from .play import species_name
            draws.append({"key": f"aim|{slot}", "user": m.ref, "target": None, "kind": "pick", "text": "Aimed at", "value": aim,
                          "told": f"aim|{slot}" in told,
                          "options": [{"slot": sl, "name": species_name(battle.sides[0].mon_at(sl).species)} for sl in mine]})
        return draws

    def _run(self, request):
        g = self.game
        battle, theirs, told, order, sends, fixes = self._said(request)
        aims = self._aims(battle, theirs, told)
        rng = TellingRng({k: v for k, v in told.items() if not k.startswith("aim|")})
        seed = self._turn_seed(g.seed, battle.turn + 1)
        try:
            reply = api.play(battle, list(g.pending) + theirs, seed, hold=0, rng=rng, order=order or None, sends=sends,
                             fixes=fixes)
        except ValueError as e:
            raise api.ApiError(str(e)) from None
        rng.draws[:0] = aims
        return battle, theirs, rng, order, sends, fixes, reply

    def expect(self, request):
        """The turn as said so far, without playing it: what the engine has happen, in the order it happens."""
        g = self.game
        battle, theirs, rng, order, sends, _, reply = self._run(request)
        slot_of = lambda side, idx: reply["before"][side][idx].get("slot")
        acted = [{"side": s["user"][0], "mon": s["user"][1], "slot": slot_of(*s["user"]), "move": s["move"]["move"]}
                 for s in reply["steps"] if s.get("k") == "move"]
        rolls = self._rolls(request, rng)
        return {"order": acted, "draws": rng.draws, "rolls": rolls, "steps": reply["steps"], "before": reply["before"],
                "arena_before": reply["arena_before"], "board": masked(reply["after"], g.unseen), "log": reply["log"],
                "winner": reply["winner"], "sends": reply.get("sends", []), "first_out": self._first_out(battle, reply),
                "cards": [self._card(c, rng) for c in reply["cards"]]}

    def _card(self, card, rng):
        """One action's card: its draws, its log lines and the field's Pokémon as it left them. `was` is before the action,
        `engine` what the engine had before my corrections; a guess of theirs not seen yet is '?'."""
        from .play import species_name
        unseen = self.game.unseen
        draws = [d for d in rng.draws if d["key"] in card["draws"]]
        choice = card["choice"]
        if choice is not None and choice.side == 1:                      # the aim of a release is asked on its card
            draws = [d for d in rng.draws if d["key"] == f"aim|{choice.slot}"] + draws
        mons, hidden = [], []
        for ref, now in card["after"].items():
            side, idx = (int(x) for x in ref.split(":"))
            was = card["before"][ref]
            if now["slot"] is None:                                      # on the bench, or switched out by this action
                continue
            guess = side == 1 and idx in unseen
            if guess:
                hidden.append(species_name(now["species"]))
            engine = card["engine"][ref]
            mons.append({**now, "ref": ref, "side": side, "name": "?" if guess else species_name(now["species"]),
                         "species": "?" if guess else now["species"], "item": None if guess else now["item"],
                         "was": {k: was[k] for k in CARD_FIELDS},
                         "engine": {k: engine[k] for k in CARD_FIELDS}})
        _can(card, mons)
        draws = [_after(card, d) for d in draws]
        lines = card["lines"]
        for name in hidden:
            lines = [line.replace(name, "?") for line in lines]
        return {"key": card["key"], "draws": draws, "lines": lines, "confused": labels.EFFECT_NAMES["confusion"],
                "mons": sorted(mons, key=lambda m: (m["side"], m["slot"]))}

    def _rolls(self, request, rng):
        """For the damage roll the page asks about (`slider`: its key), what each of the 16 rolls leaves its target with: the
        slider's stops."""
        key = request.get("slider")
        draw = next((d for d in rng.draws if d["key"] == key and d["kind"] == "roll"), None)
        if draw is None:
            return None
        out = []
        for roll in range(85, 101):
            told = {**(request.get("told") or {}), key: roll}
            *_, reply = self._run({**request, "told": told, "slider": None})
            after = restore(reply["state"])
            mon = next((m for side in after.sides for m in side.team if m.ref == draw["target"]), None)
            out.append({"roll": roll, "hp": mon.hp if mon else None, "max": mon.max_hp if mon else None})
        return out

    def _their_view(self, battle, choice):
        """How their choice reads: a charge that starts this turn has no target, since nobody sees where it is aimed."""
        from .play import _view
        view = _view(battle, choice)
        if starts_charge(battle, choice):
            view.update(target=None, target_side=None, target_species=None, charges=True)
        return view

    def _first_out(self, battle, reply):
        """Their Pokémon not seen before that came onto the field this turn: [{team index, slot}]."""
        g = self.game
        out = []
        for idx in sorted(g.unseen):
            if idx < len(reply["after"][1]) and reply["after"][1][idx].get("active"):
                out.append({"team": idx, "slot": reply["after"][1][idx].get("slot")})
        return out

    def record(self, request):
        """Done: the turn is played as said, and the next one opens."""
        g = self.game
        battle, theirs, rng, order, sends, fixes, reply = self._run(request)
        entry = g.entry
        from .play import _view, turn_seed
        running = entry["search"]
        self._wait_floor(entry)
        result = running.stop()
        mine = g.pending
        col = next((j for j, c in enumerate(result.cols) if list(c.choices) == list(theirs)), None)
        reveal = self._reveal(entry["battle"], result, entry, mine, col)
        stopped = {"stop": "you", "nodes": "cap", "budget": "cap", "fixed": "fixed"}[running.stopped_by]
        seen = [i for i in sorted(g.unseen) if reply["after"][1][i].get("active")]
        g.unseen -= set(seen)
        node = self._node(reply, mine={"choices": [c.to_dict() for c in mine], "view": [_view(battle, c) for c in mine]},
                          engine={"choices": [c.to_dict() for c in theirs],
                                  "view": [self._their_view(battle, c) for c in theirs],
                                  "p": result.cols[col].p if col is not None else None, "contenders": None,
                                  "real": True, "moved": col is not None},
                          thought={"seconds": running.seconds, "iterations": result.iterations, "tree_mb": running.tree_mb,
                                   "stopped_by": stopped},
                          reveal=reveal, analysis={"value": reveal["value"], "best": reveal["best"], "table": reveal["table"]},
                          hinted=list(entry["hinted"]), unseen=sorted(g.unseen))
        g.record["turns"].append({"turn": entry["turn"], "seed": reply["seed"], "row": [c.to_dict() for c in mine],
                                  "col": [c.to_dict() for c in theirs], "iterations": result.iterations,
                                  "hints": list(entry["hinted"]),
                                  "real": {"told": rng.told, "order": [list(o) for o in order], "sends": {str(k): v for k, v in sends.items()},
                                           "unseen": sorted(g.unseen), "fixes": fixes}})
        g.analysis.append(self._analysis(entry, result, running, mine, theirs, col if col is not None else 0, reveal, node))
        at = len(g.nodes)
        g.nodes.append(node)
        g.snaps.append(reply["state"])
        g.entry = g.pending = None
        if reply["replace"]:
            g.waiting = reply["replace"]
        else:
            self._open()
            self._finish()
        return {"game": self.view(at)}

    def reveal(self, request):
        """One of theirs not among the four takes the place of the last guess never seen, and the turn opens again on it."""
        g = self.game
        if g is None or not g.real or g.stage != "play":
            raise api.ApiError("no real game is open")
        if not g.unseen:
            raise api.ApiError("all four of theirs are known")
        species = request.get("species")
        six = self.vs["team"]
        names = [s["species"] for s in six]
        if species not in names:
            raise api.ApiError("that isn't one of their six")
        placed = [g.teams[1][i]["species"] for i in range(len(g.teams[1]))]
        if species in placed:
            if any(g.teams[1][i]["species"] == species for i in g.unseen):
                g.unseen = {i for i in g.unseen if g.teams[1][i]["species"] != species} | set()
                return {"game": self.view(len(g.nodes) - 1)}          # it was the guess: now known
            raise api.ApiError(f"{species} has already been seen")
        last = max(g.unseen)
        g.teams[1][last] = dict(six[names.index(species)])
        g.unseen.discard(last)
        self._rebuild()
        return {"game": self.view(0)}

    def _rebuild(self):
        """Play the record again from the opening with the teams as they now are: the states change, what I thought and
        chose stays."""
        g = self.game
        g.record["teams"] = g.teams
        from ..engine.recorder import record_start
        from .play import turn_seed
        if g.entry:
            g.entry["search"].kill()
        opening = cases.build(g.teams, turn_seed(g.seed, 0), "the teams", record_start)
        first = api.start_node(opening)
        snaps = [first.pop("state")]
        first["unseen"] = sorted(g.unseen)
        kept = [n for n in g.nodes[1:]]
        nodes = [first]
        battle = restore(snaps[0])
        for turn, old in zip(g.record["turns"], kept):
            reply = play_recorded(battle, turn, turn["seed"])
            if reply["replace"] is not None and "replace" in turn:
                reply = api.replace(restore(reply["state"]), 0, turn["replace"])
            nodes.append({**old, **self._node(reply), "unseen": old.get("unseen", [])})
            snaps.append(reply["state"])
            battle = restore(reply["state"])
        g.nodes, g.snaps = nodes, snaps
        g.pending = None
        self._open()

    @staticmethod
    def _turn_seed(seed, turn):
        from .play import turn_seed
        return turn_seed(seed, turn)
