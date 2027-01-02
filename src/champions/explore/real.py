"""A real game (specs 021, 023, 024): two other people are playing and I watch. I say what each side did, in the order it
happened, and the engine replays that, forced. Neither side's four is known: the unseen ones are the engine's guess, shown
as '?'. HP is a percentage everywhere, as the screen shows it. This is the server's half: what is asked, and what the
engine makes of what I said."""
from __future__ import annotations

import copy
import re
from dataclasses import replace

from ..engine import arena, labels
from ..engine import told as told_marks
from ..engine.actions import Move, Switch, from_dict
from ..engine.effects_table import is_supported_move, move_effects as effects_of
from ..engine.items import _item_data, is_supported_item
from ..engine.errors import Unsupported
from ..engine.replay import restore
from ..engine.recorder import record_start
from ..engine.rng import OpeningRng, TellingRng
from ..engine.teams import moves_data
from ..engine.turn import move_priority
from ..solver.actions import at_anyone, refusal, slot_choices
from . import api, cases, saved

MASK = {"name": "?", "species": "?", "look": None, "form": None, "became": None, "moves": [], "item": None, "ability": "", "types": [], "set": None, "effects": [],
        "boosts": {}, "status": None, "hp": 1, "max": 1}


HP_TEXTS = ((re.compile(r"takes \d+ damage \((\d+)/(\d+)\)"), "is down to {}"),
            (re.compile(r"recovers \d+ \((\d+)/(\d+)\)"), "recovers to {}"),
            (re.compile(r"HP is (\d+)/(\d+)"), "HP is {}"))
ILLUSION_OF = re.compile(r": it had looked like .*")           # whom it copied is the engine's guess (042)
HP_LOSSES = re.compile(r"(is hurt by recoil|The substitute took \d+ damage for [^(!]*?)\s*(?:\(\d+(?: left)?\))")


def move_effects(move):
    """The engine's entry for a move; nothing for one it doesn't have, which a card can name (052)."""
    return effects_of(move) if is_supported_move(move) else {}


def percent(hp, most):
    """HP as a percentage: 0 only when fainted, 100 only when untouched."""
    return 0 if hp <= 0 else 100 if hp >= most else min(99, max(1, int(hp * 100 / most + 0.5)))


def in_percent(line):
    """A log line with no HP numbers."""
    line = ILLUSION_OF.sub("", line)
    for pattern, words in HP_TEXTS:
        line = pattern.sub(lambda m: words.format(f"{percent(int(m[1]), int(m[2]))}%"), line)
    return HP_LOSSES.sub(lambda m: re.sub(r" took \d+ damage", " took the hit", m[1]), line)


def _came_in(battle, choices, rng):
    """A pivot's choice names who the record says came in, so the saved turn and the search's table read as it went."""
    came = {d["key"]: d["value"] for d in rng.draws if d["kind"] == "switch"}
    for side in (0, 1):
        for k, c in enumerate(choices[side]):
            if isinstance(c, Move) and move_effects(c.move).get("pivot"):
                key = f"switch|{battle.sides[side].mon_at(c.slot).ref}|0"
                if key in came:
                    choices[side][k] = replace(c, pivot_to=came[key])


def masked(board, unseen):
    """A board with each side's unseen Pokémon shown as '?': the engine's guess is never on the page. Nor is whom it has
    an Illusion copy, which rests on that guess: I said it was Zoroark, so that is what stands there (042)."""
    out = [[{**m, "look": m["species"], "form": None} if (m.get("form") or "").startswith("looks like") else m for m in side]
           for side in board]
    for s, hidden in enumerate(unseen or ()):
        for i in hidden:
            if i < len(out[s]):
                out[s][i] = {**out[s][i], **MASK, "active": out[s][i].get("active", False), "slot": out[s][i].get("slot")}
    return out


def _step(step, unseen):
    """A step of the animation: unseen ones masked, and its words without HP numbers."""
    out = percent_step(step)
    if step.get("board"):
        out["board"] = masked(step["board"], unseen)
    return out


def percent_step(step):
    """A step with no HP numbers in its words."""
    out = dict(step)
    if step.get("notes"):
        out["notes"] = [in_percent(note) for note in step["notes"]]
    if step.get("effects"):
        out["effects"] = [{**e, "text": in_percent(e["text"])} for e in step["effects"]]
    if step.get("text"):
        out["text"] = in_percent(step["text"])
    return out


def mask_pairs(pairs, unseen):
    """MCTS's pairs ({choices, view}) as the page may see them: a switch or pivot to one not seen names nobody."""
    out = []
    for pair in pairs:
        views = []
        for choice, view in zip(pair["choices"], pair["view"]):
            if choice.get("switch") in unseen[choice["side"]]:
                view = {**view, "switch": "?", "to": None}
            if choice.get("pivot_to") in unseen[choice["side"]]:
                view = {**view, "pivot": "?", "pivot_to": None}
            views.append(view)
        out.append({**pair, "view": views})
    return out


def mask_table(table, unseen):
    return {**table, "rows": mask_pairs(table["rows"], unseen), "cols": mask_pairs(table["cols"], unseen)}


def mask_node(node):
    """A node of a real game as the page may see it. A game that isn't real has no `unseen` and is left alone."""
    unseen = node.get("unseen")
    if unseen is None:
        return node
    out = dict(node)
    for key in ("board", "before"):
        if node.get(key) is not None:
            out[key] = masked(node[key], unseen)
    out["steps"] = [_step(st, unseen) for st in node.get("steps", [])]
    out["log"] = [in_percent(line) for line in node.get("log", [])]
    return out


def _spot(key):
    """(side, slot) from "side,slot"; an older record's bare slot is theirs."""
    side, _, slot = str(key).rpartition(",")
    return (int(side or 1), int(slot))


def _waiting(sends):
    """The told send-ins of a watched turn: a slot not named waits, empty, for the next turn to open with it."""
    return {**{(side, slot): None for side in (0, 1) for slot in (0, 1)}, **sends}


def open_recorded(teams, seed, told, where):
    """A recorded game's opening played again, with what I told of it. Returns (the opening, its Trace questions)."""
    rng = OpeningRng(seed, told)
    opening = cases.build(teams, seed, where, lambda t, s, f: record_start(t, s, f, rng=rng))
    return opening, _traces(rng)


def _traces(rng):
    """The page's questions of whose ability Trace copied: each names the holder and the foes it could have been."""
    from .play import species_name
    return [{**d, "side": int(d["user"][1]) - 1, "species": d["user"].split(":")[1], "name": species_name(d["user"].split(":")[1]),
             "options": [{**o, "name": species_name(o["species"]), "ability": labels.ability_name(o["ability"])} for o in d["options"]]}
            for d in rng.draws if d["kind"] == "trace"]


def play_recorded(battle, turn, seed):
    """One recorded turn played again: the choices of both sides, and for a real game's turn what I told (its dice, the
    order it happened in and who was sent in). Returns the step reply."""
    choices = [from_dict(d) for d in turn["row"]] + [from_dict(d) for d in turn["col"]]
    told = turn.get("real")
    both = bool(told and told.get("both"))                  # a watched game (024): neither side is mine
    for c in choices:                                      # a release's aim was told when it hit: the charge is held there
        mon = battle.mon(c.side, c.slot)
        if (c.side == 1 or both) and isinstance(c, Move) and mon is not None and "charging" in mon.volatiles and c.target:
            mon.volatiles["charging"]["target"] = list(c.target)
    if not told:
        return api.play(battle, choices, seed, hold=0)
    sends = {_spot(k): v for k, v in told["sends"].items()}
    rng = TellingRng(told["told"])
    reply = api.play(battle, choices, seed, hold=None if both else 0, rng=rng,
                     order=[tuple(o) for o in told["order"]] or None, sends=_waiting(sends) if both else sends,
                     fixes=told.get("fixes", {}))
    return {**reply, "traces": _traces(rng)}


ENTERED = ("said", "mega", "order", "told", "fixes", "sends", "notes")       # a record body, kept so a turn can be reopened
CARD_FIELDS = ("hp", "status", "boosts", "item", "confused")


def _notes(said):
    """What I saw one with no action this turn do (054): [{side, slot, name, text}]. Kept with the turn; nothing plays it."""
    said = said or []
    if not (isinstance(said, list) and len(said) <= 20 and all(
            isinstance(n, dict) and set(n) == {"side", "slot", "name", "text"} and n["side"] in (0, 1) and n["slot"] in (0, 1)
            and all(isinstance(n[k], str) and len(n[k]) <= 200 for k in ("name", "text")) for n in said)):
        raise api.ApiError("a note is a Pokémon and what it was seen to do")
    return said


def _move_said(v):
    """A fix's `move` (052): {id: a move in the game's data or None, failed}."""
    return isinstance(v, dict) and set(v) <= {"id", "failed"} and isinstance(v.get("failed", False), bool) \
        and (v.get("id") is None or v["id"] in moves_data())


def _field_said(v):
    """A fix's `field` (052): {weather, terrain, room, sides}."""
    return isinstance(v, dict) and set(v) <= {"weather", "terrain", "room", "sides"} \
        and v.get("weather") in (None, *arena.WEATHER_WORDS) and v.get("terrain") in (None, *arena.TERRAIN_WORDS) \
        and isinstance(v.get("room", False), bool) and isinstance(v.get("sides", []), list) and len(v.get("sides", [])) <= 2 \
        and all(isinstance(s, dict) and all(k in told_marks.SIDE_KINDS and isinstance(on, bool) for k, on in s.items())
                for s in v.get("sides", []))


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
        for name, check in (("move", _move_said), ("field", _field_said)):
            if name in fix and not (check(fix[name]) and not (name == "move" and key == "end")):
                bad(f"can't set {name} to {fix[name]!r}")
        for ref, f in told_marks.of_mons(fix).items():
            if ref not in refs or not isinstance(f, dict):
                bad(f"names a Pokémon in the game, not '{ref}'")
            for name, v in f.items():
                if name == "hp" and whole(v, 0, 10 ** 4):
                    continue
                if name == "status" and (v is None or v in told_marks.STATUSES):
                    continue
                if name == "boosts" and isinstance(v, dict) and all(k in told_marks.STATS and whole(n, -6, 6) for k, n in v.items()):
                    continue
                if name == "item" and (v is False or isinstance(v, str) and v):
                    if v and v not in _item_data():
                        bad(f"can't set {name} to {v!r}")
                    if v and not is_supported_item(v):
                        raise api.ApiError(f"the engine can't play {labels.item_name(v)} yet")
                    continue
                if name in ("confused", "flinched") and isinstance(v, bool):
                    continue
                bad(f"can't set {name} to {v!r}")
    return said


def _max_hp(spec):
    from .closed import _max_hp as max_hp
    return max_hp(spec)


def _was_illusion(turn, side, was, name, index, shown, ratio):
    """One recorded turn, or the open one, with the stay of `was` renamed to the Zoroark it was: the choices and send-ins
    by index, the told dice by name, and an HP I entered kept as the share I saw."""
    real = turn.get("real") or {}
    entered = real.get("entered") or {}
    choices = [*turn.get("row", []), *turn.get("col", []), *(entered.get("said") or {}).values()]
    for c in {id(c): c for c in choices}.values():
        if c.get("side") == side:
            for k in ("switch", "pivot_to"):
                if c.get(k) is not None:
                    c[k] = index(c[k])
    ref, new = f"p{side + 1}:{was}", f"p{side + 1}:{name}"
    done = set()
    for body in (real, entered):
        for key in ("told", "sends", "fixes"):
            held = body.get(key)
            if not isinstance(held, dict) or id(held) in done:
                continue
            done.add(id(held))
            if key == "sends":
                for k in held:
                    if _spot(k)[0] == side and held[k] is not None:
                        held[k] = index(held[k])
            elif key == "told":
                renamed = {}
                for k, v in held.items():
                    if k.startswith(f"switch|p{side + 1}:"):
                        v = index(v)
                    renamed["|".join(new if part == ref else part for part in k.split("|"))] = v
                held.clear()
                held.update(renamed)
            else:
                for fix in held.values():
                    f = fix.pop(f"{side}:{shown}", None)
                    if f is not None:
                        if isinstance(f.get("hp"), int) and f["hp"]:
                            f["hp"] = max(1, round(f["hp"] * ratio))
                        fix[f"{side}:{index(shown)}"] = f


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
            if m["out"] is not None:                                    # what leaving gave back isn't this move's doing (055)
                can["item"] = can["item"] or (bool(was["item"]) and not seen["item"])
                continue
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
    """What an unsaid move plays as: one of normal priority, so the order the engine suggests goes by Speed. It never
    switches anyone or Mega Evolves: a switch or Mega shows in the log only when I say it happened."""
    moves = [c for c in options if isinstance(c, Move) and not c.mega and not _switches(c.move)]
    for c in moves:
        if not starts_charge(battle, c) and moves_data()[c.move]["category"] != "Status" \
                and move_priority(battle, battle.mon(c.side, c.slot), c.move) == 0:
            return c
    return (moves or options)[0]


def _stand_in_again(battle, turn):
    """A move I never said was the engine's filler. If who stands there now doesn't know it (it was an Illusion), another
    fills in."""
    said = ((turn.get("real") or {}).get("entered") or {}).get("said")
    if said is None:
        return
    for c in [*turn["row"], *turn["col"]]:
        mon = battle.mon(c["side"], c["slot"])
        if "move" in c and mon is not None and f"{c['side']},{c['slot']}" not in said and c["move"] not in mon.moves:
            options = slot_choices(battle, c["side"]).get(c["slot"])
            if options:
                filler = _stand_in(battle, options).to_dict()
                c.clear()
                c.update(filler)


def _switches(move):
    effects = move_effects(move)
    return bool(effects.get("pivot") or effects.get("force_switch"))


def _hit_counts(card, draws, rng):
    """A move that rolls to hit before each hit (Population Bomb) asks once how many times it hit each target, 0 for a
    miss, instead of a Hit? for every hit: its accuracy rolls on a target become one `hits` draw where the first was."""
    move = next((m for kind, _, m in card["marks"] if kind == "move"), None)
    if not move or not move_effects(move).get("multi_accuracy"):
        return draws
    label, out, counts = f"accuracy:{move}", [], {}
    for d in draws:
        if d["kind"] != "chance" or d["key"].split("|")[0] != label:
            out.append(d)
        elif d["target"] in counts:                       # a later hit's roll: the hits so far go on while they land
            c = counts[d["target"]]
            c["value"] += c["_on"] and bool(d["value"])
            c["_on"] = c["_on"] and bool(d["value"])
        else:
            key = f"hits:{move}|{d['user']}|{d['target']}|{int(d['key'].rsplit('|', 1)[1]) + 1}"
            counts[d["target"]] = c = {"key": key, "user": d["user"], "target": d["target"], "kind": "hits", "text": "Hits",
                                       "value": int(bool(d["value"])), "min": 0, "max": moves_data()[move]["multihit"],
                                       "told": key in rng.told, "_on": bool(d["value"])}
            out.append(c)
    for c in counts.values():
        del c["_on"]
    return out


def _after(card, draw):
    """A die that belongs with an action's after effects says what it does (`after`) and to whom (`on`)."""
    base = draw["key"].split("|")[0].split(":")[0]
    move = next((m for kind, _, m in card["marks"] if kind == "move"), None)
    effects = move_effects(move).get("secondary", []) if move else []
    if base == "flamebody":
        return {**draw, "after": "Burned by Flame Body", "on": draw["user"], "instead": "status"}
    if base == "cursedbody":
        return {**draw, "after": "Disabled by Cursed Body", "on": draw["user"]}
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


def releases(battle, side):
    """[(slot, mon)] of `side` releasing a charge this turn."""
    return [(slot, m) for slot, m in battle.sides[side].alive_active() if "charging" in m.volatiles]


def _spreads_in_terrain(move_id):
    try:
        return bool(move_effects(move_id).get("terrain_spread"))
    except Unsupported:
        return False


def _every_aim(battle, side, options):
    """The options, with a move that spreads only in a terrain (Expanding Force) offered at each foe too: an earlier
    action can end that terrain, and then it hits the one it was aimed at. The page shows them as one while it spreads."""
    out = []
    for c in options:
        out.append(c)
        if isinstance(c, Move) and c.target and _spreads_in_terrain(c.move):
            out += [replace(c, target=(1 - side, fslot)) for fslot, _ in battle.sides[1 - side].alive_active()
                    if fslot != c.target[1]]
    return out


class RealMixin:
    """The real-game half of `Play`."""

    # -- start: who each side led with

    def _start_real(self, seed):
        g = self._new_game(seed, [], [[], []], None, None, None)
        g.real, g.stage, g.unseen = True, "leads", [set(), set()]
        self.game = g
        return {"game": self.view(0)}

    def _data(self, side):
        return self.team if side == 0 else self.vs

    def leads(self, request):
        g = self.game
        if g is None or not g.real or g.stage != "leads":
            raise api.ApiError("no game is waiting for its leads")
        from .play import brought
        picked = request.get("leads")
        if not (isinstance(picked, list) and len(picked) == 2):
            raise api.ApiError("say which two each side led with")
        four = request.get("four") or []
        if not (isinstance(four, list) and len(four) <= 4 and len(set(map(str, four))) == len(four)
                and all(isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(self._data(0)["team"]) for i in four)):
            raise api.ApiError("my four are up to four different Pokémon of my six")
        teams, brings = [], []
        for side, two in enumerate(picked):
            six = self._data(side)["team"]
            if (not isinstance(two, list) or len(two) != 2 or len(set(map(str, two))) != 2
                    or not all(isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(six) for i in two)):
                raise api.ApiError("say which two each side led with")
            back = [i for i in four if i not in two] if side == 0 else []
            if side == 0:                                         # a lead that isn't one of my four: then I can't say who stayed home
                g.known = set(range(2, 2 + len(back))) if len(back) <= 2 else set()
            guess = [i for i in [*back, *brought(self._data(side)), *range(len(six))] if i not in two]
            brings.append([*two, *dict.fromkeys(guess)][:4])
            teams.append([dict(six[i]) for i in brings[side]])
        g.bring, g.vs_bring, g.stage = brings[0], brings[1], "play"
        g.unseen = [set(range(2, len(teams[0]))) - g.known, set(range(2, len(teams[1])))]
        for spec in teams[1]:
            if spec["species"] in (self.case or {}).get("vs_hp", {}):
                spec["hp"] = self.case["vs_hp"][spec["species"]]
        g.teams = teams
        g.record["teams"] = teams
        try:
            opening, traces = open_recorded(g.teams, self._turn_seed(g.seed, 0), None, "the teams")
        except cases.CaseError as e:
            raise api.ApiError(str(e)) from None
        first = api.start_node(opening)
        g.snaps.append(first.pop("state"))
        first.update(unseen=self._hidden(), traces=traces)
        g.nodes.append(first)
        self._open()
        return {"game": self.view(0)}

    def _hidden(self):
        return [sorted(side) for side in self.game.unseen]

    # -- the open turn is the record

    def _unrevealed(self, side):
        """The species of `side`'s six that haven't shown themselves, with the names the page offers."""
        from .play import species_name
        g = self.game
        shown = {spec["species"] for i, spec in enumerate(g.teams[side]) if i not in g.unseen[side]}
        return [(spec["species"], species_name(spec["species"])) for spec in self._data(side)["team"]
                if g.unseen[side] and spec["species"] not in shown]

    def _menu(self, battle, side):
        """{slot: options} of a side. A switch (or pivot) to one not seen yet is offered as each species it could be, with
        `reveal`, so the guess behind it never shows."""
        from .play import _view
        g = self.game
        menu = {}
        for slot, options in sorted(slot_choices(battle, side).items()):
            seen, out = set(), []
            usual = _every_aim(battle, side, options)
            others = at_anyone(battle, side, usual)
            went_for = [c for c in others if moves_data()[c.move]["target"] == "randomNormal"]       # Outrage: everyone saw whom it hit
            hit = {c.move for c in went_for}
            usual = [c for c in usual if not (isinstance(c, Move) and c.move in hit)] + went_for
            for n, c in enumerate([*usual, *(c for c in others if c not in went_for)]):
                if starts_charge(battle, c):                    # nobody sees where it is aimed: one option, with no target
                    key = ("charge", c.move, c.mega)
                    if key not in seen:
                        seen.add(key)
                        out.append({"choice": c.to_dict(), "view": {**_view(battle, c), "target": None, "target_side": None,
                                                                    "target_species": None, "charges": True}})
                    continue
                into = c.to if isinstance(c, Switch) else c.pivot_to
                if into is not None and into in g.unseen[side]:
                    key = ("switch",) if isinstance(c, Switch) else ("pivot", c.move, c.target, c.mega)
                    if key in seen:
                        continue
                    seen.add(key)
                    blank = c.to_dict()
                    blank.pop("switch" if isinstance(c, Switch) else "pivot_to")
                    for species, name in self._unrevealed(side):
                        words = {"switch": name, "to": species} if isinstance(c, Switch) else {"pivot": name, "pivot_to": species}
                        view = {**_view(battle, c), **words}
                        out.append({"choice": blank, "reveal": species, "view": view})
                    continue
                view = _view(battle, c)
                if isinstance(c, Move) and c.pivot_to is not None:
                    view["pivot_to"] = battle.sides[side].team[c.pivot_to].species
                out.append({"choice": c.to_dict(), "view": view, **({"odd": True} if n >= len(usual) else {})})
            menu[str(slot)] = out
        return menu

    def _now_record(self):
        battle = restore(self.game.snaps[-1])
        return {"kind": "record", "turn": battle.turn + 1, "menu": [self._menu(battle, side) for side in (0, 1)],
                "traces": [t for t in self.game.nodes[-1].get("traces", []) if not t["told"]], "back": self._back()}

    # -- one step back from a turn with nothing logged (043)

    def _entered(self):
        """What was entered for the last turn, as it was played: nothing before turn 1."""
        turns = self.game.record["turns"]
        return turns[-1]["real"]["entered"] if turns else {}

    def _back(self):
        """What came just before the open turn, so it can be put right: {kind: trace | send | leads | turn, label}."""
        g = self.game
        node, turns = g.nodes[-1], g.record["turns"]
        answered = [t for t in node.get("traces", []) if t["told"] and t["key"] not in self._entered().get("told", {})]
        if answered:
            return {"kind": "trace", "key": answered[-1]["key"], "label": f"whose ability {answered[-1]['name']} traced"}
        if node.get("sent"):
            return {"kind": "send", "label": f"who came in for {' and '.join(node['sent'])}"}
        if not turns:
            return {"kind": "leads", "label": "my last lead"}
        return {"kind": "turn", "turn": turns[-1]["turn"], "label": f"turn {turns[-1]['turn']}"}

    def trace(self, request):
        """Whose ability Trace copied as the leads, or those sent in, arrived: {key, slot}; slot null takes it back. The
        game is played again with it. A Trace during a turn is told with the turn."""
        g = self.game
        if g is None or not g.real or g.stage != "play" or g.entry is None:
            raise api.ApiError("no turn of a real game is open")
        ask = next((t for t in g.nodes[-1].get("traces", []) if t["key"] == request.get("key")), None)
        if ask is None:
            raise api.ApiError("nothing was traced there")
        slot = request.get("slot")
        if slot is not None and (isinstance(slot, bool) or slot not in [o["slot"] for o in ask["options"]]):
            raise api.ApiError("say which of the two foes it was")
        turns = g.record["turns"]
        told = turns[-1]["real"]["told"] if turns else g.record.setdefault("told", {})
        told.pop(ask["key"], None)
        if slot is not None:
            told[ask["key"]] = slot
        self._rebuild()
        return {"game": self.view(0)}

    def relead(self, request):
        """Back to who led, from turn 1: the reply's `leads` are the two each side had, as places in its six. What the
        turn's lines showed of a closed sheet goes with them."""
        g = self.game
        if g is None or not g.real or g.stage != "play" or g.ended is not None:
            raise api.ApiError("no real game is open")
        if g.record["turns"]:
            raise api.ApiError("go back to turn 1 first")
        leads = []
        for side in (0, 1):
            names = [s["species"] for s in self._data(side)["team"]]
            leads.append([names.index(spec["species"]) for spec in g.teams[side][:2]])
        if g.entry:
            g.entry["search"].kill()
        g.nodes, g.snaps, g.entry, g.stage = [], [], None, "leads"
        g.teams, g.bring, g.vs_bring, g.unseen, g.known = [[], []], [], [], [set(), set()], set()
        g.record["teams"] = g.teams
        g.record.pop("told", None)
        if self.is_closed:
            self.closed.drop_after(0)
            self._closed_apply()
        return {"game": self.view(0), "leads": leads}

    def unsend(self, request):
        """Who came in as this turn opened is asked again: those sent in go back, guesses again if that was their first
        time out."""
        g = self.game
        if g is None or not g.real or g.stage != "play" or g.entry is None or not g.nodes[-1].get("sent"):
            raise api.ApiError("nobody was sent in as this turn opened")
        g.entry["search"].kill()
        turn, entered = g.record["turns"][-1], self._entered()
        real = turn["real"]
        real["sends"] = {k: v for k, v in real["sends"].items() if k in entered["sends"]}
        real["told"] = {k: v for k, v in real["told"].items() if not k.startswith("trace|") or k in entered["told"]}
        reply = play_recorded(restore(g.snaps[-2]), turn, turn["seed"])
        node = g.nodes[-1]
        node.update(self._node(reply), traces=reply["traces"])
        del node["sent"]
        g.snaps[-1], g.entry = reply["state"], None
        g.owed = self._owing(reply, {_spot(k): v for k, v in real["sends"].items()})
        g.unseen = self._never_out([[], []])
        node["unseen"] = real["unseen"] = self._hidden()
        return {"game": self.view(len(g.nodes) - 1)}

    def _never_out(self, keep):
        """Per side, the guesses: those that haven't been on the field in any state, and aren't in `keep`."""
        g, out = self.game, []
        for side in (0, 1):
            boards = [b for n in g.nodes for b in [n["board"], n.get("before"), *[st["board"] for st in n.get("steps", [])]] if b]
            seen = {i for b in boards for i, m in enumerate(b[side]) if m.get("active")}
            out.append(set(range(len(g.teams[side]))) - seen - set(keep[side]) - (g.known if side == 0 else set()))
        return out

    @staticmethod
    def _owing(reply, sends):
        """Those the turn left fainted whose replacement `sends` doesn't say."""
        if reply["winner"] is not None:
            return []
        return [{**q, "for": next(m["name"] for m in reply["after"][q["side"]] if m.get("slot") == q["slot"])}
                for q in reply.get("sends", []) if sends.get((q["side"], q["slot"])) not in q["options"]]

    # -- what I said, and what the engine makes of it

    def _said(self, request):
        """(the battle, [side 0's choices, side 1's], the told draws, the order, the sends, the fixes) from a record
        body, or an ApiError in words. `said` is {"side,slot": the choice}; what isn't said plays as a stand-in."""
        g = self.game
        if g is None or not g.real or g.entry is None:
            raise api.ApiError("no turn of a real game is open")
        battle = restore(g.snaps[-1])
        said, mega = request.get("said") or {}, request.get("mega") or {}
        if not isinstance(said, dict) or not isinstance(mega, dict):
            raise api.ApiError("say what each Pokémon did, or leave it out")
        choices = [[], []]
        for side in (0, 1):
            for slot, options in sorted(slot_choices(battle, side).items()):
                key = f"{side},{slot}"
                options = _every_aim(battle, side, options)
                options += at_anyone(battle, side, options)
                if key not in said:
                    stand = _stand_in(battle, options)
                    if mega.get(key) and isinstance(stand, Move):          # it evolved before anyone moved, said or not
                        evolved = Move(stand.side, stand.slot, stand.move, stand.target, mega=True, pivot_to=stand.pivot_to)
                        stand = evolved if evolved in options else stand
                    choices[side].append(stand)
                    continue
                try:
                    choice = from_dict(said[key])
                    if isinstance(choice, Move) and mega.get(key):
                        choice = Move(choice.side, choice.slot, choice.move, choice.target, mega=True, pivot_to=choice.pivot_to)
                except (KeyError, TypeError, ValueError):
                    raise api.ApiError(f"{key}: that isn't a choice") from None
                # who a pivot brings in may be left to the record's switch question
                unnamed = isinstance(choice, Move) and choice.pivot_to is None and any(
                    isinstance(o, Move) and replace(o, pivot_to=None) == choice for o in options)
                if choice not in options and not unnamed:
                    raise api.ApiError(f"{key}: that isn't one of its choices")
                choices[side].append(choice)
        told = request.get("told") or {}
        if not isinstance(told, dict):
            raise api.ApiError("told is a map of what happened")
        for key in told:
            if key.startswith("aim|") and told[key] not in (0, 1):
                raise api.ApiError(f"{key}: an aim is told as a slot, 0 or 1")
        order = [tuple(o) for o in request.get("order") or []]
        try:
            sends = {_spot(k): v for k, v in (request.get("sends") or {}).items()}
        except ValueError:
            raise api.ApiError("a send-in is told by side and slot") from None
        return battle, choices, told, order, sends, _fixes(battle, request.get("fixes"))

    def _aims(self, battle, choices, told):
        """The aim of each release with two foes to choose from: the choice's target and the charge's own are set to the aim
        I told (the left one until I do). Returns the aim draws for the page."""
        from .play import species_name
        draws = []
        for side in (0, 1):
            foes = [slot for slot, _ in battle.sides[1 - side].alive_active()]
            if len(foes) < 2:
                continue
            for slot, m in releases(battle, side):
                key = f"aim|{side},{slot}"
                aim = int(told.get(key, foes[0]))
                m.volatiles["charging"]["target"] = [1 - side, aim]
                for k, c in enumerate(choices[side]):
                    if isinstance(c, Move) and c.slot == slot:
                        choices[side][k] = Move(c.side, c.slot, c.move, (1 - side, aim), mega=c.mega, pivot_to=c.pivot_to)
                draws.append({"key": key, "user": m.ref, "target": None, "kind": "pick", "text": "Aimed at", "value": aim,
                              "told": key in told,
                              "options": [{"slot": sl, "name": species_name(battle.sides[1 - side].mon_at(sl).species)} for sl in foes]})
        return draws

    def _run(self, request):
        g = self.game
        battle, choices, told, order, sends, fixes = self._said(request)
        aims = self._aims(battle, choices, told)
        rng = TellingRng({k: v for k, v in told.items() if not k.startswith("aim|")})
        seed = self._turn_seed(g.seed, battle.turn + 1)
        try:
            reply = api.play(battle, choices[0] + choices[1], seed, rng=rng, order=order or None, sends=_waiting(sends),
                             fixes=fixes)
        except ValueError as e:
            raise api.ApiError(str(e)) from None
        rng.draws[:0] = aims
        _came_in(battle, choices, rng)
        return battle, choices, rng, order, sends, fixes, reply

    def expect(self, request):
        """The turn as said so far, without playing it: what the engine has happen, in the order it happens."""
        g = self.game
        battle, choices, rng, order, sends, _, reply = self._run(request)
        slot_of = lambda side, idx: reply["before"][side][idx].get("slot")
        acted = [{"side": s["user"][0], "mon": s["user"][1], "slot": slot_of(*s["user"]), "move": s["move"]["move"]}
                 for s in reply["steps"] if s.get("k") == "move"]
        asked = [self._send(reply, q) for q in reply.get("sends", [])]
        return {"order": acted, "draws": rng.draws, "board": masked(reply["after"], g.unseen),
                "steps": [_step(st, g.unseen) for st in reply["steps"]], "before": masked(reply["before"], g.unseen),
                "arena_before": reply["arena_before"],
                "log": [in_percent(line) for line in reply["log"]], "winner": reply["winner"], "sends": asked,
                "traces": _traces(rng), "first_out": self._first_out(reply, asked), "cards": [self._card(c, rng) for c in reply["cards"]]}

    def _send(self, reply, question):
        """Who could be sent in for a fainted one: those seen, and each species the unseen ones could be."""
        g, side = self.game, question["side"]
        team = reply["after"][side]
        options = [{"to": i, "species": team[i]["species"], "name": team[i]["name"]}
                   for i in question["options"] if i not in g.unseen[side]]
        if any(i in g.unseen[side] for i in question["options"]):
            options += [{"reveal": species, "name": name} for species, name in self._unrevealed(side)]
        return {"side": side, "slot": question["slot"], "options": options}

    def _card(self, card, rng):
        """One action's card: its draws, its log lines and the field's Pokémon as it left them. `was` is before the action,
        `engine` what the engine had before my corrections; a guess of theirs not seen yet is '?'."""
        from .play import species_name
        unseen = self.game.unseen
        draws = [d for d in rng.draws if d["key"] in card["draws"]]
        choice = card["choice"]
        if choice is not None:                                           # the aim of a release is asked on its card
            draws = [d for d in rng.draws if d["key"] == f"aim|{choice.side},{choice.slot}"] + draws
        mons, hidden = [], []
        for ref, now in card["after"].items():
            side, idx = (int(x) for x in ref.split(":"))
            was = card["before"][ref]
            out = was["slot"] if now["slot"] is None else None           # what it hit and sent out can still be told its HP (055)
            if now["slot"] is None and (out is None or choice is None or (side, out) == (choice.side, choice.slot)):
                continue                                                 # on the bench, or the user itself went
            guess = idx in unseen[side]
            if guess:
                hidden.append(species_name(now["species"]))
            engine = card["engine"][ref]
            mons.append({**now, "ref": ref, "side": side, "out": out, "name": "?" if guess else species_name(now["species"]),
                         "species": "?" if guess else now["species"], "item": None if guess else now["item"],
                         "was": {k: was[k] for k in CARD_FIELDS},
                         "engine": {k: engine[k] for k in CARD_FIELDS}})
        _can(card, mons)
        draws += self._late_flinches(card, mons, draws, rng)
        draws = [self._comers(card, d) if d["kind"] == "switch" else _after(card, d) for d in _hit_counts(card, draws, rng)]
        lines = [in_percent(line) for line in card["lines"]]
        for name in hidden:
            lines = [line.replace(name, "?") for line in lines]
        return {"key": card["key"], "draws": draws, "lines": lines, "upto": card["upto"], "kinds": card["kinds"], "priority": card["priority"], "confused": labels.EFFECT_NAMES["confusion"],
                "mons": sorted(mons, key=lambda m: (m["side"], m["slot"] if m["out"] is None else m["out"], m["out"] is not None))}

    def _late_flinches(self, card, mons, draws, rng):
        """One the engine had fainted never rolled the move's flinch: the roll is offered, so that a flinch I saw on one
        that survived can be told (042)."""
        user, move = next(((mon, move) for kind, mon, move in card["marks"] if kind == "move"), (None, None))
        chance = next((x["chance"] for x in move_effects(move).get("secondary", []) if x.get("volatile") == "flinch"), 0) if move else 0
        hit = {mon for kind, mon, _ in card["marks"] if kind == "hit"}
        out = []
        for m in mons:
            ref = f"p{m['side'] + 1}:{card['after'][m['ref']]['species']}"
            key = f"secondary:{move}|{user}|{ref}|0"
            if chance and ref in hit and ref != user and m["engine"]["hp"] <= 0 and all(d["key"] != key for d in draws):
                out.append({"key": key, "user": user, "target": ref, "kind": "chance", "text": "Extra effect", "late": True,
                            "value": bool(rng.told.get(key, chance >= 50)), "told": key in rng.told, "pct": chance})
        return out

    def _comers(self, card, draw):
        """A switch a move or item caused, as the page asks it: who left, and who could have come in, like a send-in."""
        from .play import species_name
        side = int(draw["target"][1]) - 1
        team = {int(ref.split(":")[1]): mon for ref, mon in card["after"].items() if int(ref.split(":")[0]) == side}
        unseen = self.game.unseen[side]
        options = [{"to": i, "species": team[i]["species"], "name": species_name(team[i]["species"])}
                   for i in draw["options"] if i not in unseen]
        if any(i in unseen for i in draw["options"]):
            options += [{"reveal": species, "name": name} for species, name in self._unrevealed(side)]
        return {**draw, "side": side, "value": draw["value"] if draw["told"] else None, "options": options}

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

    def _said_view(self, battle, choice, void=None):
        """How a choice reads: a charge that starts this turn has no target, since nobody sees where it is aimed. void: what
        was really used where the engine played a stand-in (052)."""
        from .play import _view
        view = _view(battle, choice)
        said = (void or {}).get(f"{choice.side},{choice.slot}")
        if said and view.get("move"):
            move = moves_data().get(said.get("id"))
            view.update(move=move["name"] if move else "a move the engine doesn't have", type=(move["type"] or "").lower() if move else "", cat=move["category"].lower() if move else "", bp=move["base_power"] if move else 0)
            if not is_supported_move(said.get("id")):
                view.update(target=None, target_side=None, target_species=None, pivot=None)
        if starts_charge(battle, choice):
            view.update(target=None, target_side=None, target_species=None, charges=True)
        return view

    def _first_out(self, reply, asked):
        """Pokémon not seen before that the engine brought in by itself this turn (a forced switch): [{side, team, slot}].
        One still to be named as a send-in isn't asked twice."""
        g = self.game
        waiting = {(q["side"], q["slot"]) for q in asked}
        out = []
        for side in (0, 1):
            for idx in sorted(g.unseen[side]):
                mon = reply["after"][side][idx]
                if mon.get("active") and (side, mon.get("slot")) not in waiting:
                    out.append({"side": side, "team": idx, "slot": mon.get("slot"),
                                "options": [{"species": sp, "name": name} for sp, name in self._unrevealed(side)]})
        return out

    def record(self, request):
        """Done: the turn is played as said, and the next one opens."""
        g = self.game
        notes = _notes(request.get("notes"))
        battle, choices, rng, order, sends, fixes, reply = self._run(request)
        entry = g.entry
        running = entry["search"]
        self._wait_floor(entry)
        result = running.stop()
        mine, theirs = choices
        void = {key: fix["move"] for key, fix in fixes.items() if "move" in fix}         # what the engine has no move for (052)
        # a side where a stand-in was played for what was really used has no row or column of its own. One that only failed has
        played = [all(f"{c.side},{c.slot}" not in void or (isinstance(c, Move) and c.move == void[f"{c.side},{c.slot}"].get("id"))
                      for c in side) for side in choices]
        col = next((j for j, c in enumerate(result.cols) if list(c.choices) == theirs), None) if played[1] else None
        reveal = self._reveal(entry["battle"], result, entry, mine if played[0] else None, col)
        stopped = {"stop": "you", "nodes": "cap", "budget": "cap", "fixed": "fixed"}[running.stopped_by]
        for side in (0, 1):
            g.unseen[side] -= {i for i in g.unseen[side] if reply["after"][side][i].get("active")}
        best = reveal["best"]
        reveal = {**reveal, "table": mask_table(reveal["table"], g.unseen), "options": mask_pairs(reveal["options"], g.unseen),
                  "best": mask_pairs([best], g.unseen)[0] if best else None}
        node = self._node(reply, mine={"choices": [c.to_dict() for c in mine], "view": [self._said_view(battle, c, void) for c in mine]},
                          engine={"choices": [c.to_dict() for c in theirs],
                                  "view": [self._said_view(battle, c, void) for c in theirs],
                                  "p": result.cols[col].p if col is not None else None, "contenders": None,
                                  "real": True, "moved": col is not None},
                          thought={"seconds": running.seconds, "iterations": result.iterations, "tree_mb": running.tree_mb,
                                   "stopped_by": stopped},
                          reveal=reveal, analysis={"value": reveal["value"], "best": reveal["best"], "table": reveal["table"]},
                          hinted=list(entry["hinted"]), unseen=self._hidden(), traces=_traces(rng))
        g.record["turns"].append({"turn": entry["turn"], "seed": reply["seed"], "row": [c.to_dict() for c in mine],
                                  "col": [c.to_dict() for c in theirs], "iterations": result.iterations,
                                  "hints": list(entry["hinted"]), "search_seed": entry["search_seed"],
                                  "real": {"both": True, "told": rng.told, "order": [list(o) for o in order],
                                           "sends": {f"{s},{sl}": v for (s, sl), v in sends.items()},
                                           "unseen": self._hidden(), "fixes": fixes,
                                           "entered": {k: request.get(k) or ([] if k in ("order", "notes") else {}) for k in ENTERED}}})
        g.analysis.append(self._analysis(entry, result, running, mine, theirs, col if col is not None else 0, reveal, node))
        if notes:
            node["notes"] = notes
        at = len(g.nodes)
        g.nodes.append(node)
        g.snaps.append(reply["state"])
        g.entry = None
        g.owed = self._owing(reply, sends)
        self._open()
        self._finish()
        return {"game": self.view(at)}

    # -- who came in: asked as the next turn opens

    def _now_sends(self):
        g = self.game
        board = g.nodes[-1]["board"]
        questions = [{**self._send({"after": board}, q), "for": q["for"]} for q in sorted(g.owed, key=lambda q: (-q["side"], q["slot"]))]
        return {"kind": "sends", "turn": g.nodes[-1]["turn"] + 1, "sends": questions}

    def send(self, request):
        """Who came in for each that fainted: {"side,slot": team index}. The last turn is played again with them."""
        g = self.game
        if g is None or not g.real or not g.owed or g.ended is not None:
            raise api.ApiError("nobody is waiting to come in")
        try:
            said = {_spot(k): v for k, v in (request.get("sends") or {}).items()}
        except (ValueError, AttributeError):
            raise api.ApiError("a send-in is told by side and slot") from None
        picks = []
        for q in g.owed:
            pick = said.get((q["side"], q["slot"]))
            if pick not in q["options"] or (q["side"], pick) in picks:
                raise api.ApiError(f"say who was sent in for {q['for']}")
            picks.append((q["side"], pick))
        turn = g.record["turns"][-1]
        turn["real"]["sends"].update({f"{s},{sl}": v for (s, sl), v in said.items()})
        reply = play_recorded(restore(g.snaps[-2]), turn, turn["seed"])
        for side, pick in picks:
            g.unseen[side].discard(pick)
        node = g.nodes[-1]
        if any(len(self._send({"after": node["board"]}, q)["options"]) > 1 for q in g.owed):
            node["sent"] = [q["for"] for q in g.owed]          # there was a choice, so it can be taken back (043)
        node.update(self._node(reply), traces=reply["traces"], unseen=self._hidden())
        turn["real"]["unseen"] = self._hidden()
        g.snaps[-1] = reply["state"]
        g.owed = []
        self._open()
        self._finish()
        return {"game": self.view(len(g.nodes) - 1)}

    # -- going back

    def reopen(self, request):
        """Go back to a turn: it and every turn after are dropped, and the reply's `record` is what was entered for it."""
        g = self.game
        turn = request.get("turn")
        if g is None or not g.real or g.stage != "play":
            raise api.ApiError("no real game is open")
        if isinstance(turn, bool) or not isinstance(turn, int) or not 1 <= turn <= len(g.record["turns"]):
            raise api.ApiError("that turn hasn't been played")
        entered = g.record["turns"][turn - 1]["real"]["entered"]
        if g.entry:
            g.entry["search"].kill()
        del g.nodes[turn:], g.snaps[turn:], g.record["turns"][turn - 1:], g.analysis[turn - 1:]
        g.entry = g.saved = g.ended = None
        g.owed = []
        entered = {**entered, "sends": {}}                    # who came in is asked again
        named = [(c["side"], c.get("switch", c.get("pivot_to"))) for c in entered["said"].values()]
        named += [(int(key.split("|")[1][1]) - 1, to) for key, to in entered["told"].items() if key.startswith("switch|")]
        g.unseen = [set(g.nodes[-1]["unseen"][side]) - {i for s, i in named if s == side} for side in (0, 1)]
        self._open()
        return {"game": self.view(0), "record": entered}

    def finish(self, request):
        """End a game that stopped before the last faint (a forfeit, or I stopped watching) and save it: `winner` 0, 1 or
        null for no result. `resume: true` takes that back."""
        g = self.game
        if g is None or not g.real or g.stage != "play":
            raise api.ApiError("no real game is open")
        if request.get("resume"):
            if g.ended is None:
                raise api.ApiError("the game wasn't ended early")
            if g.filed:
                g.filed.unlink(missing_ok=True)                # it says the game ended, and it didn't
            g.ended = g.saved = g.filed = None
            self._open()
            return {"game": self.view(len(g.nodes) - 1)}
        winner = request.get("winner")
        if g.ended is not None or (g.entry is None and not g.owed):
            raise api.ApiError("the game is already over")
        if winner not in (0, 1, None) or isinstance(winner, bool):
            raise api.ApiError("say which side won, or that there was no result")
        if not g.record["turns"]:
            raise api.ApiError("there is no turn to save yet")
        if g.entry:
            g.entry["search"].kill()
        g.entry, g.ended = None, {"winner": winner}
        g.saved = saved.save(self, g)
        return {"game": self.view(len(g.nodes) - 1)}

    def release(self, request):
        """Take back a name I gave by mistake: a species named but never yet on the field, and not in `keep` (the team
        indexes per side the open turn still uses), is a guess again."""
        g = self.game
        keep = request.get("keep")
        if g is None or not g.real or g.stage != "play" or not (isinstance(keep, list) and len(keep) == 2):
            raise api.ApiError("say what each side still uses")
        for side, guesses in enumerate(self._never_out(keep)):
            g.unseen[side] |= guesses
        return {"game": self.view(len(g.nodes) - 1)}

    def reveal(self, request):
        """A species of one side shows itself: it takes the place of that side's last guess never seen (or confirms the
        guess), and the turn opens again on it. The reply's `index` is where it sits in the team."""
        g = self.game
        if g is None or not g.real or g.stage != "play":
            raise api.ApiError("no real game is open")
        side, species = request.get("side"), request.get("species")
        if side not in (0, 1):
            raise api.ApiError("say which side")
        if not g.unseen[side]:
            raise api.ApiError("all four of that side are known")
        six = self._data(side)["team"]
        names = [s["species"] for s in six]
        if species not in names:
            raise api.ApiError("that isn't one of their six")
        placed = [spec["species"] for spec in g.teams[side]]
        at = request.get("index")                                # where the engine itself brought one in
        if species in placed:
            was = placed.index(species)
            if was not in g.unseen[side]:
                raise api.ApiError(f"{species} has already been seen")
            if at not in g.unseen[side] or at == was:
                g.unseen[side].discard(was)                      # it was the guess: now known
                return {"game": self.view(len(g.nodes) - 1), "index": was}
            g.teams[side][was] = g.teams[side][at]               # the two guesses change places
        index = at if at in g.unseen[side] else max(g.unseen[side])
        g.teams[side][index] = dict(six[names.index(species)])
        g.unseen[side].discard(index)
        self._rebuild()
        return {"game": self.view(0), "index": index}

    # -- it was an Illusion (042)

    def illusion(self, request):
        """The Pokémon at {side, slot} was that side's Zoroark all along: its whole stay, from the lead or the switch that
        brought it in, is recorded as Zoroark's and the game is played again. `record` is the open turn as entered so
        far; the reply's `record` is that with its names changed."""
        g = self.game
        if g is None or not g.real or g.stage != "play" or g.entry is None:
            raise api.ApiError("no turn of a real game is open")
        side, slot, body = request.get("side"), request.get("slot"), copy.deepcopy(request.get("record") or {})
        if side not in (0, 1) or slot not in (0, 1) or not isinstance(body, dict):
            raise api.ApiError("say which side, and which of its two")
        said = (body.get("said") or {}).get(f"{side},{slot}") or {}
        board = g.nodes[-1]["board"][side]
        now = next((i for i, m in enumerate(board) if m.get("active") and m.get("slot") == slot), None)
        shown = said.get("switch", now)
        if shown is None:
            raise api.ApiError("nobody stands there")
        fox = next((s for s in self._data(side)["team"] if s.get("ability") == "illusion"), None)
        team = g.teams[side]
        if fox is None:
            raise api.ApiError("none of that side's six has Illusion")
        was, name = team[shown]["species"], fox["species"]
        if was == name:
            raise api.ApiError("that is Zoroark already")
        placed = next((i for i, s in enumerate(team) if s["species"] == name), None)
        if placed is not None and (board[placed].get("active") or not board[placed].get("hp")):
            raise api.ApiError("its Zoroark is somewhere else")
        if placed is None and not g.unseen[side] - {shown}:
            raise api.ApiError("all four of that side are known, and Zoroark isn't one")
        kept = (copy.deepcopy(g.teams), copy.deepcopy(g.record["turns"]), copy.deepcopy(g.unseen),
                [copy.deepcopy(n.get("unseen")) for n in g.nodes], g.nodes, g.snaps)
        events = None
        if placed is None:
            placed = max(g.unseen[side] - {shown})
            team[placed] = dict(fox)
        since = len(g.nodes)                                     # the turn that brought it in: this one, one before, or 0
        if "switch" not in said:
            since -= 1
            while since and g.nodes[since - 1]["board"][side][shown].get("active"):
                since -= 1
        seen_before = any(n["board"][side][shown].get("active") for n in g.nodes[:since])
        ratio = _max_hp(fox) / _max_hp(team[shown])
        if since:
            index = lambda i: placed if i == shown else i
        else:                                                    # it led: the two change places in the party
            index = lambda i: i
            team[shown], team[placed] = team[placed], team[shown]
        hidden = shown if since else placed                      # where the one it looked like is now
        turns = [t for t in g.record["turns"] if t["turn"] >= since]
        for t in turns:
            _was_illusion(t, side, was, name, index, shown, ratio)
        _was_illusion({"real": {"entered": body}}, side, was, name, index, shown, ratio)
        for held in [g.unseen, *(n["unseen"] for n in g.nodes[since:] if n.get("unseen"))]:
            stay = set(held[side]) - {placed if since else shown}
            stay |= set() if seen_before or side == 0 and hidden in g.known else {hidden}
            held[side] = stay if held is g.unseen else sorted(stay)
        try:
            if getattr(g, "closed", False) and side == 1:
                events = self.closed.was_illusion(was, name, since)
                self._closed_apply()
            else:
                self._rebuild()
            self._said(body)                                     # and the open turn must still be one it can have had
        except (api.ApiError, ValueError, KeyError) as e:
            g.teams, g.record["turns"], g.unseen, hidden_then, g.nodes, g.snaps = kept
            for n, held in zip(g.nodes, hidden_then):
                n["unseen"] = held
            if events is not None:
                self.closed.events = events
                self.closed.restand()
            self._rebuild()
            why = re.sub(r"^\d,\d: that isn't one of its choices$", "its line this turn isn't one of Zoroark's moves", str(e))
            raise api.ApiError(f"Zoroark can't have done what's logged for it: {why}") from None
        return {"game": self.view(0), "record": body}

    def _rebuild(self):
        """Play the record again from the opening with the teams as they now are: the states change, what I thought and
        chose stays."""
        g = self.game
        g.record["teams"] = g.teams
        from .play import turn_seed
        if g.entry:
            g.entry["search"].kill()
        opening, traces = open_recorded(g.teams, turn_seed(g.seed, 0), g.record.get("told"), "the teams")
        first = api.start_node(opening)
        snaps = [first.pop("state")]
        first.update(unseen=self._hidden(), traces=traces)
        kept = [n for n in g.nodes[1:]]
        nodes = [first]
        battle = restore(snaps[0])
        for turn, old in zip(g.record["turns"], kept):
            _stand_in_again(battle, turn)
            reply = play_recorded(battle, turn, turn["seed"])
            if reply.get("replace") is not None and "replace" in turn:
                reply = api.replace(restore(reply["state"]), 0, turn["replace"])
            nodes.append({**old, **self._node(reply), "traces": reply.get("traces", []), "unseen": old.get("unseen", [[], []])})
            snaps.append(reply["state"])
            battle = restore(reply["state"])
        g.nodes, g.snaps = nodes, snaps
        g.entry = None
        self._open()

    @staticmethod
    def _turn_seed(seed, turn):
        from .play import turn_seed
        return turn_seed(seed, turn)
