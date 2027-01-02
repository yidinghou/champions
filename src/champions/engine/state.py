"""Plain battle state. Mutators log events, so the log is a complete record of what happened."""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .events import Event
from .rng import Rng

STAT_KEYS = ("atk", "def", "spa", "spd", "spe", "acc", "eva")
STAGE_MIN, STAGE_MAX = -6, 6
_falls = itertools.count(1)           # only the order matters: who fainted last, when both sides are out (051)


def _cp(v):
    """Copy the mutable containers (dict, list) inside a value; everything else is immutable here."""
    if isinstance(v, dict):
        return {k: _cp(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_cp(x) for x in v]
    return v

# volatiles that hold what a Pokémon gets back when it leaves the field: its types, its stats, its ability, its moves
BORROWED = ("protean", "roost", "retyped", "own_stats", "own_ability", "own_moves")
KEPT = ("bonded", "ateberry", "lastitem")      # volatiles that outlast a switch: once a game (Battle Bond, Belch's berry), Recycle's item (053)
OVER_IT = ("magicroom", "wonderroom", "gravity")      # the marks of what lies over the field (rooms.py), on a fainted Pokémon too
# causes of a stage change that set a stage rather than raise or lower it: no Mirror Herb, no Lash Out (053)
SETS_STAGES = ("haze", "costar", "psychup", "topsyturvy", "clearsmog", "powerswap", "guardswap")
PAID = ("substitute", "bellydrum", "clangoroussoul", "curse_cost", "painsplit", "told")       # HP given up, not damage taken: Assurance


@dataclass
class Mon:
    species: str
    types: List[str]            # lowercase, as in champions.json
    ability: str
    item: Optional[str]
    moves: List[str]
    stats: Dict[str, int]       # hp, atk, def, spa, spd, spe at level 50
    hp: int
    max_hp: int
    side: int = 0
    idx: int = 0                # position in the side's team
    stages: Dict[str, int] = field(default_factory=lambda: {k: 0 for k in STAT_KEYS})
    status: Optional[str] = None
    volatiles: Dict[str, Any] = field(default_factory=dict)
    status_turns: int = 0       # sleep turns left, or the Toxic damage counter
    last_move: Optional[str] = None   # Encore and Disable read this
    turns_out: int = 0
    pp: Dict[str, int] = field(default_factory=dict)
    mega: bool = False
    nature: str = "hardy"           # kept so a Mega form's stats can be recomputed
    sp: Dict[str, int] = field(default_factory=dict)
    move_failed: bool = False       # its move failed this turn (034); at the end of the residuals it becomes
    failed_last_turn: bool = False  # this, which Stomping Tantrum reads
    times_attacked: int = 0         # hits taken from attacks this game, switching kept (Rage Fist, 037)
    form: Optional[str] = None      # "busted", "blade" or "shield" when it isn't the form its species names (042)
    fell: int = field(default=0, repr=False, compare=False)      # when it fainted, among all that did; 0 if it stands
    # What happened to it this turn (053), forgotten as the next starts, so never in a saved state: hurt, rose, dropped
    # (True), focus: "punch" or "beak" (it is getting ready to use one), struck (an attack got to it), by [[side, team index]] who damaged it, and the last hit by a foe, "Physical", "Special" and "last": [side, slot, damage]
    facts: Dict[str, Any] = field(default_factory=dict, repr=False, compare=False)
    _log: Any = field(default=None, repr=False, compare=False)

    @property
    def ref(self):
        return f"p{self.side + 1}:{self.species}"

    @property
    def fainted(self):
        return self.hp <= 0

    def _emit(self, kind, **data):
        if self._log:
            self._log(kind, mon=self.ref, **data)

    def take(self, dmg, cause=None):
        """Remove HP (floored at 0). Returns the damage actually dealt. cause: what did it, when it isn't a move's
        own hit (an item, ability, status, weather...); it only goes into the event."""
        dealt = max(0, min(dmg, self.hp))
        self.hp -= dealt
        if dealt and cause not in PAID:
            self.facts["hurt"] = True
        self._emit("damage", amount=dealt, hp=f"{self.hp}/{self.max_hp}", **({"cause": cause} if cause else {}))
        if self.hp == 0:
            self.volatiles = self._borrowed()
            if dealt:
                self.fell = next(_falls)
            self._emit("faint")
        return dealt

    def faint(self):
        """It faints with no damage dealt: what Explosion, Memento and the like do to their user (051)."""
        if not self.fainted:
            self.hp, self.volatiles, self.fell = 0, self._borrowed(), next(_falls)
            self._emit("faint")

    def _borrowed(self):
        """What it must still give back when it leaves, which a faint doesn't forget: Revival Blessing may bring it back (051)."""
        return {k: v for k, v in self.volatiles.items() if k in BORROWED or k in OVER_IT or k in ("ateberry", "lastitem")}

    def struck(self, user, slot, category, dealt):
        """An attack got through to it: who did it, and if it was a foe, from which slot and how hard (053)."""
        self.facts["struck"] = True
        if dealt:
            self.facts.setdefault("by", []).append([user.side, user.idx])
        if user.side != self.side:
            self.facts[category] = self.facts["last"] = [user.side, slot, dealt]

    def restat(self, new):
        """These stats, not their stages, are its own until it leaves the field: Speed Swap, Power Split, Power Trick (053)."""
        self.volatiles.setdefault("own_stats", {k: self.stats[k] for k in ("atk", "def", "spa", "spd", "spe")})
        self.stats.update(new)

    def retype(self, types):
        """Its types are these until it leaves the field: Soak, Double Shock, Burn Up (051). No type at all is allowed."""
        v = self.volatiles
        v.setdefault("retyped", list(v.get("protean") or v.get("roost") or self.types))
        v.pop("roost", None)
        v.pop("addedtype", None)
        self.types = list(types)
        self._emit("retype", types="/".join(self.types))

    def add_type(self, new):
        """Trick-or-Treat, Forest's Curse: one type on top of its own, the last one given (053)."""
        self.retype([t for t in self.types if t != self.volatiles.get("addedtype")] + [new])
        self.volatiles["addedtype"] = new

    def borrow_ability(self, ability):
        """It has this ability until it leaves the field: Trace, Skill Swap, Doodle (051)."""
        self.volatiles.setdefault("own_ability", self.ability)
        self.ability = ability

    def heal(self, amount, cause=None):
        if "healblock" in self.volatiles and cause not in ("regenerator", "told", "healingwish", "painsplit"):
            return 0
        gained = max(0, min(amount, self.max_hp - self.hp))
        self.hp += gained
        if gained:
            self._emit("heal", amount=gained, hp=f"{self.hp}/{self.max_hp}", **({"cause": cause} if cause else {}))
        return gained

    def boost(self, stat, n, **extra):
        """Change a stage, clamped to -6..+6. Returns the change actually applied."""
        before = self.stages[stat]
        after = max(STAGE_MIN, min(STAGE_MAX, before + n))
        self.stages[stat] = after
        if after != before and extra.get("cause") not in SETS_STAGES:
            self.facts["rose" if after > before else "dropped"] = True
            if after > before and extra.get("cause") != "mirrorherb":      # for a foe's Mirror Herb, until the next update
                self.volatiles[f"raised:{stat}"] = self.volatiles.get(f"raised:{stat}", 0) + after - before
        self._emit("boost", stat=stat, change=after - before, stage=after, **extra)
        return after - before

    def add_volatile(self, name, value=True):
        self.volatiles[name] = value
        self._emit("volatile", add=name)

    def remove_volatile(self, name):
        if self.volatiles.pop(name, None) is not None:
            self._emit("volatile", remove=name)

    def set_status(self, status, turns=0):
        self.status, self.status_turns = status, turns
        self._emit("status", add=status)

    def cure_status(self):
        old, self.status, self.status_turns = self.status, None, 0
        if old:
            self._emit("status", cure=old)

    def clone(self, log=None):
        """Fast copy for search. Much cheaper than deepcopy: copies only the mutable fields."""
        c = Mon.__new__(Mon)
        c.__dict__.update(self.__dict__)
        c.types = list(self.types)
        c.moves = list(self.moves)
        c.stats = dict(self.stats)
        c.stages = dict(self.stages)
        c.volatiles = _cp(self.volatiles)
        c.pp = dict(self.pp)
        c.sp = dict(self.sp)
        c.facts = _cp(self.facts)
        c._log = log
        return c

    def clear_on_switch(self):
        """Stages and volatiles reset when a mon leaves the field. A status stays; Toxic restarts at 1."""
        if self.status == "tox":
            self.status_turns = 0
        if "protean" in self.volatiles:
            self.types = list(self.volatiles["protean"])        # Protean's type change ends when it leaves
        if "roost" in self.volatiles:
            self.types = list(self.volatiles["roost"])
        if "retyped" in self.volatiles:
            self.types = list(self.volatiles["retyped"])
        self.stats.update(self.volatiles.get("own_stats", {}))
        self.ability = self.volatiles.get("own_ability", self.ability)
        if "own_moves" in self.volatiles:                           # Transform (053)
            self.moves, self.pp = list(self.volatiles["own_moves"]["moves"]), dict(self.volatiles["own_moves"]["pp"])
        self.stages = {k: 0 for k in STAT_KEYS}
        self.volatiles = {k: v for k, v in self.volatiles.items() if k in KEPT}
        self.facts = {}
        self.last_move = None
        self.turns_out = 0
        self.move_failed = self.failed_last_turn = False


@dataclass
class Side:
    team: List[Mon]
    active: List[Optional[int]]            # team index per slot, None = empty
    conditions: Dict[str, Any] = field(default_factory=dict)
    mega_used: bool = False
    order: List[int] = field(default_factory=list)      # the party's order now, the field's slots first (Illusion, 042)

    def __post_init__(self):
        self.order = list(self.order) or list(range(len(self.team)))

    def came_in(self, slot, idx):
        """`idx` takes the slot's place in the party, and whoever had it takes the place `idx` had."""
        at = self.order.index(idx)
        self.order[slot], self.order[at] = self.order[at], self.order[slot]

    def mon_at(self, slot):
        i = self.active[slot]
        return None if i is None else self.team[i]

    def alive_active(self):
        return [(s, self.team[i]) for s, i in enumerate(self.active)
                if i is not None and not self.team[i].fainted]

    def has_living(self):
        return any(not m.fainted for m in self.team)

    def clone(self, log=None):
        return Side(team=[m.clone(log) for m in self.team], active=list(self.active),
                    conditions=_cp(self.conditions), mega_used=self.mega_used, order=self.order)


@dataclass
class Battle:
    sides: List[Side]
    rng: Rng
    format: str = "doubles"
    arena: Dict[str, Any] = field(default_factory=dict)   # weather, Trick Room, ...
    turn: int = 0
    log: List[Event] = field(default_factory=list)
    winner: Optional[int] = None
    record: bool = True        # False = skip the event log (for search)
    fails: int = 0             # failures logged so far, counted with the log off too: a move that failed (034)

    def __post_init__(self):
        self.rng.sink = self.log_event
        for side in self.sides:
            for m in side.team:
                m._log = self.log_event

    def log_event(self, kind, **data):
        if kind == "fail" and data.get("reason") != "substitute":       # a status move into a Substitute isn't a failure
            self.fails += 1
        if self.record:
            self.log.append(Event(self.turn, kind, data))

    def clone(self, rng=None, record=None):
        """Independent copy for search. rng: a Rng to use (default: a copy of this one, same stream).
        record: keep logging in the copy (default: same as this battle; a copy that records gets this log)."""
        record = self.record if record is None else record
        b = Battle.__new__(Battle)
        b.format, b.turn, b.winner, b.record = self.format, self.turn, self.winner, record
        b.fails = self.fails
        b.arena = _cp(self.arena)
        b.log = list(self.log) if record else []
        b.rng = rng if rng is not None else self.rng.clone()
        b.rng.sink = b.log_event if record else None
        b.sides = [s.clone(b.log_event if record else None) for s in self.sides]
        return b

    def mon(self, side, slot):
        return self.sides[side].mon_at(slot)

    def on_field(self, mon):
        return mon.idx in self.sides[mon.side].active

    def events(self, kind=None, **match):
        """Log entries of a kind whose data contains every key=value in match."""
        return [e for e in self.log if (kind is None or e.kind == kind)
                and all(e.data.get(k) == v for k, v in match.items())]
