"""A closed-sheet game (spec 027): I know my own sets, and of the opponent only the six species. What each of theirs has
shown (moves, item, ability, and the turn order I entered) narrows a guess built from usage data, and the engine plays a
stand-in set for each: what has been seen, filled in from the guess.

The stand-ins are kept steady: a move or item changes only when something seen asks for it, so a replay changes only
where it must. An item not yet seen is left off the stand-in (an item that isn't there can't make the replay show recoil
or healing nobody saw), except a Mega Stone, which does nothing until a Mega Evolution, and lets one be logged.
"""
from __future__ import annotations

from functools import lru_cache

from .. import stats
from ..belief import AbilitySeen, Belief, ItemSeen, MoveSeen, load_priors
from ..belief import factors as F
from ..belief import reference as R
from ..belief import support as S
from ..engine import turn as turn_rules
from ..engine.replay import restore
from ..engine.teams import moves_data
from ..sources.common import key
from . import api

MISS = 0.005            # a set that a clue rules out keeps 0.5% of its weight: a mistyped entry can't wipe out the guess
SHOWN = 6               # the move list shows the top 6, and any other move at LIKELY or more
LIKELY = 0.05
STONE = 0.1             # a Mega Stone at this chance or more is held by the stand-in, so a Mega Evolution can be logged
SPK = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"]
CAT = {"Physical": "physical", "Special": "special", "Status": "status"}


@lru_cache(maxsize=1)
def book():
    return load_priors()


def resolve(name):
    """A typed species name -> (the engine's species slug, its usage prior), or an ApiError that says what is close."""
    b = book()
    slug = b.names.resolve(key(name)) or b.names.resolve(name.strip().lower().replace(" ", "-"))
    if slug is None or slug not in R.species_table():
        near = ", ".join(b.names.suggest(name)[:4]) or "nothing close"
        raise api.ApiError(f"no species '{name}'. Did you mean: {near}?")
    prior = b.get(slug)
    if prior is None:
        raise api.ApiError(f"there is no usage data for {slug}")
    return slug, prior


def species_names():
    """Every species with usage data, as the start screen offers them."""
    from ..engine.steps import species_name
    return sorted(species_name(s) for s in book().species())


def preview(name):
    """What the start screen shows under a typed species, from usage data alone: its usual moves, items, ability and
    nature, each with its chance (027)."""
    slug, prior = resolve(name)
    m = Belief.from_prior(prior).marginals()
    top = lambda d, n: sorted(d.items(), key=lambda t: -t[1])[:n]
    return {"species": slug, "moves": [_move_view(x, p, False) for x, p in top(F.inclusion_of(prior.moves), 4)],
            "items": [{"name": _item_name(i), "p": round(p, 4)} for i, p in top(m["items"], 2)],
            "abilities": [{"name": _ability_name(a), "p": round(p, 4)} for a, p in top(m["abilities"], 1)],
            "natures": [{"name": n.title(), "p": round(p, 4)} for n, p in top(m["natures"], 1)]}


def _base_abilities(b, slug):
    """{ability: chance} for the species before any Mega Evolution. Usage data gives a Mega's set the Mega's ability
    (Drought for Charizard Y), which shows only once it evolves; so the chances come from its sets that don't, over the
    abilities it can have, and every one it can have is offered."""
    legal = R.legal_abilities(slug)
    out = {a: 0.0 for a in legal}
    for (_, a, mega), p in b.ia.items():
        if mega is None and a in out:
            out[a] += p
    total = sum(out.values())
    return {a: (p / total if total else 1 / len(out)) for a, p in out.items()} if out else {}


def mine_view(sets):
    """My own team in a closed-sheet game: its sets are known, so each stat is one number (027)."""
    out = {}
    for s in sets:
        base = R.species_table().get(s["species"], {}).get("stats")
        if not base:
            continue
        sp = dict(zip(SPK, map(int, s["sp"].split("/"))))
        value = stats.level50(base, s["nature"], sp)
        out[s["species"]] = {
            "stats": {k: {"lo": value[k], "hi": value[k], "likely": value[k], "sp": {"lo": sp[k], "hi": sp[k], "likely": sp[k]}} for k in SPK},
            "natures": [{"name": s["nature"].title(), "p": 1.0}], "nature_ids": [s["nature"]],
            "item": s.get("item"), "item_name": _item_name(s["item"]) if s.get("item") else None,
            "ability": _ability_name(s["ability"]) if s.get("ability") else None}
    return out


OTHER = {"attack": "special-attack", "special-attack": "attack"}


def fits(nature, spread):
    """Whether a nature and a spread make a set anyone would build. The usage data lists them apart, so a pair can clash:
    a nature lowering a stat that holds 20+ points, or raising an attacking stat with none while the other has 20+
    (Modest on 32 Atk and no SpA). The same rule as the play page's drawn sets (usage.js)."""
    shift = stats._UP_DOWN.get(nature)
    if not shift:
        return True
    up, down = shift
    v = dict(zip(SPK, map(int, spread.split("/"))))
    other = OTHER.get(up)
    return v[down] < 20 and not (other and v[up] == 0 and v[other] >= 20)


def _speed(base, nature, spread):
    return stats.level50(base, nature, dict(zip(SPK, map(int, spread.split("/")))))["speed"]


def _move_view(m, p, seen):
    d = moves_data().get(m, {})
    return {"id": m, "name": d.get("name", m), "type": (d.get("type") or "normal").lower(),
            "cat": CAT.get(d.get("category"), "status"), "bp": d.get("base_power") or 0, "p": round(p, 4),
            "seen": seen, "engine": S.move_ok(m)}


def _item_name(i):
    return "No item" if i is None else R.items().get(i, {}).get("name", i)


@lru_cache(maxsize=1)
def _abilities():
    import json
    from ..engine.teams import DATA
    data = json.loads((DATA / "abilities.json").read_text())["abilities"]
    return {k.replace("-", ""): v for k, v in data.items()}            # the data says rough-skin, usage says roughskin


def _ability_name(a):
    return _abilities().get(a.replace("-", ""), {}).get("name") or a.replace("-", " ").title()


class Sheet:
    """One of their six: its species, its usage prior, and the stand-in set the engine plays."""

    def __init__(self, slug, prior):
        self.slug, self.prior = slug, prior
        self.spec = None

    @property
    def listed(self):
        return {m for combo in self.prior.moves for m in combo}


class ClosedSheet:
    """The opponent's six, what each has shown, and the guess about the rest."""

    def __init__(self, names, who):
        self.who = who or "Opponent"
        slugs = [resolve(n) for n in names]
        if len({s for s, _ in slugs}) != len(slugs):
            raise api.ApiError("a species is named twice")
        self.sheets = [Sheet(s, p) for s, p in slugs]
        self.events = []                    # {turn, species, kind: move|item|ability, value}, in the order logged
        self._clues = (None, [])            # (what they were worked out from, the speed clues)
        for sh in self.sheets:
            sh.spec = self._fresh(sh)

    # -- what has been seen

    def sheet(self, slug):
        sh = next((s for s in self.sheets if s.slug == slug), None)
        if sh is None:
            raise api.ApiError(f"{slug} isn't one of their six")
        return sh

    def seen(self, slug, kind=None):
        return [e for e in self.events if e["species"] == slug and (kind is None or e["kind"] == kind)]

    def seen_moves(self, slug):
        return list(dict.fromkeys(e["value"] for e in self.seen(slug, "move")))

    def seen_one(self, slug, kind):
        got = self.seen(slug, kind)
        return got[-1]["value"] if got else None

    def log(self, slug, kind, value, turn, remove=False):
        """Note what one of theirs showed (or take it back). Returns True when its stand-in changed."""
        sh = self.sheet(slug)
        value = key(value)
        if kind == "move":
            if not R.can_learn(slug, value) and value not in sh.listed:
                raise api.ApiError(f"{slug} can't learn {value}")
            if not remove and value not in self.seen_moves(slug) and len(self.seen_moves(slug)) >= 4:
                raise api.ApiError(f"four of its moves are already seen: {', '.join(self.seen_moves(slug))}")
        elif kind == "item":
            if not R.is_item(value):
                raise api.ApiError(f"no item '{value}'")
        elif kind == "ability":
            if value not in R.legal_abilities(slug):
                raise api.ApiError(f"{slug} can't have {value}")
        else:
            raise api.ApiError("say a move, an item or an ability")
        if remove:
            self.events = [e for e in self.events if not (e["species"] == slug and e["kind"] == kind and e["value"] == value)]
        else:
            if kind != "move":                                   # one item and one ability: the newest says
                self.events = [e for e in self.events if not (e["species"] == slug and e["kind"] == kind)]
            if not any(e["species"] == slug and e["kind"] == kind and e["value"] == value for e in self.events):
                self.events.append({"turn": turn, "species": slug, "kind": kind, "value": value})
        was = sh.spec
        sh.spec = self._steady(sh)
        return sh.spec != was

    def drop_after(self, turn):
        """Going back to `turn`: what was seen in the turns after it goes."""
        self.events = [e for e in self.events if e["turn"] <= turn]
        changed = False
        for sh in self.sheets:
            was = sh.spec
            sh.spec = self._steady(sh)
            changed |= sh.spec != was
        return changed

    # -- the guess

    def belief(self, sh, events=None, clues=()):
        """The guess about one of theirs: its usage prior, given what was seen and the speed clues. A seen move the data
        never lists isn't asked of the prior (that would leave only the few sets the prior can bend to hold it); it is
        simply known, and the other moves share the slots left."""
        events = self.events if events is None else events
        b = Belief.from_prior(sh.prior)
        ns = {k: p * (1.0 if fits(*k) else MISS) for k, p in b.ns.items()}         # a nature that clashes with its spread
        total = sum(ns.values())
        if total > 0:
            b = b._with(ns={k: p / total for k, p in ns.items()})
        listed = sh.listed
        for e in events:
            if e["species"] != sh.slug:
                continue
            if e["kind"] == "move" and e["value"] in listed:
                b = b.condition(MoveSeen(e["value"]))
            elif e["kind"] == "item":
                b = b.condition(ItemSeen(e["value"]))
            elif e["kind"] == "ability":
                b = b.condition(AbilitySeen(e["value"]))
        for c in clues:
            if c["species"] == sh.slug:
                b = self._speed_clue(b, c)
        return b

    @staticmethod
    def _speed_clue(b, c):
        ns, kept = {}, 0.0
        for k, p in b.ns.items():
            w = max(MISS, c["fits"](*k))
            ns[k] = p * w
            kept += p * w
        if kept <= 0:
            return b
        return b._with(ns={k: v / kept for k, v in ns.items()})

    def moves(self, sh, b, events=None):
        """{move: chance it is in the set}: seen moves at 1."""
        events = self.events if events is None else events
        seen = list(dict.fromkeys(e["value"] for e in events if e["species"] == sh.slug and e["kind"] == "move"))
        unlisted = [m for m in seen if m not in sh.listed]
        share = max(0, 4 - len(unlisted)) / 4
        out = {m: p * share for m, p in F.inclusion_of(b.moves).items()}
        for m in seen:
            out[m] = 1.0
        return out

    # -- the stand-in the engine plays

    def _fresh(self, sh):
        return self._steady(sh, fresh=True)

    def _steady(self, sh, fresh=False):
        """What has been seen, then what the stand-in already had, then the guess's likeliest: four moves the engine
        knows, an item only if seen (or a likely Mega Stone), the likeliest ability, nature and spread."""
        b = self.belief(sh, clues=self.clues_for(sh.slug))
        old = sh.spec or {}
        incl = self.moves(sh, b)
        seen = [m for m in self.seen_moves(sh.slug) if S.move_ok(m)]
        keep = [] if fresh else [m for m in old.get("moves", []) if m not in seen and S.move_ok(m)]
        likely = [m for m, _ in sorted(incl.items(), key=lambda t: -t[1]) if S.move_ok(m)]
        moves = list(dict.fromkeys(seen + keep + likely))[:4]
        item = self.seen_one(sh.slug, "item")
        if item is None:
            m = b.marginals()
            stones = {i: p for i, p in m["items"].items() if i and R.is_mega_stone(i)}
            stone = max(stones, key=stones.get) if stones else None
            item = stone if stone and stones[stone] >= STONE else None
        ability = self.seen_one(sh.slug, "ability")
        if ability is None:
            abil = {}
            for (i, a, mega), p in b.ia.items():
                if mega is None:
                    abil[a] = abil.get(a, 0.0) + p
            legal = [a for a in sorted(abil, key=lambda a: -abil[a]) if S.ability_ok(a) and a in R.legal_abilities(sh.slug)]
            ability = legal[0] if legal else sorted(R.legal_abilities(sh.slug))[0]
        nature, spread = max(b.ns, key=b.ns.get) if b.ns else ("hardy", "0/0/0/0/0/0")
        return {"species": sh.slug, "ability": ability, "item": item, "nature": nature, "sp": spread, "moves": moves}

    def specs(self):
        return [dict(sh.spec) for sh in self.sheets]

    # -- speed clues, from the order I entered

    def clues_for(self, slug):
        return [c for c in self._clues[1] if c["species"] == slug]

    def work_out_clues(self, game):
        """Each pair of moves I entered back to back, one theirs and one mine, at the same priority: the order says
        which was faster. The engine says what each one's Speed would be (stages, Tailwind, Trick Room, paralysis, a
        Choice Scarf), so no rule is copied here. A Mega Evolution that turn, or a switch, leaves the pair out."""
        stamp = (len(game.record["turns"]), len(game.snaps), tuple((e["species"], e["kind"], e["value"]) for e in self.events))
        if self._clues[0] == stamp:
            return False, False
        clues = []
        for k, t in enumerate(game.record["turns"]):
            real = t.get("real") or {}
            entered = real.get("entered") or {}
            said, mega, order = entered.get("said") or {}, entered.get("mega") or {}, entered.get("order") or []
            if k >= len(game.snaps) - 1 or any(mega.values()):
                continue
            moving = [tuple(o) for o in order if "move" in (said.get(f"{o[0]},{o[1]}") or {})]
            for a, b in zip(moving, moving[1:]):
                if a[0] == b[0]:
                    continue
                clue = self._pair(game.snaps[k], t["turn"], a, b, said)
                if clue:
                    clues.append(clue)
        new = [(c["turn"], c["species"], c["text"]) for c in clues] != [(c["turn"], c["species"], c["text"]) for c in self._clues[1]]
        self._clues = (stamp, clues)
        changed = False
        for sh in self.sheets:
            was = sh.spec
            sh.spec = self._steady(sh)
            changed |= sh.spec != was
        return new, changed

    def _pair(self, snap, turn, a, b, said):
        battle = restore(snap)
        theirs, mine = (a, b) if a[0] == 1 else (b, a)
        foe, me = battle.mon(*theirs), battle.mon(*mine)
        if foe is None or me is None:
            return None
        sh = next((s for s in self.sheets if s.slug == foe.species or foe.species.startswith(s.slug + "-")), None)
        if sh is None:
            return None
        move_of = lambda o: said[f"{o[0]},{o[1]}"]["move"]
        try:
            if turn_rules.move_priority(battle, foe, move_of(theirs)) != turn_rules.move_priority(battle, me, move_of(mine)):
                return None
        except KeyError:
            return None
        first = a == theirs
        rev = bool(battle.arena.get("trick_room"))
        mine_speed = turn_rules.speed(battle, me)
        base = R.species_table()[foe.species]["stats"]
        item_seen = self.seen_one(sh.slug, "item")
        scarf = 0.0
        if item_seen is None:
            scarf = self.belief(sh).marginals()["items"].get("choicescarf", 0.0)

        def holds(raw, item):
            was_spe, was_item = foe.stats["spe"], foe.item
            foe.stats["spe"], foe.item = raw, item
            try:
                s = turn_rules.speed(battle, foe)
            finally:
                foe.stats["spe"], foe.item = was_spe, was_item
            if s == mine_speed:
                return 0.5
            goes_first = (s > mine_speed) != rev
            return 1.0 if goes_first == first else 0.0

        def fits(nature, spread):
            raw = _speed(base, nature, spread)
            if item_seen is not None:
                return holds(raw, item_seen)
            return scarf * holds(raw, "choicescarf") + (1 - scarf) * holds(raw, None)

        from ..engine.steps import species_name
        word = "before" if first else "after"
        need = (f"Speed {mine_speed + 1} or more" if first != rev else f"Speed {mine_speed - 1} or less")
        return {"turn": turn, "species": sh.slug, "fits": fits,
                "text": f"moved {word} {species_name(me.species)} ({mine_speed}): {need}{' (Trick Room)' if rev else ''}"}

    # -- what the page shows

    def view(self, game):
        """Per species: the guess's moves (with every move it can learn, for the search), items, abilities, natures, its
        Speed range, the sheet so far, and a note for each thing that taught something."""
        out = {"who": self.who, "species": {}}
        for sh in self.sheets:
            clues = self.clues_for(sh.slug)
            b = self.belief(sh, clues=clues)
            m = b.marginals()
            incl = self.moves(sh, b)
            seen = self.seen_moves(sh.slug)
            learn = sorted(set(R.learnsets().get(sh.slug, set())) | set(incl) | set(seen))
            moves = sorted((_move_view(x, incl.get(x, 0.0), x in seen) for x in learn if x in moves_data()),
                           key=lambda v: (-v["seen"], -v["p"], v["name"]))
            top = lambda d, f, n: [{"id": k, "name": f(k), "p": round(v, 4)} for k, v in sorted(d.items(), key=lambda t: -t[1])[:n] if v > 0.0005]
            base = R.species_table()[sh.slug]["stats"]
            spe = {}
            for (n, s), p in b.ns.items():
                v = _speed(base, n, s)
                spe[v] = spe.get(v, 0.0) + p
            live = [v for v, p in spe.items() if p > 0.01] or list(spe)
            out["species"][sh.slug] = {
                "stats": self._stat_ranges(base, b),
                "nature_ids": [k for k, _ in sorted(m["natures"].items(), key=lambda t: -t[1])[:2]],
                "moves": moves, "items": top(m["items"], _item_name, 8), "abilities": top(_base_abilities(b, sh.slug), _ability_name, 3),
                "natures": top(m["natures"], str.title, 4), "speed": [min(live), max(live)] if live else None,
                "seen": {"moves": seen, "item": self.seen_one(sh.slug, "item"), "ability": self.seen_one(sh.slug, "ability")},
                "seen_names": {"item": _item_name(self.seen_one(sh.slug, "item")) if self.seen_one(sh.slug, "item") else None,
                               "ability": _ability_name(self.seen_one(sh.slug, "ability")) if self.seen_one(sh.slug, "ability") else None},
                "playing": {"moves": [moves_data().get(x, {}).get("name", x) for x in sh.spec["moves"]],
                            "item": _item_name(sh.spec["item"]) if sh.spec["item"] else None, "ability": _ability_name(sh.spec["ability"])},
                "notes": self._notes(sh)}
        return out

    @staticmethod
    def _stat_ranges(base, b):
        """Each stat's likeliest value and the range still likely (natures and spreads at 1% or more), at level 50.
        They move only as the guess at nature and spread does: from turn order now, and damage later (028)."""
        vals, pts = {}, {}
        for (n, s), p in b.ns.items():
            sp = dict(zip(SPK, map(int, s.split("/"))))
            for stat, v in stats.level50(base, n, sp).items():
                d = vals.setdefault(stat, {})
                d[v] = d.get(v, 0.0) + p
                e = pts.setdefault(stat, {})
                e[sp[stat]] = e.get(sp[stat], 0.0) + p
        out = {}
        span = lambda d: [v for v, p in d.items() if p > 0.01] or list(d)
        nature, spread = max(b.ns, key=b.ns.get)          # the likeliest whole set, so its points add up as a set's do
        sp_of = dict(zip(SPK, map(int, spread.split("/"))))
        value_of = stats.level50(base, nature, sp_of)
        for stat, d in vals.items():
            live, sp = span(d), span(pts[stat])
            out[stat] = {"lo": min(live), "hi": max(live), "likely": value_of[stat],
                         "sp": {"lo": min(sp), "hi": max(sp), "likely": sp_of[stat]}}
        return out

    def _notes(self, sh):
        """For each thing that taught something about this one, in order: the turn, what it was, and what moved."""
        notes, events = [], []
        clues = []
        steps = [("event", e) for e in self.events if e["species"] == sh.slug] + [("clue", c) for c in self.clues_for(sh.slug)]
        steps.sort(key=lambda t: (t[1]["turn"], t[0] == "clue"))
        for kind, x in steps:
            before = self.belief(sh, events, clues)
            if kind == "event":
                events = events + [x]
            else:
                clues = clues + [x]
            after = self.belief(sh, events, clues)
            if kind == "event" and x["kind"] == "move":
                was = self.moves(sh, before, events[:-1]).get(x["value"], 0.0)
                name = moves_data().get(x["value"], {}).get("name", x["value"])
                text = f"{name}: " + (f"was {_pct(was)} likely" if x["value"] in sh.listed else "not in the usage data")
                if not S.move_ok(x["value"]):
                    text += " · the engine can't play it yet"
                notes.append({"turn": x["turn"], "move": x["value"], "move_name": name, "text": text})
            elif kind == "event":
                f = "items" if x["kind"] == "item" else "abilities"
                was = before.marginals()[f].get(x["value"], 0.0)
                name = _item_name(x["value"]) if x["kind"] == "item" else _ability_name(x["value"])
                notes.append({"turn": x["turn"], "move": None, "text": f"{name}: was {_pct(was)} likely"})
            else:
                bn, an = before.marginals()["natures"], after.marginals()["natures"]
                lead = max(an, key=lambda n: abs(an.get(n, 0) - bn.get(n, 0))) if an else None     # the nature it moved most
                moved = f" · {lead.title()} {_pct(bn.get(lead, 0))} → {_pct(an.get(lead, 0))}" if lead else ""
                if lead and abs(an.get(lead, 0) - bn.get(lead, 0)) < 0.01:
                    moved = " · no change"
                notes.append({"turn": x["turn"], "move": None, "text": x["text"] + moved, "speed": True})
        return notes


def _pct(p):
    return "100%" if p >= 0.995 else f"{p * 100:.1f}%" if p < 0.1 else f"{round(p * 100)}%"


class ClosedMixin:
    """The closed-sheet half of `Play`: starting one, logging what theirs showed, and keeping the stand-ins in the game."""

    def _closed_start(self, request):
        ask = request.get("closed")
        if not isinstance(ask, dict) or not isinstance(ask.get("species"), list):
            raise api.ApiError("name the opponent's six")
        names = [str(n).strip() for n in ask["species"] if str(n).strip()]
        if not 4 <= len(names) <= 6:
            raise api.ApiError("name four to six of the opponent's Pokémon")
        self.closed = ClosedSheet(names, str(ask.get("name") or "").strip() or "Opponent")
        self.vs = {"name": self.closed.who, "team": self.closed.specs()}

    def _closed_off(self):
        self.closed = None
        self.vs = self.vs_file

    @property
    def is_closed(self):
        return bool(self.game is not None and getattr(self.game, "closed", False) and self.closed)

    def _closed_turn(self):
        return len(self.game.record["turns"]) + 1

    def _closed_apply(self):
        """The stand-ins as they now are go into the game, and the game is played again from the opening."""
        g = self.game
        specs = {s["species"]: s for s in self.closed.specs()}
        self.vs = {"name": self.closed.who, "team": self.closed.specs()}
        for i, spec in enumerate(g.teams[1]):
            new = specs.get(spec["species"])
            if new is not None:
                g.teams[1][i] = {**new, **({"hp": spec["hp"]} if "hp" in spec else {})}
        g.record["closed"] = {"who": self.closed.who, "six": [sh.slug for sh in self.closed.sheets], "seen": self.closed.events}
        if g.stage == "play":
            self._rebuild()

    def seen(self, request):
        """Log what one of theirs showed: {species, move | item | ability, remove}. When its stand-in changes, the game is
        played again with it. `playable` is false for a move the engine can't play yet."""
        if not self.is_closed:
            raise api.ApiError("this isn't a closed-sheet game")
        g = self.game
        species = request.get("species")
        kinds = [k for k in ("move", "item", "ability") if request.get(k)]
        if not isinstance(species, str) or len(kinds) != 1:
            raise api.ApiError("say the species, and one move, item or ability")
        kind = kinds[0]
        before = [dict(e) for e in self.closed.events]
        changed = self.closed.log(species, kind, str(request[kind]), self._closed_turn(), bool(request.get("remove")))
        if changed:
            try:
                self._closed_apply()
            except (api.ApiError, ValueError) as e:
                self.closed.events = before
                for sh in self.closed.sheets:
                    sh.spec = self.closed._steady(sh)
                self._closed_apply()
                raise api.ApiError(f"the game can't be played again with that: {e}") from None
        playable = kind != "move" or S.move_ok(key(str(request[kind])))
        return {"game": self.view(0 if changed else len(g.nodes) - 1), "playable": playable}

    def _closed_after(self, name, request, reply):
        """After a turn is played, a send-in said or a turn reopened: what was seen after a reopened turn goes, and the
        order I entered teaches the guess about Speed."""
        g = self.game
        if name == "reopen":
            self.closed.drop_after(request.get("turn"))
        new, changed = self.closed.work_out_clues(g)
        if changed or name == "reopen":
            self._closed_apply()
            return {**reply, "game": self.view(0)}
        g.record["closed"] = {"who": self.closed.who, "six": [sh.slug for sh in self.closed.sheets], "seen": self.closed.events}
        if new and reply.get("game"):                     # the guess learned something: the reply shows it
            return {**reply, "game": self.view(reply["game"]["at"])}
        return reply
