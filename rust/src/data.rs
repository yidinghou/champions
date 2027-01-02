//! The Python engine's tables, exported beside the binary (champions/rustbin.py). This crate holds no game data of its
//! own. Anything here that the Rust engine doesn't model is noted on the move, ability or item, and fails only the
//! games that use it.

use std::collections::{HashMap, HashSet};
use std::hash::{BuildHasherDefault, Hasher};
use std::sync::{Mutex, OnceLock};

use crate::json::{self, Json};

/// A fast hash, a word at a time, for the tables the engine asks constantly and the search's long node keys. Their
/// keys come from the game's own data, so it needn't resist crafted collisions, and a collision only costs a
/// comparison.
#[derive(Default)]
pub struct WordHash(u64);

impl Hasher for WordHash {
    fn finish(&self) -> u64 {
        self.0 ^ (self.0 >> 29)
    }
    fn write(&mut self, bytes: &[u8]) {
        let mut mix = |word: u64| self.0 = (self.0.rotate_left(5) ^ word).wrapping_mul(0x517c_c1b7_2722_0a95);
        let mut words = bytes.chunks_exact(8);
        for chunk in &mut words {
            mix(u64::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3], chunk[4], chunk[5], chunk[6], chunk[7]]));
        }
        words.remainder().iter().for_each(|b| mix(u64::from(*b)));
    }
}

pub type Map<K, V> = HashMap<K, V, BuildHasherDefault<WordHash>>;
pub type Set<K> = HashSet<K, BuildHasherDefault<WordHash>>;

/// Names are interned: every id, ref and word is a `&'static str`.
pub type Id = &'static str;

pub fn intern(text: &str) -> Id {
    static NAMES: OnceLock<Mutex<HashSet<Id>>> = OnceLock::new();
    let mut names = NAMES.get_or_init(Default::default).lock().unwrap_or_else(|e| e.into_inner());
    if let Some(found) = names.get(text) {
        return found;
    }
    let leaked: Id = Box::leak(text.to_owned().into_boxed_str());
    names.insert(leaked);
    leaked
}

/// Join key across sources: lower case, letters and digits only.
pub fn key(name: &str) -> String {
    name.chars().filter(|c| c.is_alphanumeric()).flat_map(char::to_lowercase).collect()
}

pub const STAGE_NAMES: [&str; 7] = ["atk", "def", "spa", "spd", "spe", "acc", "eva"];
pub const ATK: usize = 0;
pub const DEF: usize = 1;
pub const SPA: usize = 2;
pub const SPD: usize = 3;
pub const SPE: usize = 4;
pub const ACC: usize = 5;
pub const EVA: usize = 6;
/// Long stat names, in the order stat points are written.
pub const LONG_STATS: [&str; 6] = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"];

pub fn stage_index(name: &str) -> Option<usize> {
    STAGE_NAMES.iter().position(|s| *s == name)
}

/// The effect keys this engine models. A move with any other key is refused, per game.
const EFFECT_KEYS: &[&str] = &[
    "break_screens", "charge", "crit_stage", "cure_team", "drain", "first_turn_only", "force_switch", "ignore_stages", "pivot",
    "protect", "recoil", "redirect", "rest", "roost", "secondary", "self_drop", "shed_tail", "side_condition", "stage_power",
    "status", "substitute", "target_boost", "terrain", "terrain_spread", "trap", "trick", "trick_room", "type_immunity",
    "volatile", "weather", "weather_accuracy", "weather_ball", "weather_heal", "weight_power", "yawn", "knock_off",
    "thaws", "heal", "power", "defense_stat", "attack_stat", "freeze_dry", "terrain_priority", "helping_hand", "needs_attack",
    "haze", "breaks_protect", "failed_power", "multi_accuracy", "rising_power", "order_up",
    "clear_terrain", "foul_play", "strength_sap", "heal_pulse", "aims_at_ally",
    "recharge", "beat_up", "imprison", "perish_song", "smart_target", "skill_swap",
    "hazard", "mortal_spin", "needs_priority", "psych_up", "ally_switch",
    "self_faint", "healing_wish",
    "open_guard", "spends_type", "aura_wheel", "not_twice", "revive", "doodle", "terrain_pulse", "needs_terrain",
    "needs_item", "crash", "half_recoil", "pays_hp", "speed_swap", "soak", "eat_berry", "moves_next", "lays", "shackles",
    "tracks",
    "fixed", "hits_back", "all_out", "last_resort", "needs_berry", "curse", "clear_stages", "invert_stages", "swap_stages",
    "split_stats", "power_trick", "crit_up", "random_boost", "no_retreat", "minimize", "octolock", "magnetic_flux", "pain_split",
    "ko_boost", "sun_boost",
    "sets_ability", "entrainment", "role_play", "gastro_acid", "conversion", "conversion2", "reflect_type", "adds_type", "electrify",
    "flying_press", "raging_bull", "steals", "flings", "recycle", "corrosive_gas", "teatime", "stuff_cheeks", "wish", "pollen_puff",
    "cures_burn", "stockpile", "swallow", "charge_up", "lock_on", "magnet_rise", "smack_down", "spite", "attract", "jaw_lock",
    "side_arm", "destiny_bond", "defog", "tidy_up", "court_change", "room",
    "rampage", "uproar", "future_sight", "focus", "sleep_use", "calls", "instruct", "transform", "struggle", "reaches",
];
/// The power rules that need the target (`rules::against`).
const TARGET_POWER: [&str; 10] = [
    "weight_ratio", "target_hp", "target_hp_100", "faster", "slower", "hit_by_target", "target_hurt", "target_moved",
    "target_status", "target_poisoned",
];

const TARGET_KINDS: [&str; 15] = [
    "adjacentFoe",
    "normal", "any", "self", "all", "allyTeam", "allySide", "allAdjacentFoes", "allAdjacent", "adjacentAlly", "allies", "foeSide",
    "adjacentAllyOrSelf", "scripted", "randomNormal",
];

#[derive(Clone)]
pub struct Secondary {
    pub chance: f64,
    pub volatile: Option<Id>,
    pub status: Option<Id>,
    /// one of these, picked evenly (Dire Claw)
    pub status_one_of: Vec<Id>,
    pub boost: Vec<(usize, i64)>,
    /// only on a target whose stages rose this turn (Alluring Voice, Burning Jealousy, 053)
    pub if_rose: bool,
    /// PP the target's last move loses (Eerie Spell, 053)
    pub spite: i64,
    /// what the user gains (Ancient Power)
    pub self_boost: Vec<(usize, i64)>,
}

/// Damage that is set, whatever anyone's stats, items or stages say.
#[derive(Clone, Copy, PartialEq)]
pub enum Fixed {
    HalfHp,
    UserHp,
    Level,
    Endeavor,
    /// Fissure and the like: all of it
    Ohko,
    /// Counter and the like: what its user is owed
    Owed(i64),
}

#[derive(Clone)]
pub struct Charge {
    pub boost: Vec<(usize, i64)>,
    pub skip: Option<Id>,
    pub weak_in: Vec<Id>,
    /// where its user is out of reach until it hits: "gone" (Phantom Force, 037), "under", "water" or "sky" (053)
    pub hide: Option<Id>,
}

#[derive(Clone, Default)]
pub struct Effects {
    /// The entry's keys in its own order: the order its handlers run in.
    pub keys: Vec<Id>,
    pub first_turn_only: bool,
    pub volatile: Option<Id>,
    pub target_boost: Vec<(usize, i64)>,
    /// (turns range or none, deals damage)
    pub trap: Option<(Option<(i64, i64)>, bool)>,
    pub status: Option<Id>,
    pub secondary: Option<Vec<Secondary>>,
    pub self_drop: Vec<(usize, i64)>,
    pub recoil: Option<(i64, i64)>,
    pub drain: Option<(i64, i64)>,
    /// "protect", or the kind of shield
    pub protect: Option<Id>,
    pub crit_stage: i64,
    pub type_immunity: bool,
    pub weather: Option<Id>,
    pub terrain: Option<Id>,
    pub weather_ball: bool,
    /// weather -> percent, or none for "never misses"
    pub weather_accuracy: Vec<(Id, Option<i64>)>,
    pub side_condition: Option<Id>,
    /// Stealth Rock, Spikes or Toxic Spikes, laid on the foes' side (038)
    pub hazard: Option<Id>,
    pub mortal_spin: bool,
    pub break_screens: bool,
    pub redirect: Option<Id>,
    /// "plain", "baton" or "shed"
    pub pivot: Option<Id>,
    pub force_switch: bool,
    pub ignore_stages: bool,
    pub knock_off: bool,
    /// Explosion: its user faints hit or miss, before it has a target; Memento's only once it lands (051)
    pub faints_always: bool,
    /// Double Shock, Burn Up: the type its user must have, and loses (051)
    pub spends_type: Option<usize>,
    /// Clangorous Soul, Belly Drum: (the part of max HP paid, the stages it buys)
    pub pays_hp: Option<((i64, i64), Vec<(usize, i64)>)>,
    /// Stone Axe, Ceaseless Edge: the hazard laid once it hit
    pub lays: Option<Id>,
    /// After You: true; Quash: false
    pub moves_next: bool,
    pub weight_power: bool,
    pub stage_power: bool,
    /// Stomping Tantrum: x2 after a failed move; Triple Axel and Population Bomb: accuracy per hit; Triple Axel: power per hit (034)
    pub failed_power: bool,
    pub multi_accuracy: bool,
    pub rising_power: bool,
    /// Order Up (036)
    pub order_up: bool,
    pub terrain_spread: Option<Id>,
    pub trick: bool,
    /// a damaging hit thaws its target, whatever its type
    pub thaws: bool,
    pub heal: Option<(i64, i64)>,
    /// the name of a power rule
    pub power: Option<Id>,
    /// the same, if it needs the target
    pub target_power: Option<Id>,
    /// Night Shade, Endeavor, Super Fang, Final Gambit: damage that no stat changes (053)
    pub fixed: Option<Fixed>,
    /// Counter and the like: (the hit it answers, "Physical", "Special" or "last"; how many times its damage)
    pub hits_back: Option<(Id, (i64, i64))>,
    /// Fickle Beam: % for twice the power
    pub all_out: Option<f64>,
    /// Power Swap, Guard Swap, Power Split, Guard Split: the stats they take
    pub stats: Vec<usize>,
    /// Soak, Magic Powder: the one type the target has after it. Trick-or-Treat, Forest's Curse: the one it has as well
    pub new_type: Option<usize>,
    /// Worry Seed, Simple Beam
    pub sets_ability: Option<Id>,
    /// Spite: the PP it takes
    pub spite: i64,
    /// Gravity and the like: which of `rooms::ROOMS`
    pub room: Option<usize>,
    /// Fell Stinger
    pub ko_boost: Vec<(usize, i64)>,
    /// Growth in sun, instead of target_boost
    pub sun_boost: Vec<(usize, i64)>,
    pub attack_stat: Option<usize>,
    pub defense_stat: Option<usize>,
    pub freeze_dry: bool,
    pub terrain_priority: Option<Id>,
    pub helping_hand: bool,
    /// Sucker Punch: fails unless its target is about to attack
    pub needs_attack: bool,
    pub haze: bool,
    pub breaks_protect: bool,
    pub roost: bool,
    pub charge: Option<Charge>,
    /// Outrage and its like; Uproar; Future Sight (053, step 3: turns.rs)
    pub rampage: bool,
    pub uproar: bool,
    pub future_sight: bool,
    /// Focus Punch ("punch"), Beak Blast ("beak")
    pub focus: Option<Id>,
    /// Sleep Talk and Snore: used asleep, and only then
    pub sleep_use: bool,
    /// "sleeptalk" or "copycat": it uses another move
    pub calls: Option<Id>,
    pub struggle: bool,
    /// where it reaches a Pokémon that is out of sight, as `Charge::hide`
    pub reaches: Option<Id>,
}

#[derive(Clone)]
pub struct MoveData {
    /// index into the type chart, or none for a typeless hit
    pub kind: Option<usize>,
    pub category: Id,
    pub base_power: i64,
    /// none: never misses
    pub accuracy: Option<i64>,
    pub priority: i64,
    pub target: Id,
    pub flags: Vec<Id>,
    /// (fixed count, or none for the 2-5 spread)
    pub multihit: Option<Option<i64>>,
    pub grassy_halved: bool,
    pub effects: Effects,
    /// why this engine can't play it, if it can't
    pub unsupported: Option<String>,
}

impl MoveData {
    pub fn is_status(&self) -> bool {
        self.category == "Status"
    }
}

pub struct Species {
    pub types: Vec<usize>,
    /// base stats in LONG_STATS order
    pub stats: [i64; 6],
    pub abilities: Vec<Id>,
    /// kilograms (Low Kick)
    pub weight: f64,
    /// "F", "M", "N" (none), or none when it could be either (Attract)
    pub gender: Option<Id>,
}

pub struct Data {
    pub moves: Map<Id, MoveData>,
    /// PP of every move the move data knows, modeled or not
    pub move_pp: Map<Id, i64>,
    pub species: Map<Id, Species>,
    pub types: Vec<Id>,
    chart: Vec<f64>,
    pub mega_stones: Set<Id>,
    /// stone -> species -> the Mega form it takes
    pub megas: Map<Id, Map<Id, Id>>,
    pub modeled_abilities: Set<Id>,
    pub inert_abilities: Set<Id>,
    pub modeled_items: Set<Id>,
    pub inert_items: Set<Id>,
    pub light_ball_species: Id,
    /// Fling's power with each item, where it isn't 30
    pub fling: Map<Id, i64>,
    /// nature -> (raised, lowered) as indexes into LONG_STATS, or none for a neutral one
    pub natures: Map<Id, Option<(usize, usize)>>,
}

impl Data {
    pub fn type_index(&self, name: &str) -> Option<usize> {
        self.types.iter().position(|t| t.eq_ignore_ascii_case(name))
    }
    pub fn type_name(&self, index: usize) -> Id {
        self.types[index]
    }
    pub fn chart(&self, attack: usize, defend: usize) -> f64 {
        self.chart[attack * self.types.len() + defend]
    }
}

static DATA: OnceLock<Data> = OnceLock::new();

/// The loaded tables. `load` must have succeeded first.
pub fn data() -> &'static Data {
    DATA.get().expect("engine data is loaded before any game is played")
}

pub fn load(text: &str) -> Result<(), String> {
    let parsed = build(&json::parse(text)?)?;
    let _ = DATA.set(parsed);
    Ok(())
}

fn field<'a>(v: &'a Json, key: &str) -> Result<&'a Json, String> {
    v.get(key).ok_or_else(|| format!("the data has no '{key}'"))
}
fn text(v: &Json) -> Result<Id, String> {
    v.as_str().map(intern).ok_or_else(|| "expected a string".to_string())
}
fn number(v: &Json) -> Result<i64, String> {
    v.as_i64().ok_or_else(|| "expected a number".to_string())
}
fn list(v: &Json) -> Result<&[Json], String> {
    v.as_arr().ok_or_else(|| "expected a list".to_string())
}
fn object(v: &Json) -> Result<&[(String, Json)], String> {
    v.as_obj().ok_or_else(|| "expected an object".to_string())
}
fn texts(v: &Json) -> Result<Vec<Id>, String> {
    list(v)?.iter().map(text).collect()
}
fn id_set(v: &Json) -> Result<Set<Id>, String> {
    Ok(texts(v)?.into_iter().collect())
}

fn stages(v: &Json) -> Result<Vec<(usize, i64)>, String> {
    object(v)?
        .iter()
        .map(|(k, n)| Ok((stage_index(k).ok_or_else(|| format!("unknown stat: {k}"))?, number(n)?)))
        .collect()
}

fn pair(v: &Json) -> Result<(i64, i64), String> {
    match list(v)? {
        [a, b] => Ok((number(a)?, number(b)?)),
        _ => Err("expected two numbers".into()),
    }
}

const STATUSES: [&str; 6] = ["brn", "par", "psn", "tox", "slp", "frz"];
const WEATHERS: [&str; 4] = ["sun", "rain", "sand", "snow"];
const TERRAINS: [&str; 4] = ["electric", "grassy", "misty", "psychic"];
const PROTECTS: [&str; 7] = ["protect", "kingsshield", "spikyshield", "banefulbunker", "endure", "wideguard", "quickguard"];
const HIDES: [&str; 4] = ["gone", "under", "water", "sky"];
const PIVOTS: [&str; 3] = ["plain", "baton", "shed"];
const REDIRECTS: [&str; 2] = ["followme", "ragepowder"];
const SIDES: [&str; 5] = ["reflect", "lightscreen", "auroraveil", "safeguard", "tailwind"];

/// A setting this engine models, or an error naming it.
fn known(what: &str, value: Id, modeled: &[&str]) -> Result<Id, String> {
    if modeled.contains(&value) {
        Ok(value)
    } else {
        Err(format!("{what} not modeled by the Rust engine: {value}"))
    }
}

fn effects(v: &Json, type_of: &dyn Fn(&str) -> Result<usize, String>) -> Result<Effects, String> {
    let mut e = Effects::default();
    for (key, value) in object(v)? {
        if !EFFECT_KEYS.contains(&key.as_str()) {
            return Err(format!("effect not modeled by the Rust engine: {key}"));
        }
        e.keys.push(intern(key));
        match key.as_str() {
            "first_turn_only" => e.first_turn_only = true,
            "volatile" => {
                let name = text(value)?;
                if !["confusion", "taunt", "encore", "disable", "leechseed", "torment", "aquaring", "ingrain", "magnetrise"].contains(&name) {
                    return Err(format!("volatile not modeled by the Rust engine: {name}"));
                }
                e.volatile = Some(name);
            }
            "target_boost" => e.target_boost = stages(value)?,
            "trap" => {
                let turns = match field(value, "turns")? {
                    Json::Null => None,
                    t => Some(pair(t)?),
                };
                e.trap = Some((turns, field(value, "dmg")?.as_bool().unwrap_or(false)));
            }
            "status" => e.status = Some(known("status", text(value)?, &STATUSES)?),
            "secondary" => {
                let mut all = Vec::new();
                for sec in list(value)? {
                    for (k, _) in object(sec)? {
                        if !["chance", "volatile", "status", "status_one_of", "boost", "self_boost", "if_rose", "spite"].contains(&k.as_str()) {
                            return Err(format!("secondary effect not modeled by the Rust engine: {k}"));
                        }
                    }
                    let volatile = sec.some("volatile").map(text).transpose()?;
                    if volatile.is_some_and(|name| !["flinch", "confusion", "throatchop", "healblock", "saltcure", "syrupbomb"].contains(&name)) {
                        return Err("secondary volatile not modeled by the Rust engine".into());
                    }
                    all.push(Secondary {
                        chance: field(sec, "chance")?.as_f64().ok_or("a chance is a number")?,
                        volatile,
                        status: sec.some("status").map(|v| known("status", text(v)?, &STATUSES)).transpose()?,
                        status_one_of: sec
                            .some("status_one_of")
                            .map(|v| texts(v)?.iter().map(|s| known("status", s, &STATUSES)).collect::<Result<Vec<_>, _>>())
                            .transpose()?
                            .unwrap_or_default(),
                        boost: sec.some("boost").map(stages).transpose()?.unwrap_or_default(),
                        if_rose: sec.some("if_rose").is_some(),
                        spite: sec.some("spite").and_then(Json::as_i64).unwrap_or(0),
                        self_boost: sec.some("self_boost").map(stages).transpose()?.unwrap_or_default(),
                    });
                }
                e.secondary = Some(all);
            }
            "self_drop" => e.self_drop = stages(value)?,
            "recoil" => e.recoil = Some(pair(value)?),
            "drain" => e.drain = Some(pair(value)?),
            "protect" => {
                let kind = if value.as_bool() == Some(true) { "protect" } else { text(value)? };
                e.protect = Some(known("protect", kind, &PROTECTS)?);
            }
            "crit_stage" => e.crit_stage = number(value)?,
            "type_immunity" => e.type_immunity = true,
            "weather" => e.weather = Some(known("weather", text(value)?, &WEATHERS)?),
            "terrain" => e.terrain = Some(known("terrain", text(value)?, &TERRAINS)?),
            "weather_ball" => e.weather_ball = true,
            "thaws" => e.thaws = true,
            "heal" => e.heal = Some(pair(value)?),
            "power" => {
                let rules = ["user_hp", "facade", "acrobatics", "last_respects", "misty_terrain", "rising_voltage", "rage_fist", "round",
                    "low_hp", "dropped", "spit_up", "fling"];
                let rule = text(value)?;
                e.target_power = TARGET_POWER.contains(&rule).then_some(rule);
                e.power = Some(if e.target_power.is_some() { rule } else { known("power", rule, &rules)? });
            }
            "attack_stat" => e.attack_stat = stage_index(text(value)?),
            "defense_stat" => e.defense_stat = stage_index(text(value)?),
            "freeze_dry" => e.freeze_dry = true,
            "terrain_priority" => e.terrain_priority = Some(known("terrain", text(value)?, &TERRAINS)?),
            "helping_hand" => e.helping_hand = true,
            "needs_attack" => e.needs_attack = true,
            "haze" => e.haze = true,
            "breaks_protect" => e.breaks_protect = true,
            "weather_accuracy" => {
                for (weather, pct) in object(value)? {
                    let pct = if pct.as_bool() == Some(true) { None } else { Some(number(pct)?) };
                    e.weather_accuracy.push((intern(weather), pct));
                }
            }
            "side_condition" => e.side_condition = Some(known("side condition", text(value)?, &SIDES)?),
            "hazard" => e.hazard = Some(known("hazard", text(value)?, &crate::rules::HAZARDS)?),
            "mortal_spin" => e.mortal_spin = true,
            "break_screens" => e.break_screens = true,
            "redirect" => e.redirect = Some(known("redirect", text(value)?, &REDIRECTS)?),
            "pivot" => {
                let kind = if value.as_bool() == Some(true) { "plain" } else { text(value)? };
                e.pivot = Some(known("pivot", kind, &PIVOTS)?);
            }
            "force_switch" => e.force_switch = true,
            "ignore_stages" => e.ignore_stages = true,
            "knock_off" => e.knock_off = true,
            "self_faint" => match text(value)? {
                "always" => e.faints_always = true,
                "if_hit" => {}
                other => return Err(format!("self_faint not modeled: {other}")),
            },
            "spends_type" => e.spends_type = Some(type_of(text(value)?)?),
            "fixed" => {
                e.fixed = Some(match text(value)? {
                    "half_hp" => Fixed::HalfHp,
                    "user_hp" => Fixed::UserHp,
                    "level" => Fixed::Level,
                    "endeavor" => Fixed::Endeavor,
                    "ohko" => Fixed::Ohko,
                    other => return Err(format!("fixed damage not modeled by the Rust engine: {other}")),
                })
            }
            "hits_back" => {
                let last = known("hits_back", text(field(value, "last")?)?, &["Physical", "Special", "last"])?;
                e.hits_back = Some((last, pair(field(value, "times")?)?));
            }
            "all_out" => e.all_out = Some(value.as_f64().ok_or("a chance is a number")?),
            "swap_stages" | "split_stats" => {
                e.stats = texts(value)?.iter().map(|s| stage_index(s).ok_or_else(|| format!("unknown stat: {s}"))).collect::<Result<_, _>>()?;
            }
            "soak" | "adds_type" => e.new_type = Some(type_of(text(value)?)?),
            "sets_ability" => e.sets_ability = Some(text(value)?),
            "spite" => e.spite = number(value)?,
            "room" => {
                let name = known("room", text(value)?, &crate::rooms::ROOMS)?;
                e.room = crate::rooms::ROOMS.iter().position(|r| *r == name);
            }
            "ko_boost" => e.ko_boost = stages(value)?,
            "sun_boost" => e.sun_boost = stages(value)?,
            "pays_hp" => {
                e.pays_hp = Some((pair(field(value, "part")?)?, stages(field(value, "boost")?)?));
            }
            "lays" => e.lays = Some(known("hazard", text(value)?, &crate::rules::HAZARDS)?),
            "moves_next" => e.moves_next = value.as_bool().ok_or("moves_next is true or false")?,
            "weight_power" => e.weight_power = true,
            "stage_power" => e.stage_power = true,
            "failed_power" => e.failed_power = true,
            "multi_accuracy" => e.multi_accuracy = true,
            "rising_power" => e.rising_power = true,
            "order_up" => e.order_up = true,
            "terrain_spread" => e.terrain_spread = Some(known("terrain", text(value)?, &TERRAINS)?),
            "trick" => e.trick = true,
            "roost" => e.roost = true,
            "rampage" => e.rampage = true,
            "uproar" => e.uproar = true,
            "future_sight" => e.future_sight = true,
            "focus" => e.focus = Some(known("focus", text(value)?, &["punch", "beak"])?),
            "sleep_use" => e.sleep_use = true,
            "calls" => e.calls = Some(known("calls", text(value)?, &["sleeptalk", "copycat"])?),
            "struggle" => e.struggle = true,
            "reaches" => e.reaches = Some(known("reaches", text(value)?, &HIDES)?),
            "charge" => {
                for (k, _) in object(value)? {
                    if !["boost", "skip", "weak_in", "hide"].contains(&k.as_str()) {
                        return Err(format!("charge setting not modeled by the Rust engine: {k}"));
                    }
                }
                e.charge = Some(Charge {
                    boost: value.some("boost").map(stages).transpose()?.unwrap_or_default(),
                    skip: value.some("skip").map(text).transpose()?,
                    weak_in: value.some("weak_in").map(texts).transpose()?.unwrap_or_default(),
                    hide: value.some("hide").map(|v| known("hide", text(v)?, &HIDES)).transpose()?,
                });
            }
            // rest, cure_team, yawn, trick_room, weather_heal, substitute and shed_tail are flags: the key says it all
            _ => {}
        }
    }
    Ok(e)
}

fn build(root: &Json) -> Result<Data, String> {
    let chart_json = object(field(root, "type_chart")?)?;
    let types: Vec<Id> = chart_json.iter().map(|(k, _)| intern(k)).collect();
    let mut chart = vec![1.0; types.len() * types.len()];
    for (a, (_, row)) in chart_json.iter().enumerate() {
        for (name, value) in object(row)? {
            let d = types.iter().position(|t| *t == name).ok_or("unknown type in the chart")?;
            chart[a * types.len() + d] = value.as_f64().ok_or("a chart entry is a number")?;
        }
    }
    let type_of = |name: &str| -> Result<usize, String> {
        types.iter().position(|t| t.eq_ignore_ascii_case(name)).ok_or_else(|| format!("unknown type: {name}"))
    };

    let mut moves = Map::default();
    for (id, m) in object(field(root, "moves")?)? {
        let (effects, mut unsupported) = match effects(field(m, "effects")?, &type_of) {
            Ok(e) => (e, None),
            Err(why) => (Effects::default(), Some(why)),
        };
        let target = text(field(m, "target")?)?;
        if !TARGET_KINDS.contains(&target) {
            unsupported = Some(format!("target kind not modeled: {target}"));
        }
        let multihit = match field(m, "multihit")? {
            Json::Null => None,
            Json::Arr(_) => Some(None),
            n => Some(Some(number(n)?)),
        };
        moves.insert(
            intern(id),
            MoveData {
                kind: m.some("type").map(|t| type_of(t.as_str().unwrap_or(""))).transpose()?,
                category: text(field(m, "category")?)?,
                base_power: m.some("base_power").and_then(Json::as_i64).unwrap_or(0),
                accuracy: field(m, "accuracy")?.as_i64(),
                priority: number(field(m, "priority")?)?,
                target,
                flags: texts(field(m, "flags")?)?,
                multihit,
                grassy_halved: field(m, "grassy_halved")?.as_bool().unwrap_or(false),
                effects,
                unsupported,
            },
        );
    }

    let mut species = Map::default();
    for s in list(field(root, "species")?)? {
        let name = text(field(s, "name")?)?;
        let base = field(s, "stats")?;
        let mut stats = [0; 6];
        for (i, long) in LONG_STATS.iter().enumerate() {
            stats[i] = number(field(base, long)?)?;
        }
        let abilities = texts(field(s, "abilities")?)?.iter().map(|a| intern(&key(a))).collect();
        species.insert(
            name,
            Species {
                types: texts(field(s, "types")?)?.iter().map(|t| type_of(t)).collect::<Result<_, _>>()?,
                stats,
                abilities,
                weight: field(s, "weight")?.as_f64().ok_or("a weight is a number")?,
                gender: s.some("gender").map(text).transpose()?,
            },
        );
    }

    let mut megas = Map::default();
    for (stone, forms) in object(field(root, "megas")?)? {
        let mut by_species = Map::default();
        for (name, form) in object(forms)? {
            by_species.insert(intern(name), text(form)?);
        }
        megas.insert(intern(stone), by_species);
    }

    let move_pp = object(field(root, "move_pp")?)?
        .iter()
        .map(|(k, v)| Ok((intern(k), number(v)?)))
        .collect::<Result<_, String>>()?;

    let fling = match root.some("fling") {
        Some(powers) => object(powers)?.iter().map(|(k, v)| Ok((intern(k), number(v)?))).collect::<Result<_, String>>()?,
        None => Map::default(),
    };

    let long = |v: &Json| -> Result<usize, String> {
        let name = text(v)?;
        LONG_STATS.iter().position(|s| *s == name).ok_or_else(|| format!("unknown stat: {name}"))
    };
    let mut natures = Map::default();
    for (name, pair) in object(field(root, "natures")?)? {
        let pair = match pair {
            Json::Null => None,
            p => match list(p)? {
                [up, down] => Some((long(up)?, long(down)?)),
                _ => return Err("a nature raises one stat and lowers one".into()),
            },
        };
        natures.insert(intern(name), pair);
    }

    Ok(Data {
        natures,
        fling,
        moves,
        move_pp,
        species,
        types,
        chart,
        mega_stones: id_set(field(root, "mega_stones")?)?,
        megas,
        modeled_abilities: id_set(field(root, "modeled_abilities")?)?,
        inert_abilities: id_set(field(root, "inert_abilities")?)?,
        modeled_items: id_set(field(root, "modeled_items")?)?,
        inert_items: id_set(field(root, "inert_items")?)?,
        light_ball_species: text(field(root, "light_ball_species")?)?,
    })
}
