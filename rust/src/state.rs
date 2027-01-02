//! Plain battle state, as engine/state.py. Mutators log events, so the log is a complete record of what happened.

use crate::data::{data, intern, Id, STAGE_NAMES};
use crate::few::Few;
use crate::json::Json;
use crate::rng::Random;

/// A value in an event's data.
#[derive(Clone, Debug)]
pub enum V {
    S(Id),
    Owned(String),
    I(i64),
    B(bool),
    Null,
}

impl V {
    pub fn opt(value: Option<Id>) -> V {
        value.map_or(V::Null, V::S)
    }
    pub fn json(&self) -> Json {
        match self {
            V::S(s) => Json::Str((*s).to_string()),
            V::Owned(s) => Json::Str(s.clone()),
            V::I(n) => Json::Int(*n),
            V::B(b) => Json::Bool(*b),
            V::Null => Json::Null,
        }
    }
}

#[derive(Clone)]
pub struct Event {
    pub turn: i64,
    pub kind: Id,
    pub data: Vec<(Id, V)>,
}

impl Event {
    pub fn json(&self) -> Json {
        Json::Obj(vec![
            ("turn".into(), Json::Int(self.turn)),
            ("kind".into(), Json::Str(self.kind.into())),
            ("data".into(), Json::Obj(self.data.iter().map(|(k, v)| (k.to_string(), v.json())).collect())),
        ])
    }
}

/// A volatile's value: what the Python dict holds under its name.
/// The volatile noting how much each stage rose since the last update.
pub const RAISED: [&str; 7] = ["raised:atk", "raised:def", "raised:spa", "raised:spd", "raised:spe", "raised:acc", "raised:eva"];

#[derive(Clone, Debug)]
pub enum Volatile {
    True,
    Int(i64),
    Name(Id),
    /// Encore and Disable
    Timed { mv: Id, turns: i64 },
    /// Leech Seed: who planted it
    Seed { side: usize, slot: usize },
    Trap { by: Id, turns: Option<i64>, dmg: bool, band: bool },
    Substitute { hp: i64 },
    /// Protean: the types to give back
    Types(Vec<usize>),
    Charge { mv: Id, target: Option<(usize, usize)> },
    /// Outrage and its like (053): turns of it still owed, and the ends of turn the lock still lasts
    Rampage { mv: Id, turns: i64, held: i64 },
    /// Transform: its own moves and their PP, to give back
    Moves { moves: Vec<Id>, pp: Vec<i64> },
    /// where its last move was aimed (Instruct)
    Spot((usize, usize)),
    /// atk, def, spa, spd, spe: its own, to give back (Speed Swap, Power Split, Power Trick, 053)
    Stats([i64; 5]),
}

/// A hit by a foe: its side, its slot then, and the damage it did.
pub type Struck = (usize, usize, i64);

/// What happened to a Pokemon this turn (053), forgotten as the turn ends, so in neither the saved state nor the search key.
#[derive(Clone, Copy, Default)]
pub struct Facts {
    pub hurt: bool,
    pub rose: bool,
    pub dropped: bool,
    /// a bit for each Pokemon whose attack damaged it: 8 * side + team index
    pub by: u16,
    /// the last hit by a foe of each kind, and of either
    pub physical: Option<Struck>,
    pub special: Option<Struck>,
    pub last: Option<Struck>,
    /// it is getting ready to use Focus Punch ("punch") or Beak Blast ("beak"), and an attack got to it
    pub focus: Option<Id>,
    pub struck: bool,
}

impl Facts {
    pub fn hit_by(&self, who: Who) -> bool {
        self.by >> (8 * who.0 + who.1) & 1 == 1
    }
    /// The hit that Counter ("Physical"), Mirror Coat ("Special") or Metal Burst ("last") answers.
    pub fn answered(&self, kind: Id) -> Option<Struck> {
        match kind {
            "Physical" => self.physical,
            "Special" => self.special,
            _ => self.last,
        }
    }
}

/// Causes of a stage change that set a stage rather than raise or lower it: no Mirror Herb, no Lash Out.
const SETS_STAGES: [&str; 7] = ["haze", "costar", "psychup", "topsyturvy", "clearsmog", "powerswap", "guardswap"];
/// HP given up, not damage taken: nothing for Assurance.
const PAID: [&str; 5] = ["substitute", "bellydrum", "clangoroussoul", "curse_cost", "painsplit"];

impl Volatile {
    pub fn int(&self) -> i64 {
        match self {
            Volatile::Int(n) => *n,
            _ => 0,
        }
    }
    /// The digest's form: objects as name-sorted [name, value] pairs.
    fn canonical(&self) -> Json {
        let pair = |k: &str, v: Json| Json::Arr(vec![Json::Str(k.into()), v]);
        let name = |s: &str| Json::Str(s.into());
        let spot = |a: usize, b: usize| Json::Arr(vec![Json::Int(a as i64), Json::Int(b as i64)]);
        match self {
            Volatile::True => Json::Bool(true),
            Volatile::Int(n) => Json::Int(*n),
            Volatile::Name(s) => name(s),
            Volatile::Timed { mv, turns } => {
                Json::Arr(vec![pair("move", name(mv)), pair("turns", Json::Int(*turns))])
            }
            Volatile::Seed { side, slot } => Json::Arr(vec![pair("by", spot(*side, *slot))]),
            Volatile::Trap { by, turns, dmg, band } => {
                let mut out = Vec::new();
                if *band {
                    out.push(pair("band", Json::Bool(true)));
                }
                out.push(pair("by", name(by)));
                out.push(pair("dmg", Json::Bool(*dmg)));
                out.push(pair("turns", turns.map_or(Json::Null, Json::Int)));
                Json::Arr(out)
            }
            Volatile::Substitute { hp } => Json::Arr(vec![pair("hp", Json::Int(*hp))]),
            Volatile::Types(types) => Json::Arr(types.iter().map(|t| name(&data().type_name(*t).to_lowercase())).collect()),
            Volatile::Charge { mv, target } => Json::Arr(vec![
                pair("move", name(mv)),
                pair("target", target.map_or(Json::Null, |(a, b)| spot(a, b))),
            ]),
            Volatile::Rampage { mv, turns, held } => {
                Json::Arr(vec![pair("held", Json::Int(*held)), pair("move", name(mv)), pair("turns", Json::Int(*turns))])
            }
            Volatile::Moves { moves, pp } => {
                let mut left: Vec<(Id, i64)> = moves.iter().copied().zip(pp.iter().copied()).collect();
                left.sort_by_key(|(id, _)| *id);
                Json::Arr(vec![
                    pair("moves", Json::Arr(moves.iter().map(|m| name(m)).collect())),
                    pair("pp", Json::Arr(left.iter().map(|(id, n)| pair(id, Json::Int(*n))).collect())),
                ])
            }
            Volatile::Spot((side, slot)) => spot(*side, *slot),
            Volatile::Stats(own) => Json::Arr(STAGE_NAMES.iter().zip(own).map(|(k, n)| pair(k, Json::Int(*n))).collect()),
        }
    }
}

/// Where a Pokemon is: (side, index in the team).
pub type Who = (usize, usize);

#[derive(Clone)]
pub struct Mon {
    pub species: Id,
    pub id: Id,
    pub types: Vec<usize>,
    pub ability: Id,
    pub item: Option<Id>,
    pub moves: Vec<Id>,
    /// hp, atk, def, spa, spd, spe at level 50
    pub stats: [i64; 6],
    pub hp: i64,
    pub max_hp: i64,
    pub stages: [i64; 7],
    pub status: Option<Id>,
    pub volatiles: Vec<(Id, Volatile)>,
    pub status_turns: i64,
    pub last_move: Option<Id>,
    pub turns_out: i64,
    /// PP left per move, in move order
    pub pp: Vec<i64>,
    pub mega: bool,
    /// its move failed this turn (034); at the end of the residuals it becomes `failed_last_turn`, which Stomping
    /// Tantrum reads
    pub move_failed: bool,
    pub failed_last_turn: bool,
    /// hits taken from attacks this game, switching kept (Rage Fist, 037)
    pub times_attacked: i64,
    /// "busted", "blade" or "shield" when it isn't the form its species names (042)
    pub form: Option<Id>,
    pub facts: Facts,
    pub nature: Id,
    /// stat points in LONG_STATS order
    pub sp: [i64; 6],
}

impl Mon {
    /// The item it has the use of: none in Magic Room, though it still holds it (053).
    pub fn using(&self) -> Option<Id> {
        self.item.filter(|_| !self.has_vol("magicroom"))
    }
    pub fn fainted(&self) -> bool {
        self.hp <= 0
    }
    pub fn has_type(&self, name: &str) -> bool {
        self.types.iter().any(|t| data().type_name(*t).eq_ignore_ascii_case(name))
    }
    pub fn vol(&self, name: &str) -> Option<&Volatile> {
        self.volatiles.iter().find(|(n, _)| *n == name).map(|(_, v)| v)
    }
    pub fn vol_mut(&mut self, name: &str) -> Option<&mut Volatile> {
        self.volatiles.iter_mut().find(|(n, _)| *n == name).map(|(_, v)| v)
    }
    pub fn has_vol(&self, name: &str) -> bool {
        self.vol(name).is_some()
    }
    /// Set a volatile without logging it.
    pub fn set_vol(&mut self, name: Id, value: Volatile) {
        match self.vol_mut(name) {
            Some(slot) => *slot = value,
            None => self.volatiles.push((name, value)),
        }
    }
    /// Drop a volatile without logging it. Returns it if it was there.
    pub fn pop_vol(&mut self, name: &str) -> Option<Volatile> {
        let at = self.volatiles.iter().position(|(n, _)| *n == name)?;
        Some(self.volatiles.remove(at).1)
    }
    /// Fainted: only what it must still give back when it leaves stays, for Revival Blessing may bring it back (051).
    pub fn forget(&mut self) {
        self.volatiles.retain(|(name, _)| ["protean", "roost", "retyped", "own_stats", "own_ability", "own_moves", "ateberry", "lastitem"].contains(name)
            || crate::rooms::MARKS.contains(name));
    }
    /// This stat, not its stage, is its own until it leaves the field: Speed Swap, Power Split, Power Trick (053).
    pub fn restat(&mut self, stat: usize, value: i64) {
        if !self.has_vol("own_stats") {
            let s = self.stats;
            self.set_vol("own_stats", Volatile::Stats([s[1], s[2], s[3], s[4], s[5]]));
        }
        self.stats[stat + 1] = value;
    }
    /// It has this ability until it leaves the field: Trace, Skill Swap, Doodle (051).
    pub fn borrow_ability(&mut self, ability: Id) {
        if !self.has_vol("own_ability") {
            self.set_vol("own_ability", Volatile::Name(self.ability));
        }
        self.ability = ability;
    }
    /// Stages and volatiles reset when a mon leaves the field. A status stays; Toxic restarts at 1.
    pub fn clear_on_switch(&mut self) {
        if self.status == Some("tox") {
            self.status_turns = 0;
        }
        if let Some(Volatile::Types(types)) = self.vol("protean") {
            self.types = types.clone();
        }
        if let Some(Volatile::Types(types)) = self.vol("roost") {
            self.types = types.clone();
        }
        if let Some(Volatile::Types(types)) = self.vol("retyped") {
            self.types = types.clone();
        }
        if let Some(Volatile::Stats(own)) = self.vol("own_stats").cloned() {
            self.stats[1..].copy_from_slice(&own);
        }
        if let Some(Volatile::Name(ability)) = self.vol("own_ability") {
            self.ability = ability;
        }
        if let Some(Volatile::Moves { moves, pp }) = self.vol("own_moves").cloned() {
            (self.moves, self.pp) = (moves, pp);
        }
        self.stages = [0; 7];
        self.volatiles.retain(|(name, _)| ["bonded", "ateberry", "lastitem"].contains(name)); // once a game: Battle Bond, Belch's berry; Recycle's item
        self.facts = Facts::default();
        self.last_move = None;
        self.turns_out = 0;
        self.move_failed = false;
        self.failed_last_turn = false;
    }
}

#[derive(Clone)]
pub struct Side {
    pub team: Vec<Mon>,
    /// team index per slot
    pub active: Vec<Option<usize>>,
    pub conditions: Vec<(Id, i64)>,
    pub mega_used: bool,
    /// the party's order now, the field's slots first (Illusion, 042)
    pub order: [u8; 6],
}

/// The order a party starts in.
pub const BROUGHT: [u8; 6] = [0, 1, 2, 3, 4, 5];

impl Side {
    /// `idx` takes the slot's place in the party, and whoever had it takes the place `idx` had.
    pub fn came_in(&mut self, slot: usize, idx: usize) {
        if let Some(at) = self.order.iter().position(|i| usize::from(*i) == idx) {
            self.order.swap(slot, at);
        }
    }
    pub fn condition(&self, name: &str) -> i64 {
        self.conditions.iter().find(|(n, _)| *n == name).map_or(0, |(_, v)| *v)
    }
    pub fn set_condition(&mut self, name: Id, value: i64) {
        match self.conditions.iter_mut().find(|(n, _)| *n == name) {
            Some(slot) => slot.1 = value,
            None => self.conditions.push((name, value)),
        }
    }
    pub fn pop_condition(&mut self, name: &str) -> Option<i64> {
        let at = self.conditions.iter().position(|(n, _)| *n == name)?;
        Some(self.conditions.remove(at).1)
    }
}

#[derive(Clone, Default)]
pub struct Arena {
    /// (which, turns left)
    pub weather: Option<(Id, i64)>,
    pub terrain: Option<(Id, i64)>,
    /// turns left, 0 when not up
    pub trick_room: i64,
    /// the same for each of `rooms::ROOMS`: Gravity, Magic Room, Wonder Room, Fairy Lock (053)
    pub rooms: [i64; 4],
    /// refs of those that have moved this turn
    pub moved: Vec<Id>,
    /// actions still to come this turn, while one is being run
    pub pending: Option<i64>,
    /// (who, move) of each Pokemon that chose a move this turn, while the turn runs (Sucker Punch)
    pub choices: Vec<(Who, Id)>,
    /// who After You made the next to move, and those Quash made the last (051)
    pub after_you: Option<Who>,
    pub quashed: Vec<Who>,
    /// those still to use a move, in the order they stand now, and who was made to use Round next (053)
    pub queue: Vec<Who>,
    pub round: Option<Who>,
    /// the last move anyone used, kept while someone knows Copycat; and whom Instruct has just pointed at (053)
    pub last_used: Option<Id>,
    pub instructed: Option<Who>,
    /// the sides whose two places Ally Switch has traded this turn (042)
    pub swapped: [bool; 2],
}

/// The game's dice: every draw is logged with its label.
#[derive(Clone)]
pub struct Battle {
    pub sides: [Side; 2],
    pub rng: Random,
    pub doubles: bool,
    pub arena: Arena,
    pub turn: i64,
    pub log: Vec<Event>,
    pub winner: Option<i64>,
    /// false: keep no event log (the draws are the same)
    pub record: bool,
    /// failures logged so far, counted with the log off too: a move that failed (034)
    pub fails: i64,
    /// the side of the last Pokemon to faint: it wins if both sides are out (051)
    pub last_fell: Option<usize>,
}

impl Battle {
    /// The data becomes a list only when it is kept, so a search pays nothing for the log.
    pub fn log(&mut self, kind: Id, data: impl Into<Vec<(Id, V)>>) {
        if self.record {
            self.log.push(Event { turn: self.turn, kind, data: data.into() });
        }
    }

    fn note(&mut self, label: Id, value: V) {
        self.log("rng", [("label", V::S(label)), ("value", value)]);
    }
    pub fn randint(&mut self, a: i64, b: i64, label: Id) -> i64 {
        let value = self.rng.randint(a, b);
        self.note(label, V::I(value));
        value
    }
    /// True with probability pct/100. pct >= 100 draws nothing.
    pub fn chance(&mut self, pct: f64, label: &str) -> bool {
        if pct >= 100.0 {
            return true;
        }
        let value = self.rng.random() * 100.0 < pct;
        if self.record {
            let label = intern(label);
            self.note(label, V::B(value));
        }
        value
    }
    /// The index of a random choice among `len`.
    pub fn choose(&mut self, len: usize, label: Id) -> usize {
        self.randint(0, len as i64 - 1, label) as usize
    }

    pub fn mon(&self, who: Who) -> &Mon {
        &self.sides[who.0].team[who.1]
    }
    pub fn mon_mut(&mut self, who: Who) -> &mut Mon {
        &mut self.sides[who.0].team[who.1]
    }
    /// Who is in a field slot, fainted or not.
    pub fn at(&self, side: usize, slot: usize) -> Option<Who> {
        self.sides[side].active.get(slot).copied().flatten().map(|i| (side, i))
    }
    pub fn slot_of(&self, who: Who) -> Option<usize> {
        self.sides[who.0].active.iter().position(|a| *a == Some(who.1))
    }
    pub fn on_field(&self, who: Who) -> bool {
        self.slot_of(who).is_some()
    }
    /// (slot, who) for each living active Pokemon of a side.
    pub fn alive_active(&self, side: usize) -> Few<(usize, Who)> {
        let s = &self.sides[side];
        s.active
            .iter()
            .enumerate()
            .filter_map(|(slot, i)| i.map(|i| (slot, (side, i))))
            .filter(|(_, who)| !self.mon(*who).fainted())
            .collect()
    }
    pub fn foes(&self, side: usize) -> Few<Who> {
        self.alive_active(1 - side).into_iter().map(|(_, who)| who).collect()
    }
    /// Every living active Pokemon, side 0's first.
    pub fn all_active(&self) -> Few<Who> {
        (0..2).flat_map(|s| self.alive_active(s)).map(|(_, who)| who).collect()
    }
    pub fn has_living(&self, side: usize) -> bool {
        self.sides[side].team.iter().any(|m| !m.fainted())
    }

    pub fn log_mon(&mut self, kind: Id, who: Who, data: impl Into<Vec<(Id, V)>>) {
        if self.record {
            let mut data = data.into();
            data.insert(0, ("mon", V::S(self.mon(who).id)));
            self.log(kind, data);
        }
    }

    fn hp_text(&self, who: Who) -> V {
        let m = self.mon(who);
        V::Owned(format!("{}/{}", m.hp, m.max_hp))
    }

    /// Remove HP (floored at 0). Returns the damage actually dealt.
    pub fn take(&mut self, who: Who, dmg: i64, cause: Option<Id>) -> i64 {
        let m = self.mon_mut(who);
        let dealt = dmg.min(m.hp).max(0);
        m.hp -= dealt;
        m.facts.hurt |= dealt != 0 && !cause.is_some_and(|c| PAID.contains(&c));
        if self.record {
            let mut data = vec![("amount", V::I(dealt)), ("hp", self.hp_text(who))];
            if let Some(c) = cause {
                data.push(("cause", V::S(c)));
            }
            self.log_mon("damage", who, data);
        }
        if self.mon(who).hp == 0 {
            self.mon_mut(who).forget();
            if dealt != 0 {
                self.last_fell = Some(who.0);
            }
            self.log_mon("faint", who, vec![]);
        }
        dealt
    }

    /// It faints with no damage dealt: what Explosion, Memento and the like do to their user (051).
    pub fn faint(&mut self, who: Who) {
        if !self.mon(who).fainted() {
            let m = self.mon_mut(who);
            m.hp = 0;
            m.forget();
            self.last_fell = Some(who.0);
            self.log_mon("faint", who, vec![]);
        }
    }

    pub fn heal(&mut self, who: Who, amount: i64, cause: Option<Id>) -> i64 {
        if self.mon(who).has_vol("healblock") && !matches!(cause, Some("regenerator" | "healingwish" | "painsplit")) {
            return 0;
        }
        let m = self.mon_mut(who);
        let gained = amount.min(m.max_hp - m.hp).max(0);
        m.hp += gained;
        if gained != 0 && self.record {
            let mut data = vec![("amount", V::I(gained)), ("hp", self.hp_text(who))];
            if let Some(c) = cause {
                data.push(("cause", V::S(c)));
            }
            self.log_mon("heal", who, data);
        }
        gained
    }

    /// Change a stage, clamped to -6..+6, with extra event data. Returns the change applied.
    pub fn boost(&mut self, who: Who, stat: usize, n: i64, extra: Vec<(Id, V)>) -> i64 {
        let m = self.mon_mut(who);
        let before = m.stages[stat];
        let after = (before + n).clamp(-6, 6);
        m.stages[stat] = after;
        let cause = extra.iter().find(|(k, _)| *k == "cause").and_then(|(_, v)| if let V::S(s) = v { Some(*s) } else { None });
        let moved = !cause.is_some_and(|c| SETS_STAGES.contains(&c));
        m.facts.rose |= moved && after > before;
        m.facts.dropped |= moved && after < before;
        // for a foe's Mirror Herb, until the next update
        if moved && after > before && cause != Some("mirrorherb") {
            let name = RAISED[stat];
            let total = m.vol(name).map_or(0, Volatile::int) + after - before;
            m.set_vol(name, Volatile::Int(total));
        }
        if self.record {
            let mut data = vec![("stat", V::S(STAGE_NAMES[stat])), ("change", V::I(after - before)), ("stage", V::I(after))];
            data.extend(extra);
            self.log_mon("boost", who, data);
        }
        after - before
    }

    pub fn add_volatile(&mut self, who: Who, name: Id, value: Volatile) {
        self.mon_mut(who).set_vol(name, value);
        self.log_mon("volatile", who, [("add", V::S(name))]);
    }
    pub fn remove_volatile(&mut self, who: Who, name: Id) {
        if self.mon_mut(who).pop_vol(name).is_some() {
            self.log_mon("volatile", who, [("remove", V::S(name))]);
        }
    }
    /// Its types are these until it leaves the field: Soak, Double Shock, Burn Up (051). No type at all is allowed.
    pub fn retype(&mut self, who: Who, types: Vec<usize>) {
        let m = self.mon_mut(who);
        if !m.has_vol("retyped") {
            let own = match (m.vol("protean"), m.vol("roost")) {
                (Some(Volatile::Types(t)), _) | (_, Some(Volatile::Types(t))) => t.clone(),
                _ => m.types.clone(),
            };
            m.set_vol("retyped", Volatile::Types(own));
        }
        m.pop_vol("roost");
        m.pop_vol("addedtype");
        m.types = types;
        let names: Vec<String> = m.types.iter().map(|t| data().type_name(*t).to_lowercase()).collect();
        self.log_mon("retype", who, [("types", V::Owned(names.join("/")))]);
    }
    pub fn set_status(&mut self, who: Who, status: Id, turns: i64) {
        let m = self.mon_mut(who);
        m.status = Some(status);
        m.status_turns = turns;
        self.log_mon("status", who, [("add", V::S(status))]);
    }
    pub fn cure_status(&mut self, who: Who) {
        let m = self.mon_mut(who);
        let old = m.status.take();
        m.status_turns = 0;
        if let Some(old) = old {
            self.log_mon("status", who, [("cure", V::S(old))]);
        }
    }

    /// The state compactly, as engine/replay.digest defines it.
    pub fn digest(&self) -> Json {
        let obj = |pairs: Vec<(&str, Json)>| Json::Obj(pairs.into_iter().map(|(k, v)| (k.to_string(), v)).collect());
        let text = |s: &str| Json::Str(s.into());
        let maybe = |s: Option<Id>| s.map_or(Json::Null, |s| text(s));
        let condition = |c: Option<(Id, i64)>| c.map_or(Json::Null, |(w, n)| Json::Arr(vec![text(w), Json::Int(n)]));
        let sides = self
            .sides
            .iter()
            .map(|s| {
                let mut conditions: Vec<(Id, i64)> = s.conditions.iter().copied().filter(|(_, n)| *n != 0).collect();
                conditions.sort_by_key(|(name, _)| *name);
                let team = s
                    .team
                    .iter()
                    .map(|m| {
                        let mut volatiles: Vec<&(Id, Volatile)> = m.volatiles.iter().collect();
                        volatiles.sort_by_key(|(name, _)| *name);
                        let types: Vec<String> = m.types.iter().map(|t| data().type_name(*t).to_lowercase()).collect();
                        obj(vec![
                            ("hp", Json::Int(m.hp)),
                            ("status", maybe(m.status)),
                            ("status_turns", Json::Int(m.status_turns)),
                            ("stages", Json::Arr(m.stages.iter().map(|n| Json::Int(*n)).collect())),
                            ("item", maybe(m.item)),
                            ("ability", text(m.ability)),
                            ("types", text(&types.join("/"))),
                            ("turns_out", Json::Int(m.turns_out)),
                            ("last_move", maybe(m.last_move)),
                            ("pp", Json::Arr(m.pp.iter().map(|n| Json::Int(*n)).collect())),
                            ("mega", Json::Bool(m.mega)),
                            (
                                "volatiles",
                                Json::Arr(volatiles.iter().map(|(n, v)| Json::Arr(vec![text(n), v.canonical()])).collect()),
                            ),
                            ("failed_last_turn", Json::Bool(m.failed_last_turn)),
                            ("times_attacked", Json::Int(m.times_attacked)),
                            ("form", maybe(m.form)),
                        ])
                    })
                    .collect();
                obj(vec![
                    ("active", Json::Arr(s.active.iter().map(|a| a.map_or(Json::Null, |i| Json::Int(i as i64))).collect())),
                    (
                        "conditions",
                        Json::Arr(conditions.iter().map(|(n, v)| Json::Arr(vec![text(n), Json::Int(*v)])).collect()),
                    ),
                    ("mega_used", Json::Bool(s.mega_used)),
                    ("order", Json::Arr(s.order.iter().take(s.team.len()).map(|i| Json::Int(i64::from(*i))).collect())),
                    ("team", Json::Arr(team)),
                ])
            })
            .collect();
        obj(vec![
            ("turn", Json::Int(self.turn)),
            ("winner", self.winner.map_or(Json::Null, Json::Int)),
            (
                "field",
                obj(vec![
                    ("weather", condition(self.arena.weather)),
                    ("terrain", condition(self.arena.terrain)),
                    ("trick_room", if self.arena.trick_room != 0 { Json::Int(self.arena.trick_room) } else { Json::Null }),
                    (
                        "rooms",
                        Json::Arr(
                            crate::rooms::ROOMS
                                .iter()
                                .zip(self.arena.rooms)
                                .filter(|(_, left)| *left != 0)
                                .map(|(name, left)| Json::Arr(vec![text(name), Json::Int(left)]))
                                .collect(),
                        ),
                    ),
                    ("last_used", maybe(self.arena.last_used)),
                ]),
            ),
            ("sides", Json::Arr(sides)),
        ])
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Just enough of the engine data to build two Pokemon.
    const DATA: &str = r#"{
        "moves": {}, "move_pp": {"earthquake": 12, "protect": 8},
        "species": [
            {"name": "garchomp", "types": ["dragon", "ground"], "abilities": ["sand-veil"],
             "stats": {"hp": 108, "attack": 130, "defense": 95, "special-attack": 80, "special-defense": 85, "speed": 102}, "weight": 95.0},
            {"name": "torkoal", "types": ["fire"], "abilities": ["white-smoke"],
             "stats": {"hp": 70, "attack": 85, "defense": 140, "special-attack": 85, "special-defense": 70, "speed": 20}, "weight": 80.4}
        ],
        "type_chart": {"Dragon": {}, "Ground": {}, "Fire": {}},
        "mega_stones": [], "megas": {}, "modeled_abilities": [], "inert_abilities": [], "modeled_items": [],
        "inert_items": [], "natures": {"hardy": null}, "light_ball_species": "pikachu"
    }"#;

    /// What engine/replay.digest gives for the same state.
    const EXPECTED: &str = r#"{"turn":3,"winner":null,"field":{"weather":["sun",4],"terrain":null,"trick_room":2,"rooms":[],"last_used":null},"sides":[{"active":[0],"conditions":[],"mega_used":false,"order":[0],"team":[{"hp":100,"status":"tox","status_turns":2,"stages":[-1,0,0,0,0,0,0],"item":"leftovers","ability":"sandveil","types":"dragon/ground","turns_out":2,"last_move":"protect","pp":[12,7],"mega":false,"volatiles":[["charging",[["move","earthquake"],["target",[1,0]]]],["flinch",true],["leechseed",[["by",[1,0]]]],["substitute",[["hp",45]]]],"failed_last_turn":false,"times_attacked":0,"form":null}]},{"active":[0],"conditions":[["auroraveil",5],["tailwind",3]],"mega_used":false,"order":[0],"team":[{"hp":145,"status":null,"status_turns":0,"stages":[0,0,0,0,0,0,0],"item":null,"ability":"drought","types":"fire","turns_out":0,"last_move":null,"pp":[8],"mega":false,"volatiles":[],"failed_last_turn":false,"times_attacked":0,"form":null}]}]}"#;

    #[test]
    fn digests_a_fixed_state_as_python_does() {
        crate::data::load(DATA).unwrap();
        let teams = crate::json::parse(
            r#"[[{"species":"garchomp","ability":"sandveil","moves":["earthquake","protect"],"item":"leftovers"}],
                [{"species":"torkoal","ability":"drought","moves":["protect"]}]]"#,
        )
        .unwrap();
        let mut b = crate::game::build_battle(&teams, 1, "singles").unwrap();
        b.turn = 3;
        b.arena.weather = Some(("sun", 4));
        b.arena.trick_room = 2;
        for (name, value) in [("tailwind", 3), ("reflect", 0), ("auroraveil", 5)] {
            b.sides[1].set_condition(name, value);
        }
        let m = b.mon_mut((0, 0));
        m.hp = 100;
        m.status = Some("tox");
        m.status_turns = 2;
        m.stages[0] = -1;
        m.last_move = Some("protect");
        m.pp[1] = 7;
        m.turns_out = 2;
        m.set_vol("substitute", Volatile::Substitute { hp: 45 });
        m.set_vol("flinch", Volatile::True);
        m.set_vol("leechseed", Volatile::Seed { side: 1, slot: 0 });
        m.set_vol("charging", Volatile::Charge { mv: "earthquake", target: Some((1, 0)) });
        assert_eq!(b.digest().text(), EXPECTED);
    }
}
