"""A closed-sheet game (spec 027): I know my own sets, and of the opponent only the six species. What each of theirs has
shown (moves, item, ability, and the turn order I entered) narrows a guess built from usage data, and the engine plays a
stand-in set for each: what has been seen, filled in from the guess.

The stand-ins are kept steady: a move or item changes only when something seen asks for it, so a replay changes only
where it must. An item not yet seen is left off the stand-in (an item that isn't there can't make the replay show recoil
or healing nobody saw), except a Mega Stone, which does nothing until a Mega Evolution, and lets one be logged.
"""
from __future__ import annotations

import json
import random
import time
from functools import lru_cache

from .. import rustbin, stats
from ..belief import AbilitySeen, Belief, ItemSeen, MoveSeen, load_priors
from ..belief import factors as F
from ..belief import reference as R
from ..belief import support as S
from ..engine import decisions, turn as turn_rules
from ..engine.errors import Unsupported
from ..engine.pipeline.substitute import behind
from ..engine.replay import restore
from ..engine.rng import TellingRng
from ..engine.teams import moves_data
from ..solver import preview as previewing
from ..sources.common import key
from . import api

MISS = 0.005            # a set that a clue rules out keeps 0.5% of its weight: a mistyped entry can't wipe out the guess
SHOWN = 6               # the move list shows the top 6, and any other move at LIKELY or more
LIKELY = 0.05
SAMPLES = 256          # sets drawn from the guess for each of theirs, for the search to draw from (029)
STONE = 0.1             # a Mega Stone at this chance or more is held by the stand-in, so a Mega Evolution can be logged
SPK = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"]
STAT_NAME = {"hp": "HP", "attack": "Attack", "defense": "Defense", "special-attack": "Sp. Atk", "special-defense": "Sp. Def",
             "speed": "Speed"}
SHORT = {"attack": "atk", "defense": "def", "special-attack": "spa", "special-defense": "spd", "speed": "spe"}
ROUNDING = 0.01         # the page shows HP to 1%, so an entered share may be off by this much
CAT = {"Physical": "physical", "Special": "special", "Status": "status"}
LEAD_SHOW = 15.0        # the lead search (035) shows what it has from here on (076), once it has looked beyond its shortlist
LEAD_SECONDS = 90.0     # and goes on improving it until then, as long as team preview lasts
LEAD_MINE, LEAD_THEIRS = 5, 3   # it shows my top 5 brings and their top 3 lead pairs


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


def species_list():
    """Every species with usage data, as the start screen's search offers them (033): {id, name, types, use}, `use` its
    share of tournament teams, most used first. No Megas: team preview shows the base form."""
    from .catalog import catalog
    c = catalog()
    usage = c["usage"]
    out = [{"id": sp["id"], "name": sp["name"], "types": sp["types"], "use": usage[sp["id"]]["use"]}
           for sp in c["species"] if sp["id"] in usage and book().get(sp["id"]) is not None]
    return sorted(out, key=lambda x: (-x["use"], x["name"]))


def preview(name):
    """What the start screen shows on one of their tiles, from usage data alone (027, 033): its types, six likeliest
    moves, three likeliest items, its usual ability before any Mega Evolution, and its nature, each with its chance."""
    slug, prior = resolve(name)
    b = Belief.from_prior(prior)
    m = b.marginals()
    top = lambda d, n: sorted(d.items(), key=lambda t: -t[1])[:n]
    return {"species": slug, "types": list(R.species_table()[slug]["types"]),
            "moves": [_move_view(x, p, False) for x, p in top(F.inclusion_of(prior.moves), 6)],
            "items": [{"id": i, "name": _item_name(i), "p": round(p, 4)} for i, p in top(m["items"], 3) if i],
            "megas": _likely_megas(m["items"], slug),
            "abilities": [{"name": _ability_name(a), "p": round(p, 4)} for a, p in _ranked_abilities(b, slug)[:1]],
            "natures": [{"name": n.title(), "p": round(p, 4)} for n, p in top(m["natures"], 1)]}


def stones_of(slug):
    """[(stone, the Mega form it makes of `slug`)] the engine can play, in name order."""
    from types import SimpleNamespace
    from ..engine import mega
    out = []
    for stone in sorted(mega._mega_stone_ids()):
        form = mega.form_for(SimpleNamespace(item=stone, species=slug))
        if form and S.item_ok(stone) and S.ability_ok(mega.form_ability(form)):
            out.append((stone, form))
    return out


def _likely_megas(items, slug):
    """What the preview shows of its Megas: each with a stone it holds often enough for the stand-in to have it."""
    from types import SimpleNamespace
    from .board import evolves
    return [{**evolves(SimpleNamespace(item=stone, species=slug)), "p": round(items[stone], 4)}
            for stone, _ in sorted(stones_of(slug), key=lambda t: -items.get(t[0], 0)) if items.get(stone, 0) >= STONE]


def _ranked_abilities(b, slug):
    """[(ability, chance)] before any Mega Evolution, likeliest first; a tie goes to the species' own first listed."""
    entry = R.species_table()[slug]
    listed = [key(a) for a in list(entry["abilities"]) + ([entry["hidden_ability"]] if entry.get("hidden_ability") else [])]
    rank = lambda a: listed.index(a) if a in listed else len(listed)
    return sorted(_base_abilities(b, slug).items(), key=lambda t: (-round(t[1], 9), rank(t[0])))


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
            "aim": "one" if d.get("target") in decisions.ONE_TARGET else {"allAdjacentFoes": "foes", "allAdjacent": "all"}.get(d.get("target")),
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
        self.used = {}                      # {species: moves I logged for it}, as of the last turn recorded (052)
        self._clues = (None, [])            # (what they were worked out from, the speed and damage clues)
        self._hits = {}                     # per recorded turn: (what its damage clues were read from, the clues)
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

    def shown_moves(self, slug):
        """Every move it has shown: noted on its sheet, or used in a turn I logged (052)."""
        return list(dict.fromkeys(self.seen_moves(slug) + self.used.get(slug, [])))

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

    def was_illusion(self, looked, slug, since):
        """What `looked` seemed to show from turn `since` on was `slug` behind an Illusion: it goes on that one's sheet,
        where it can have it. Returns the events as they were."""
        before = [dict(e) for e in self.events]
        for e in self.events:
            can = e["kind"] == "item" or e["kind"] == "move" and (R.can_learn(slug, e["value"]) or e["value"] in self.sheet(slug).listed)
            if e["species"] == looked and e["turn"] >= since and can:
                e["species"] = slug
        self.restand()
        return before

    def restand(self):
        for sh in self.sheets:
            sh.spec = self._steady(sh)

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
                b = self._damage_clue(b, c) if "joint" in c else self._speed_clue(b, c)
        return b

    @staticmethod
    def _damage_clue(b, c):
        """A hit bears on nature and spread and on item and ability together (Technician, a Life Orb): each side is
        weighed by how well it fits, averaged over the other side as the guess has it now."""
        joint, ia_map = c["joint"], c["ia_map"]
        ia_total, ns_total = sum(b.ia.values()) or 1.0, sum(b.ns.values()) or 1.0
        fit = lambda k, j: 1.0 if k not in joint or ia_map.get(j) not in joint[k] else float(joint[k][ia_map[j]])
        ns = {k: p * max(MISS, sum(q / ia_total * fit(k, j) for j, q in b.ia.items())) for k, p in b.ns.items()}
        ia = {j: q * max(MISS, sum(p / ns_total * fit(k, j) for k, p in b.ns.items())) for j, q in b.ia.items()}
        n_kept, i_kept = sum(ns.values()), sum(ia.values())
        if n_kept <= 0 or i_kept <= 0:
            return b
        return b._with(ns={k: v / n_kept for k, v in ns.items()}, ia={j: v / i_kept for j, v in ia.items()})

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
        used = [m for m in self.used.get(sh.slug, []) if S.move_ok(m)]      # played in a turn: it can't lose it (052)
        moves = list(dict.fromkeys(seen + used + keep + likely))[:4]
        item = self.seen_one(sh.slug, "item")
        if item is not None and not S.item_ok(item):
            item = None                                          # on the sheet, but the engine can't play it (052)
        elif item is None:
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
            ability = legal[0] if legal else S.INERT_ABILITY     # none it can have is one the engine plays (Lopunny's Cute Charm)
        nature, spread = max(b.ns, key=b.ns.get) if b.ns else ("hardy", "0/0/0/0/0/0")
        return {"species": sh.slug, "ability": ability, "item": item, "nature": nature, "sp": spread, "moves": moves}

    def specs(self):
        return [dict(sh.spec) for sh in self.sheets]

    # -- the sets the search draws from (029)

    def drawn_sets(self, battle, seed, side=1, n=SAMPLES):
        """Per Pokémon of `side` in the battle: None, or [{w, set}] sampled from the guess with its clues, duplicates
        merged. What was seen is in every set; an item the field has changed (eaten, knocked off) stays as the field has
        it; a move, item or ability the engine can't play is left out (the inert ability stands in)."""
        out = []
        for mon in battle.sides[side].team:
            sh = next((x for x in self.sheets if x.slug == mon.species), None)
            if sh is None or sh.spec is None:
                out.append(None)
                continue
            b = self.belief(sh, clues=self.clues_for(sh.slug))
            rng = random.Random(f"{seed}/{sh.slug}")
            seen = [m for m in self.seen_moves(sh.slug) if S.move_ok(m)]
            seen_item, seen_ability = self.seen_one(sh.slug, "item"), self.seen_one(sh.slug, "ability")
            changed = mon.item != sh.spec.get("item")
            counts = {}
            for _ in range(n):
                h = b.sample(rng)
                moves = list(dict.fromkeys(seen + [m for m in h.moves if S.move_ok(m)]))[:4]
                item = mon.item if changed else seen_item if seen_item is not None else h.item
                item = item if item and S.item_ok(item) else None
                ability = seen_ability or (h.ability if h.mega_form is None else sh.spec["ability"])
                if not (S.ability_ok(ability) and ability in R.legal_abilities(sh.slug)):
                    ability = S.INERT_ABILITY if not S.ability_ok(sh.spec["ability"]) else sh.spec["ability"]
                k = (tuple(moves), item, ability, h.nature, h.spread)
                counts[k] = counts.get(k, 0) + 1
            out.append([{"w": c / n, "set": {"species": sh.slug, "moves": list(mv), "item": item, "ability": ability,
                                             "nature": nature, "sp": spread}}
                        for (mv, item, ability, nature, spread), c in counts.items()])
        return out

    # -- speed clues, from the order I entered

    def clues_for(self, slug):
        return [c for c in self._clues[1] if c["species"] == slug]

    def work_out_clues(self, game):
        """Each pair of moves I entered back to back, one theirs and one mine, at the same priority: the order says
        which was faster. The engine says what each one's Speed would be (stages, Tailwind, Trick Room, paralysis, a
        Choice Scarf), so no rule is copied here. A Mega Evolution that turn, or a switch, leaves the pair out."""
        stamp = (len(game.record["turns"]), len(game.snaps), tuple((e["species"], e["kind"], e["value"]) for e in self.events),
                 _hp_entered(game))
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
        clues += self._damage_clues(game)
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
        if foe is None or me is None or any("transformed" in m.volatiles for m in (foe, me)):
            return None                                  # a Ditto's Speed is the other side's (053)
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

    # -- damage clues, from the HP I entered

    def _damage_clues(self, game):
        """Each hit between one of theirs and one of mine whose HP I set on its card, read from the engine's own replay of
        the turn (what I told, the order, my corrections), so whatever came before it that turn counts. A turn's clues
        are kept until its state, its record or what was seen changes."""
        out = []
        for k, t in enumerate(game.record["turns"]):
            fixes = (t.get("real") or {}).get("fixes") or {}
            if k >= len(game.snaps) - 1 or not any(isinstance(f, dict) and "hp" in f for fix in fixes.values()
                                                   if isinstance(fix, dict) for f in fix.values()):
                continue
            stamp = json.dumps([game.snaps[k], t, self.events, [sh.spec for sh in self.sheets]], sort_keys=True, default=str)
            if self._hits.get(k, (None,))[0] != stamp:
                self._hits[k] = (stamp, self._read_hits(game.snaps[k], t, fixes))
            out += self._hits[k][1]
        for k in [k for k in self._hits if k >= len(game.record["turns"])]:
            del self._hits[k]
        return out

    def _read_hits(self, snap, turn, fixes):
        from .real import play_recorded
        battle = restore(snap)
        seen, later = [], {}
        told = TellingRng.expand_hits((turn.get("real") or {}).get("told") or {})

        def observe(ctx, target, crit, hits, count, parental):
            user = ctx.user
            if parental or user.side == target.side or behind(ctx, target):
                return                                   # a hit that something else moves in the same action isn't read
            if any("transformed" in m.volatiles for m in (user, target)):
                return                                   # a Ditto hits and takes hits with the other side's stats (053)
            if hits > 1:                                 # a later hit of a multi-hit move: read with its first
                if (user.ref, target.ref) in later:
                    later[(user.ref, target.ref)]["crit"] |= bool(crit)
                return
            ks = (1,) if count == 1 else _hit_counts(ctx, user, target, count, told)
            if not ks:
                return                                   # a hit whose power changes each time (Triple Axel, Beat Up)
            slot = battle_slot(ctx.battle, user)
            key_ = f"{user.side},{slot}"
            fix = (fixes.get(key_) or {}).get(f"{target.side}:{target.idx}") or {}
            if "hp" not in fix:
                return                                   # an HP left as the engine had it is the stand-in's own roll
            foe = user if user.side == 1 else target
            sh = self._sheet_of(foe.species)
            if sh is None:
                return
            entered = fix["hp"] / target.max_hp
            joint, ia_map, own = self._hit_fits(ctx, target, crit, foe, sh, entered, target.hp, ks)
            seen.append({"key": key_, "ref": (target.side, target.idx), "before": target.hp, "max": target.max_hp,
                         "own": own, "joint": joint, "ia_map": ia_map, "sh": sh, "entered": entered, "dealt": foe is user,
                         "move": ctx.move_id, "user": user.species, "target": target.species,
                         "category": ctx.move["category"], "ks": ks, "crit": False})
            if count > 1:
                later[(user.ref, target.ref)] = seen[-1]

        battle.hit_seen = observe
        try:
            reply = play_recorded(battle, turn, turn["seed"])
        except api.ApiError:
            return []
        cards = {c["key"]: c for c in reply.get("cards", [])}
        out = []
        for h in seen:
            card = cards.get(h["key"])
            if card is None:
                continue
            side, idx = h["ref"]
            hp = card["engine"][f"{side}:{idx}"]["hp"]
            if h["crit"]:
                continue                                 # a later hit of it was a critical hit: its sum isn't read
            lo, hi = h["own"]
            if len(h["ks"]) > 1:
                pass                                     # how many times it hit isn't told: the engine's count is a guess
            elif not h["before"] - min(h["ks"][0] * hi, h["before"]) <= hp <= h["before"] - min(h["ks"][0] * lo, h["before"]):
                continue                                 # something else moved its HP in that action (a berry, a drain)
            name = moves_data()[h["move"]]["name"]
            from ..engine.steps import species_name
            times = f" in {h['ks'][0]} hits" if h["ks"] != (1,) and len(h["ks"]) == 1 else ""
            text = (f"{name} took {species_name(h['target'])} from {round(100 * h['before'] / h['max'])}% "
                    f"to {round(100 * h['entered'])}%{times}")
            if h["dealt"]:
                bears = ["attack" if h["category"] == "Physical" else "special-attack"]
            else:
                bears = ["hp", "defense" if h["category"] == "Physical" else "special-defense"]
            out.append({"turn": turn["turn"], "species": h["sh"].slug, "joint": h["joint"], "ia_map": h["ia_map"],
                        "text": text, "damage": True, "bears": bears,
                        **({"move_name": name} if h["dealt"] else {"hit_by": name})})
        return out

    def _sheet_of(self, species):
        return next((s for s in self.sheets if s.slug == species or species.startswith(s.slug + "-")), None)

    def _hit_fits(self, ctx, target, crit, foe, sh, entered, before, ks=(1,)):
        """({(nature, spread): {(item, ability): does this hit leave `target` at the share I entered}}, {the guess's
        (item, ability, mega): the (item, ability) it plays now}, the stand-in's own damage range [lo, hi]). Each candidate is worn by `foe` for the
        two end rolls, 85 and 100, and taken off again. ks: the hit counts it may have had; a multi-hit move fits if
        any of them, each hit as this first one, leaves the HP I entered, and its [lo, hi] is one hit's."""
        from ..engine.pipeline.hit import roll_damage
        b = self.belief(sh)
        base = _base_stats(foe)
        kept = {f: getattr(foe, f) for f in ("stats", "max_hp", "hp", "item", "ability")}
        was_share = foe.hp / foe.max_hp
        took = foe is target

        def span():
            lo, hi = (roll_damage(ctx, target, crit, r) for r in (85, 100))
            return (_capped(target, lo), _capped(target, hi)) if ks == (1,) else (lo, hi)

        own = span()
        ia_map = {(item, ability, mega): (item, ability if (mega is None or foe.mega) else kept["ability"])
                  for (item, ability, mega) in b.ia}         # a Mega's ability only once it has evolved
        sets = set(ia_map.values())
        out = {}
        try:
            for (n, spread) in b.ns:
                sp = dict(zip(SPK, map(int, spread.split("/"))))
                full = stats.level50(base, n, sp)
                foe.stats = {**kept["stats"], **{SHORT[k]: v for k, v in full.items() if k in SHORT}}
                foe.max_hp = full["hp"] if not foe.mega else kept["max_hp"]
                foe.hp = max(1, round(was_share * foe.max_hp)) if kept["hp"] else 0
                row = out[(n, spread)] = {}
                for item, ability in sets:
                    foe.item, foe.ability = item, ability
                    lo, hi = span()
                    hp = target.hp
                    row[(item, ability)] = any((hp - min(k * hi, hp)) / target.max_hp - ROUNDING <= entered
                                               <= (hp - min(k * lo, hp)) / target.max_hp + ROUNDING for k in ks)
        finally:
            for f, v in kept.items():
                setattr(foe, f, v)
        return out, ia_map, own

    # -- what the page shows

    def view(self, game):
        """Per species: the guess's moves (with every move it can learn, for the search), items, abilities, natures, its
        Speed range, the sheet so far, and a note for each thing that taught something."""
        from ..engine.steps import species_name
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
                "slug": sh.slug, "name": species_name(sh.slug),
                "stats": self._stat_ranges(base, b),
                "nature_ids": [k for k, _ in sorted(m["natures"].items(), key=lambda t: -t[1])[:2]],
                "moves": moves, "items": top(m["items"], _item_name, 8), "abilities": top(_base_abilities(b, sh.slug), _ability_name, 3),
                "stones": [{"id": s, "form": f, "name": species_name(f)} for s, f in stones_of(sh.slug)
                           if self.seen_one(sh.slug, "item") in (None, s)],
                "natures": top(m["natures"], str.title, 4), "speed": [min(live), max(live)] if live else None,
                "seen": {"moves": seen, "item": self.seen_one(sh.slug, "item"), "ability": self.seen_one(sh.slug, "ability")},
                "seen_names": {"item": _item_name(self.seen_one(sh.slug, "item")) if self.seen_one(sh.slug, "item") else None,
                               "ability": _ability_name(self.seen_one(sh.slug, "ability")) if self.seen_one(sh.slug, "ability") else None},
                "playing": {"moves": [moves_data().get(x, {}).get("name", x) for x in sh.spec["moves"]],
                            "item": _item_name(sh.spec["item"]) if sh.spec["item"] else None, "ability": _ability_name(sh.spec["ability"])},
                "notes": self._notes(sh),
                "shown": [{"turn": e["turn"], "kind": e["kind"], "id": e["value"],
                           "name": (_item_name if e["kind"] == "item" else _ability_name)(e["value"])}
                          for e in self.seen(sh.slug) if e["kind"] != "move"]}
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
                if x.get("damage"):
                    for f, name_of in (("abilities", _ability_name), ("items", _item_name)):
                        bm, am = before.marginals()[f], after.marginals()[f]
                        top = max(am, key=lambda v: abs(am.get(v, 0) - bm.get(v, 0))) if am else None
                        if top is not None and abs(am.get(top, 0) - bm.get(top, 0)) >= 0.01:
                            moved += f" · {name_of(top) if top else 'no item'} {_pct(bm.get(top, 0))} → {_pct(am.get(top, 0))}"
                    base = R.species_table()[sh.slug]["stats"]
                    rb, ra = self._stat_ranges(base, before), self._stat_ranges(base, after)
                    for stat in x["bears"]:
                        o, q = rb[stat], ra[stat]
                        if (o["lo"], o["hi"]) != (q["lo"], q["hi"]):
                            moved += f" · {STAT_NAME[stat]} {_span(o)} → {_span(q)}"
                    note = {"turn": x["turn"], "move": None, "text": x["text"] + moved, "damage": True}
                    note.update({k: x[k] for k in ("move_name", "hit_by") if k in x})
                    notes.append(note)
                else:
                    notes.append({"turn": x["turn"], "move": None, "text": x["text"] + moved, "speed": True})
        return notes


def _span(r):
    return f"{r['lo']}" if r["lo"] == r["hi"] else f"{r['lo']}–{r['hi']}"


def _hit_counts(ctx, user, target, count, told):
    """The hit counts a multi-hit move may have had against `target`, as I told them: one if I said, all it could
    have had if not; () for one whose power changes from hit to hit, which a sum of first hits doesn't read."""
    if ctx.effects.get("rising_power") or ctx.effects.get("beat_up"):
        return ()
    where = f"|{user.ref}|{target.ref}|"
    if ctx.effects.get("multi_accuracy"):                # Population Bomb: the first roll that missed ends it
        rolls = {int(k.rsplit("|", 1)[1]): v for k, v in told.items() if k.startswith(f"accuracy:{ctx.move_id}{where}")}
        missed = [n for n, v in rolls.items() if n >= 1 and not v]
        if missed:
            return (min(min(missed), count),)
        return (count,) if all(rolls.get(n) for n in range(1, count)) else tuple(range(1, count + 1))
    if ctx.move["multihit"] is not None and not isinstance(ctx.move["multihit"], int) and user.ability != "skilllink":
        said = [v for k, v in told.items() if k.startswith("hit_count" + where)]     # 2-5 hits
        return (max(2, min(5, int(said[0]))),) if said else (2, 3, 4, 5)
    return (count,)


def _capped(target, dmg):
    """The damage a hit leaves after a Focus Sash at full HP or Endure, read without using either up."""
    if dmg >= target.hp and (("endure" in target.volatiles)
                             or (target.item == "focussash" and target.hp == target.max_hp)):
        return target.hp - 1
    return min(dmg, target.hp)


def _base_stats(mon):
    """The base stats `mon` has now: its Mega form's once it has evolved."""
    if mon.mega:
        from ..engine import mega
        return mega._forms()[mega.form_for(mon)]["stats"]
    from ..engine import forms
    return R.species_table()[forms.look(mon)]["stats"]


def _max_hp(spec):
    sp = spec.get("sp")
    sp = dict(zip(SPK, map(int, sp.split("/")))) if isinstance(sp, str) else dict(sp or {})
    return stats.level50(R.species_table()[spec["species"]]["stats"], spec.get("nature", "hardy"), sp)["hp"]


def battle_slot(battle, mon):
    return battle.sides[mon.side].active.index(mon.idx)


def _hp_entered(game):
    """Every HP I entered, so a change to one reads the clues again."""
    return json.dumps([(t.get("real") or {}).get("fixes") for t in game.record["turns"]], sort_keys=True, default=str)


def _pct(p):
    return "100%" if p >= 0.995 else f"{p * 100:.1f}%" if p < 0.1 else f"{round(p * 100)}%"


def lead_result(result):
    """The lead search's answer as the page shows it: my top brings by share, each {bring, p, value} with my result
    against their mix, from -1 to +1, and their top lead pairs, each {leads, p}, summed over the brings that lead with it."""
    mine = sorted(result.rows, key=lambda r: -r.p)[:LEAD_MINE]
    pairs = {}
    for c in result.cols:
        pair = tuple(sorted(c.bring[:2]))
        pairs[pair] = pairs.get(pair, 0.0) + c.p
    theirs = sorted(pairs.items(), key=lambda kv: (-kv[1], kv[0]))[:LEAD_THEIRS]
    return {"iterations": result.iterations, "seconds": round(result.seconds, 1),
            "mine": [{"bring": list(r.bring), "p": round(r.p, 4), "value": round(r.worth, 3)} for r in mine],
            "theirs": [{"leads": list(k), "p": round(v, 4)} for k, v in theirs]}


def _used(game, sheet):
    """{species: the moves I said it used, first used first}, from the turns recorded (052)."""
    out, slugs = {}, [sh.slug for sh in sheet.sheets]
    for turn, before in zip(game.record["turns"], game.nodes):
        for spot, said in ((turn.get("real") or {}).get("entered") or {}).get("said", {}).items():
            side, slot = (int(x) for x in spot.split(","))
            mon = before["board"][side][slot] if side == 1 and slot < len(before["board"][side]) else None
            slug = mon and next((x for x in slugs if mon["species"] == x or mon["species"].startswith(x + "-mega")), None)
            if slug and said.get("move") and said["move"] not in out.setdefault(slug, []):
                out[slug].append(said["move"])
    return out


class ClosedMixin:
    """The closed-sheet half of `Play`: starting one, logging what theirs showed, and keeping the stand-ins in the game."""

    def _closed_start(self, request):
        ask = request.get("closed")
        if not isinstance(ask, dict) or not isinstance(ask.get("species"), list):
            raise api.ApiError("name the opponent's six")
        names = [str(n).strip() for n in ask["species"] if str(n).strip()]
        if not 4 <= len(names) <= 6:
            raise api.ApiError("name four to six of the opponent's Pokémon")
        self._lead_stop()                       # a lead search (035) is for the start screen only
        self.closed = ClosedSheet(names, str(ask.get("name") or "").strip() or "Opponent")
        self.vs = {"name": self.closed.who, "team": self.closed.specs()}

    def _closed_off(self):
        self.closed = None
        self.vs = self.vs_file

    # -- the lead search (035): my best bring against their six, before Start

    def lead_search(self, request):
        """Start (or keep) the preview search (017) on my six against their named six's stand-ins. Replies at once with
        `done`, 1 once it has ended, `part`, how near it is to showing, and `searches`; and from LEAD_SHOW seconds on, once
        it has looked beyond its shortlist, with `result` as it stands: my top brings and their likeliest leads.
        {stop: true} stops it."""
        if request.get("stop"):
            self._lead_stop()
            return {"done": None}
        names = request.get("species")
        if not isinstance(names, list):
            raise api.ApiError("name the opponent's six")
        names = [str(n).strip() for n in names if str(n).strip()]
        if not 4 <= len(names) <= 6:
            raise api.ApiError("name four to six of the opponent's Pokémon")
        entry, asked = getattr(self, "_leads", None), json.dumps([self.team["team"], names], sort_keys=True)
        if not entry or entry["key"] != asked:
            self._lead_stop()
            theirs = ClosedSheet(names, "Opponent").specs()
            iterations = (self.case or {}).get("lead_iterations")
            try:
                search = previewing.PreviewSearch(self.team["team"], theirs, budget=LEAD_SECONDS, iterations=iterations,
                                                  seed=api.SEARCH_SEED, judge="grow")
            except (Unsupported, rustbin.RustUnavailable) as e:
                raise api.ApiError(str(e)) from None
            entry = self._leads = {"key": asked, "search": search, "born": time.monotonic()}
        search = entry["search"]
        try:
            done, searches = search.progress()
        except (Unsupported, rustbin.RustUnavailable) as e:
            if self._leads is entry:                # not one that other names started meanwhile
                self._leads = None
            raise api.ApiError(str(e)) from None
        part = done if search.iterations else (time.monotonic() - entry["born"]) / LEAD_SHOW
        show = done >= 1 or not search.iterations and part >= 1 and search.latest.widened > 0       # a fixed count shows when it is done
        out = {"done": done, "part": 1.0 if show else min(part, .99), "searches": searches}
        if show:
            out["result"] = lead_result(search.latest)
        return out

    def _lead_stop(self):
        entry = getattr(self, "_leads", None)
        if entry:
            entry["search"].kill()
        self._leads = None

    @property
    def is_closed(self):
        return bool(self.game is not None and getattr(self.game, "closed", False) and self.closed)

    def _search_sets(self, battle):
        """The sets the turn's search draws their side from (029); None outside a closed-sheet game."""
        if not self.is_closed:
            return None
        from .play import turn_seed
        return self.closed.drawn_sets(battle, turn_seed(self.game.seed, battle.turn + 1))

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
                self._keep_shares(i, spec, new)
                g.teams[1][i] = {**new, **({"hp": spec["hp"]} if "hp" in spec else {})}
        g.record["closed"] = {"who": self.closed.who, "six": [sh.slug for sh in self.closed.sheets], "seen": self.closed.events}
        if g.stage == "play":
            self._rebuild()

    def _keep_shares(self, i, old, new):
        """An HP I entered for one of theirs is raw HP of the stand-in it was set on. When its HP stat changes, each such
        entry in the record is rescaled, so the share I saw stays the share (028)."""
        was, now = _max_hp(old), _max_hp(new)
        if was == now:
            return
        ref, done = f"1:{i}", set()
        for t in self.game.record["turns"]:
            real = t.get("real") or {}
            for fixes in (real.get("fixes"), (real.get("entered") or {}).get("fixes")):
                if not isinstance(fixes, dict) or id(fixes) in done:
                    continue
                done.add(id(fixes))
                for fix in fixes.values():
                    f = fix.get(ref) if isinstance(fix, dict) else None
                    if isinstance(f, dict) and isinstance(f.get("hp"), int) and not isinstance(f["hp"], bool):
                        f["hp"] = min(now, round(f["hp"] * now / was))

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
        self.closed.used = _used(g, self.closed)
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
