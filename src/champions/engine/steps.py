"""A recorded turn as the steps that animate it, and the board each step ends on.

One step is one action: a move gathers its damage, crits, KOs, recoil and notes, and the faints it causes follow it.
A saved game's replay and the explorer both call `turn_steps`, so which event belongs to which step is decided here.
Pokemon are [side, team index]. The page computes no battle rule: it only moves between these boards.
"""
from __future__ import annotations

from . import decisions, labels
from .effects_table import is_supported_move, move_effects
from .forms import TRANSFORM_PP
from .pretty import HIDDEN_VOLATILES, species_name
from .teams import moves_data

ENTRY_BOOSTS = ("intimidate",)                  # switch-in abilities whose stat changes make an ability step
AIMS = {"allySide": "side", "allyTeam": "side", "foeSide": "foe", "all": "field"}     # a move aimed at no Pokemon, by its data
SWAPPED = ("trick", "trick_gave", "knockoff", "magician", "magician_got", "thief", "thief_got", "corroded", "told", "told_got")      # an item that moved, not one used up
REACTIONS = ("defiant", "competitive")          # a boost these answer with belongs to the same ability step


def move_view(move_id, pp):
    data = moves_data()[move_id]
    return {"id": move_id, "move": labels.move_name(move_id), "type": (data["type"] or "").lower(),
            "cat": data["category"].lower(), "bp": data["base_power"], "pp": pp, "max": data["pp"]}


def board_mon(record):
    """One Pokemon on a board, from the recorder's record of it."""
    return {"name": species_name(record["species"]), "species": record["species"], "types": record["types"],
            "look": record["look"], "form": record["form"], "became": record["became"], "effects": record["effects"],
            "hp": record["hp"], "max": record["max_hp"], "status": record["status"],
            "active": record["slot"] is not None, "slot": record["slot"], "boosts": record["stages"],
            "ability": labels.ability_name(record["ability"]),
            "item": labels.item_name(record["item"]) if record["item"] else None,
            "moves": [{**view, "max": min(view["max"], TRANSFORM_PP)} if record["became"] else view        # a copied move has 5 PP (053)
                      for view in (move_view(m["id"], m["pp"]) for m in record["moves"])]}


def board_view(state):
    return [[board_mon(record) for record in side["team"]] for side in state["sides"]]


ARENA_NAMES = {"weather": labels.WEATHER_NAMES, "terrain": labels.TERRAIN_WORDS, "room": {"trickroom": labels.TRICK_ROOM_NAME}}


def arena_view(arena):
    """The recorder's arena with the engine's names. sides: each side's screens, Tailwind and hazards, as {id, name, left};
    a hazard lasts, so its `left` is None and its name counts its layers."""
    names = ARENA_NAMES
    side = lambda k, v: {"id": k, "name": labels.SIDE_WORDS[k] + (f" ×{v}" if k in labels.HAZARDS and v > 1 else ""),
                         "left": None if k in labels.LASTING else v % 10 if k in labels.FUTURE else v}
    out = {kind: {"id": c["id"], "name": names[kind][c["id"]], "left": c["left"]} if (c := arena.get(kind)) else None
           for kind in names}
    out["rooms"] = [{"id": r["id"], "name": labels.ROOM_NAMES[r["id"]], "left": r["left"]} for r in arena.get("rooms") or ()]      # 053
    return {**out, "sides": [[side(k, v) for k, v in conditions.items()] for conditions in arena.get("sides") or ({}, {})]}


def _used_up(frame, state, at):
    """The item an event used up, as {id, name}; None if it was swapped, taken or is still held."""
    data = frame["data"]
    if frame["kind"] != "item" or data.get("cause") in SWAPPED or data.get("mon") not in at:
        return None
    side, i = at[data["mon"]]
    return None if state["sides"][side]["team"][i]["item"] else {"id": data["item"], "name": labels.item_name(data["item"])}


def _why(frame):
    """The engine's reason a target was spared."""
    data = frame["data"]
    if data.get("reason") == "commanding":
        return "inside Dondozo"                     # a Tatsugiri inside its Dondozo (036)
    if data.get("reason") == "vanished":
        return "vanished"                           # Phantom Force's first turn (037)
    if data.get("reason"):
        return labels.ability_or_words(data["reason"])
    if frame["kind"] == "protected":
        by = data.get("by")
        return None if by in (None, "protect") else labels.move_name(by)
    return labels.ability_name(data["ability"]) if data.get("ability") else None


class _Turn:
    def __init__(self, before, groups):
        self.groups = groups
        self.at = {m["ref"]: [s, i] for s, side in enumerate(before["sides"]) for i, m in enumerate(side["team"])}
        self.steps = []
        self.prev = before          # the state before the frame being read
        self.group = None
        self.acted = None           # this action's move step, which a send-out may have closed
        self.close()

    def close(self):
        """End the open move or ability step. A move's faints follow it, on the board the move ended on."""
        move = getattr(self, "move", None)
        if move:
            step, targets = move["step"], move["frame"]["targets"]
            for t in targets:                                       # a hit that did no damage has no frame of its own
                self.hit(self.at[t["mon"]])
            order = [self.at[t["mon"]] for t in targets]
            step["hits"].sort(key=lambda h: order.index(h["mon"]) if h["mon"] in order else len(order))
            if move["frame"]["rolled"]:                        # it could have missed, so the page says which (074)
                for h in step["hits"]:
                    if h["out"] in ("hit", "missed") and h["mon"] != step["user"]:
                        h["rolled"] = True
            for mon in move["faints"]:
                self.add({"k": "faint", "mon": mon}, step["_state"])
        self.move = self.ability = None
        self.struck = None          # whom a Future Sight is about to hit: no move step is open for it
        self.cause = None           # what a recoil, item or ability event just said is coming

    def add(self, step, state):
        step["_state"] = state
        if self.groups.get(self.group) == "residual":
            step["eot"] = True                                      # the end of the turn, after every move
        self.steps.append(step)
        return step

    def hit(self, mon):
        hits = self.move["step"]["hits"]
        for h in hits:
            if h["mon"] == mon:
                return h
        hits.append({"mon": mon, "out": "hit"})
        return hits[-1]

    def read(self, frame):
        if frame["group"] != self.group:
            self.close()
            self.acted = None
            self.group = frame["group"]
        kind, data, state = frame["kind"], frame["data"], frame["state"]
        mon = self.at.get(data.get("mon"))
        if kind == "field" and data.get("cause") == "futuresight" and data.get("end"):
            self.struck = mon
        elif kind not in ("crit", "item", "ability", "damage"):       # spared, or behind a Substitute
            self.struck = None
        if kind == "move":
            self.close()
            info = move_view(data["move"], None)
            step = self.add({"k": "move", "user": mon, "move": {k: info[k] for k in ("move", "type", "cat", "bp")},
                             "hits": [], "self": [], "notes": [], "effects": []}, state)
            if aim := AIMS.get(moves_data()[data["move"]]["target"]):
                step["aim"] = aim                               # the user's side, the foes' side or the whole field
            if data.get("unmodeled"):
                step["unmodeled"] = True                        # the engine doesn't have it: what it did is what I said (052)
            if is_supported_move(data["move"]) and move_effects(data["move"]).get("protect") in decisions.SELF_SHIELDS:
                step["guard"] = True                            # the page draws a shield
            self.move, self.acted = {"step": step, "frame": frame, "faints": []}, step
        elif kind == "switch":
            self.close()
            side, slot = mon[0], data["slot"]
            out = self.prev["sides"][side]["active"][slot]
            fainted = out is not None and self.prev["sides"][side]["team"][out]["fainted"]
            self.add({"k": "switch", "side": side, "slot": slot, "out": out, "in": mon[1],
                      "replace": fainted or self.groups[self.group] == "replace"}, state)
        elif kind == "form" and data["ability"] == "stancechange":       # it changes just before its move (042)
            self.close()
            self.add({"k": "note", "mon": mon, "text": frame["text"]}, state)
        elif kind == "mega":
            self.close()
            self.add({"k": "note", "mon": mon, "text": frame["text"], "mega": True}, state)     # the page draws its mark
        elif kind == "start":
            leads = [[s, i] for s, side in enumerate(state["sides"]) for i in side["active"] if i is not None]
            self.add({"k": "leads", "mons": leads}, state)
        elif kind in ("boost", "blocked") and data.get("cause") in ENTRY_BOOSTS:
            self.entry_boost(frame, mon)
        elif kind == "boost" and self.ability and data.get("cause") in REACTIONS:
            self.ability["boosts"].append([mon, data["stat"], data["change"]])
            self.ability["_state"] = state
        elif kind in ("damage", "heal"):
            self.hp_change(frame, mon)
        elif kind == "faint":
            if self.move:
                for h in self.move["step"]["hits"]:
                    if h["mon"] == mon:
                        h["ko"] = True
                self.move["faints"].append(mon)
            else:
                self.add({"k": "faint", "mon": mon}, state)
        elif kind == "crit" and self.move:
            self.hit(mon)["crit"] = True
        elif kind in ("recoil", "turn_end", "win"):
            self.cause = "recoil" if kind == "recoil" else None
        elif self.move:
            self.in_move(frame, mon)
        elif kind == "fail":
            self.add({"k": "cant", "mon": mon, "why": data["reason"].replace("_", " ")}, state)
        elif not (kind == "volatile" and data.get("add") in HIDDEN_VOLATILES):
            self.ability = None
            self.cause = data.get("item") if kind == "item" else data.get("ability") if kind == "ability" else None
            note = self.add({"k": "note", "mon": mon, "text": frame["text"]}, state)
            if used := _used_up(frame, state, self.at):
                note["used"] = used
            if kind == "field" and data["effect"] != "side":        # weather, terrain or Trick Room
                if data.get("end"):
                    note["over"] = True
                elif mon and data.get("cause") == state["sides"][mon[0]]["team"][mon[1]]["ability"]:
                    note["ability"] = labels.ability_name(data["cause"])
        if self.move:
            self.move["step"]["_state"] = state                      # the move's board is after all it caused
        self.prev = state

    def in_move(self, frame, mon):
        """Anything else that happens during a move: an outcome on a target, else a note."""
        kind, data = frame["kind"], frame["data"]
        step, move_id = self.move["step"], self.move["frame"]["data"]["move"]
        aimed = data.get("move") == move_id and mon is not None
        if aimed and (kind in ("protected", "immune", "missed", "blocked") or kind == "fail" and mon != step["user"]):
            h = self.hit(mon)
            h["out"] = "failed" if kind == "fail" else kind
            if _why(frame):
                h["why"] = _why(frame)
            return
        if kind == "volatile" and data.get("add") in HIDDEN_VOLATILES:
            return
        if kind in ("item", "ability"):
            self.cause = data.get(kind)
            if mon is not None:                                 # a held item or ability going off after the hit
                effect = {"mon": mon, "text": frame["text"]}
                if used := _used_up(frame, frame["state"], self.at):
                    landed = next((len(h.get("each", ())) for h in step["hits"] if h["mon"] == mon), 0)
                    # how many of its hits had landed; a Focus Sash is logged just before the hit it survives
                    effect.update(used=used, after=landed + (data.get("cause") == "survive"))
                step["effects"].append(effect)
                return
        if kind == "fail" and mon == step["user"]:
            step["failed"] = True
        step["notes"].append(frame["text"])

    def entry_boost(self, frame, mon):
        data, state = frame["data"], frame["state"]
        name, holder = labels.ability_name(data["cause"]), self.at[data["by"]]
        if not self.ability or (self.ability["ability"], self.ability["mon"]) != (name, holder):
            self.close()
            self.ability = self.add({"k": "ability", "mon": holder, "ability": name, "boosts": [], "blocked": []}, state)
        if frame["kind"] == "boost":
            self.ability["boosts"].append([mon, data["stat"], data["change"]])
        else:
            self.ability["blocked"].append(mon)
        self.ability["_state"] = state

    def hp_change(self, frame, mon):
        data, state, key = frame["data"], frame["state"], "dmg" if frame["kind"] == "damage" else "heal"
        cause, self.cause = data.get("cause") or self.cause, None
        if key == "dmg" and self.struck == mon:
            cause, self.struck = data.get("cause") or "futuresight", None
        if self.move and cause == "told":                   # a correction folds into the hit it corrects
            hit = next((h for h in self.move["step"]["hits"] if h["mon"] == mon and "dmg" in h), None)
            if key == "heal" and mon in self.move["faints"]:        # I say it survived: no knock-out to draw
                self.move["faints"].remove(mon)
                if hit:
                    hit.pop("ko", None)
            if hit:
                hit["dmg"] = max(0, hit["dmg"] + (data["amount"] if key == "dmg" else -data["amount"]))
                hit["each"] = [hit["dmg"]]
                self.move["step"]["_state"] = state
                return
        elif cause == "told" and self.correct(mon, data["amount"] if key == "dmg" else -data["amount"]):
            return
        if self.move:
            user = self.move["step"]["user"]
            aimed = any(self.at[t["mon"]] == mon for t in self.move["frame"]["targets"])
            if mon == user and (cause or not aimed):
                why = labels.cause_label(cause) if cause else "drain" if key == "heal" else "damage"
                self.move["step"]["self"].append({key: data["amount"], "why": why})
            else:
                effect = next((e for e in reversed(self.move["step"]["effects"]) if e["mon"] == mon and key not in e), None)
                if effect:                                      # a berry's heal belongs to the berry's own line
                    effect[key] = data["amount"]
                else:
                    h = self.hit(mon)
                    h[key] = h.get(key, 0) + data["amount"]
                    if key == "dmg":
                        h.setdefault("each", []).append(data["amount"])
            return
        self.ability = None
        if not cause:
            record, weather = state["sides"][mon[0]]["team"][mon[1]], state["arena"]["weather"]
            cause = record["status"] if record["status"] in ("brn", "psn", "tox") else weather["id"] if weather else "confusion"
        self.add({"k": "residual", "mon": mon, key: data["amount"], "why": labels.cause_label(cause)}, state)


    def correct(self, mon, more):
        """The HP I saw, told once the action had already sent someone out (Red Card, Dragon Tail): the hit took that much, and
        the boards since show it (055). False if the action's move didn't hurt `mon`."""
        hit = next((h for h in self.acted["hits"] if h["mon"] == mon and "dmg" in h), None) if self.acted else None
        if hit is None:
            return False
        hit["dmg"] = max(0, hit["dmg"] + more)
        hit["each"] = [hit["dmg"]]
        side, idx = mon
        for step in self.steps[next(i for i, s in enumerate(self.steps) if s is self.acted):]:
            sides = [dict(s) for s in step["_state"]["sides"]]
            team = sides[side]["team"] = list(sides[side]["team"])
            team[idx] = {**team[idx], "hp": max(0, min(team[idx]["max_hp"], team[idx]["hp"] - more))}
            step["_state"] = {**step["_state"], "sides": sides}
        return True


def turn_steps(before, frames, groups):
    """The steps of one recorded turn, or of a battle's opening. before: the recorder's state before it."""
    turn = _Turn(before, groups)
    for frame in frames:
        turn.read(frame)
    turn.close()
    if turn.steps and frames:
        turn.steps[-1]["_state"] = frames[-1]["state"]          # what no event showed, like the countdown
    for step in turn.steps:
        state = step.pop("_state")
        step["board"], step["arena"] = board_view(state), arena_view(state["arena"])
    return turn.steps
