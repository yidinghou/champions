//! The damage formula in Showdown's modifier order, flooring each step, as calc/ does it. Level is 50.

use crate::data::{data, Fixed, Id, MoveData, ATK, DEF, SPA, SPD};
use crate::state::Volatile;
use crate::state::Mon;

/// A move as it is used right now: -ate abilities, Weather Ball and Sheer Force can change it.
#[derive(Clone)]
pub struct Used {
    pub id: Id,
    /// type chart index; none for confusion's typeless self-hit
    pub kind: Option<usize>,
    pub category: Id,
    pub base_power: i64,
    pub accuracy: Option<i64>,
    pub priority: i64,
    pub target: Id,
    pub flags: &'static [Id],
    /// weathers that halve its power
    pub weak_in: &'static [Id],
    pub grassy_halved: bool,
    pub multihit: Option<Option<i64>>,
    pub ate: bool,
    pub sheer: bool,
    /// ignores the target's defending and evasion stages (Darkest Lariat)
    pub ignore_stages: bool,
    /// 4096ths on the move's power chain (Knock Off, Expanding Force)
    pub bp_mod: i64,
    pub weight_power: bool,
    pub stage_power: bool,
    pub knock_off: bool,
    /// the stat that attacks or defends instead of the category's (Body Press, Psyshock)
    pub atk_stat: Option<usize>,
    pub def_stat: Option<usize>,
    pub freeze_dry: bool,
    /// a power rule that needs the target
    pub target_power: Option<Id>,
    pub rising: bool,
    /// damage that no stat changes: Super Fang, Final Gambit, Night Shade... (053)
    pub fixed: Option<Fixed>,
    /// Counter and the like: the hit it answers
    pub answers: Option<Id>,
    /// Snipe Shot: nothing draws it away (051)
    pub tracks: bool,
    /// Foul Play: the target's Attack; Analytic: moving last (037)
    pub foul_play: bool,
    pub analytic: bool,
    /// Flying Press: Flying's effectiveness too (053)
    pub flying_press: bool,
    /// Shell Side Arm: physical if that does more (`rules::side_arm`), and then it touches
    pub side_arm: bool,
    pub touches: bool,
    /// where it reaches a Pokémon out of sight, and whether it is hitting one there for twice the damage (053)
    pub reaches: Option<Id>,
    pub hit_hidden: bool,
}

impl Used {
    /// The move's data as it stands.
    pub fn plain(id: Id, m: &'static MoveData) -> Used {
        Used {
            id,
            kind: m.kind,
            category: m.category,
            base_power: m.base_power,
            accuracy: m.accuracy,
            priority: m.priority,
            target: m.target,
            flags: &m.flags,
            weak_in: &[],
            grassy_halved: m.grassy_halved,
            multihit: m.multihit,
            ate: false,
            sheer: false,
            ignore_stages: false,
            bp_mod: 4096,
            weight_power: false,
            stage_power: false,
            knock_off: false,
            atk_stat: None,
            def_stat: None,
            freeze_dry: false,
            target_power: None,
            rising: false,
            fixed: None,
            answers: None,
            tracks: false,
            foul_play: false,
            analytic: false,
            flying_press: false,
            side_arm: false,
            touches: false,
            reaches: None,
            hit_hidden: false,
        }
    }
    /// Confusion's self-hit.
    pub fn self_hit() -> Used {
        Used {
            id: "confusion",
            kind: None,
            category: "Physical",
            base_power: 40,
            accuracy: None,
            priority: 0,
            target: "self",
            flags: &[],
            weak_in: &[],
            grassy_halved: false,
            multihit: None,
            ate: false,
            sheer: false,
            ignore_stages: false,
            bp_mod: 4096,
            weight_power: false,
            stage_power: false,
            knock_off: false,
            atk_stat: None,
            def_stat: None,
            freeze_dry: false,
            target_power: None,
            rising: false,
            fixed: None,
            answers: None,
            tracks: false,
            foul_play: false,
            analytic: false,
            flying_press: false,
            side_arm: false,
            touches: false,
            reaches: None,
            hit_hidden: false,
        }
    }
    pub fn flag(&self, name: &str) -> bool {
        self.flags.iter().any(|f| *f == name) || (self.touches && name == "contact")
    }
    pub fn is_status(&self) -> bool {
        self.category == "Status"
    }
    pub fn damaging(&self) -> bool {
        !self.is_status() && self.base_power != 0
    }
    pub fn type_is(&self, name: &str) -> bool {
        self.kind.is_some_and(|k| data().type_name(k).eq_ignore_ascii_case(name))
    }
}

pub const MOLD_BREAKERS: [&str; 3] = ["moldbreaker", "teravolt", "turboblaze"];
const BREAKABLE: [&str; 22] = [
    "voltabsorb", "waterabsorb", "lightningrod", "stormdrain", "sapsipper", "motordrive", "levitate", "eelevate",
    "thickfat", "multiscale", "filter", "shellarmor", "bulletproof", "magicbounce", "clearbody", "whitesmoke",
    "hypercutter", "guarddog", "sandveil", "snowcloak", "auraguard", "battlearmor",
];
const BREAKABLE_TOO: [&str; 27] = [
    "contrary", "defiant", "competitive", "mirrorarmor", "flashfire", "unaware", "immunity", "waterveil", "sturdy",
    "armortail", "queenlymajesty", "solidrock", "friendguard", "flowerveil",
    "marvelscale", "leafguard", "illuminate", "telepathy", "magmaarmor", "limber", "disguise", "goodasgold", "overcoat",
    "damp", "soundproof", "insomnia", "simple",
];

/// x1.5 Sp. Atk beside a partner with either (053).
pub const CHARGED: [&str; 2] = ["plus", "minus"];

/// Does `user`'s Mold Breaker switch off `target`'s ability against this move?
pub fn breaks(user: &Mon, target: &Mon) -> bool {
    !std::ptr::eq(user, target)
        && MOLD_BREAKERS.contains(&user.ability)
        && (BREAKABLE.contains(&target.ability) || BREAKABLE_TOO.contains(&target.ability))
}

/// The -ate abilities and the type each gives a Normal move.
pub fn ate_type(ability: &str) -> Option<&'static str> {
    match ability {
        "pixilate" => Some("Fairy"),
        "aerilate" => Some("Flying"),
        "refrigerate" => Some("Ice"),
        "dragonize" => Some("Dragon"),
        _ => None,
    }
}

/// On the ground whatever its type or ability: Gravity, Ingrain, Smack Down, an Iron Ball (053).
pub fn held_down(mon: &Mon) -> bool {
    ["gravity", "ingrain", "smackdown"].iter().any(|v| mon.has_vol(v)) || mon.using() == Some("ironball")
}

/// Its Defense or Sp. Def, before stages: each the other's in Wonder Room, which leaves the stages where they are (053).
pub fn defending_stat(mon: &Mon, stat: usize) -> i64 {
    let stat = match stat {
        DEF if mon.has_vol("wonderroom") => SPD,
        SPD if mon.has_vol("wonderroom") => DEF,
        _ => stat,
    };
    mon.stats[stat + 1]
}

/// Terrain and Ground moves only touch grounded Pokemon. `ability`: judge by this one instead of the mon's own.
pub fn is_grounded(mon: &Mon, ability: Option<Id>) -> bool {
    if held_down(mon) {
        return true;
    }
    let ability = ability.unwrap_or(mon.ability);
    !mon.has_type("flying") && ability != "levitate" && ability != "eelevate" && !mon.has_vol("magnetrise") && mon.using() != Some("airballoon")
}

pub fn effectiveness(move_type: usize, types: &[usize], ignore: &[&str]) -> f64 {
    let d = data();
    let mut mult = 1.0;
    for t in types {
        let mut m = d.chart(move_type, *t);
        if m == 0.0 && ignore.iter().any(|name| d.type_name(*t).eq_ignore_ascii_case(name)) {
            m = 1.0;
        }
        mult *= m;
    }
    mult
}

/// `effectiveness` for one move: Freeze-Dry is super effective on Water instead of resisted, Flying Press is Flying too.
pub fn move_effectiveness(mv: &Used, types: &[usize], ignore: &[&str]) -> f64 {
    let Some(kind) = mv.kind else { return 1.0 };
    let mult = effectiveness(kind, types, ignore);
    let water = data().type_index("Water").is_some_and(|w| types.contains(&w));
    let mult = if mv.freeze_dry && water { mult * 4.0 } else { mult };
    match data().type_index("Flying") {
        Some(flying) if mv.flying_press => mult * effectiveness(flying, types, &[]),
        _ => mult,
    }
}

/// Showdown's chained modifier: `num` is in 4096ths. Rounds half down.
pub fn modify(value: i64, num: i64) -> i64 {
    (value * num + 2047) / 4096
}
/// Combine two 4096ths modifiers.
pub fn chain(a: i64, b: i64) -> i64 {
    (a * b + 2048) >> 12
}

fn type_boost(item: &str) -> Option<&'static str> {
    Some(match item {
        "silkscarf" => "Normal",
        "charcoal" => "Fire",
        "mysticwater" => "Water",
        "magnet" => "Electric",
        "miracleseed" => "Grass",
        "nevermeltice" => "Ice",
        "blackbelt" => "Fighting",
        "poisonbarb" => "Poison",
        "softsand" => "Ground",
        "sharpbeak" => "Flying",
        "twistedspoon" => "Psychic",
        "silverpowder" => "Bug",
        "hardstone" => "Rock",
        "spelltag" => "Ghost",
        "dragonfang" => "Dragon",
        "blackglasses" => "Dark",
        "metalcoat" => "Steel",
        "fairyfeather" => "Fairy",
        _ => return None,
    })
}

fn resist_berry(item: &str) -> Option<&'static str> {
    Some(match item {
        "occaberry" => "Fire",
        "passhoberry" => "Water",
        "wacanberry" => "Electric",
        "rindoberry" => "Grass",
        "yacheberry" => "Ice",
        "chopleberry" => "Fighting",
        "kebiaberry" => "Poison",
        "shucaberry" => "Ground",
        "cobaberry" => "Flying",
        "payapaberry" => "Psychic",
        "tangaberry" => "Bug",
        "chartiberry" => "Rock",
        "kasibberry" => "Ghost",
        "habanberry" => "Dragon",
        "colburberry" => "Dark",
        "babiriberry" => "Steel",
        "roseliberry" => "Fairy",
        "chilanberry" => "Normal",
        _ => return None,
    })
}

pub fn is_type_item(item: &str) -> bool {
    type_boost(item).is_some() || resist_berry(item).is_some()
}

/// Does this held item halve this hit?
pub fn berry_halves(item: Option<Id>, move_type: Option<usize>, eff: f64) -> bool {
    let Some(of) = item.and_then(resist_berry) else { return false };
    move_type.is_some_and(|t| data().type_name(t) == of) && (eff > 1.0 || of == "Normal")
}

fn field_bp_mod(weather: Option<Id>, terrain: Option<Id>, mv: &Used, attacker: &Mon, defender: &Mon, def_ability: Id) -> i64 {
    let mut num: i64 = 4096;
    if weather.is_some_and(|w| mv.weak_in.iter().any(|x| *x == w)) {
        num = 2048;
    }
    if weather == Some("sand") && attacker.ability == "sandforce" && (mv.type_is("Rock") || mv.type_is("Ground") || mv.type_is("Steel")) {
        num = chain(num, 5325);
    }
    let boosted = match terrain {
        Some("electric") => Some("Electric"),
        Some("grassy") => Some("Grass"),
        Some("psychic") => Some("Psychic"),
        _ => None,
    };
    if boosted.is_some_and(|t| mv.type_is(t)) && is_grounded(attacker, None) {
        num = chain(num, 5325);
    }
    if terrain == Some("misty") && mv.type_is("Dragon") && is_grounded(defender, Some(def_ability)) {
        num = chain(num, 2048);
    }
    if terrain == Some("grassy") && mv.grassy_halved && is_grounded(defender, Some(def_ability)) {
        num = chain(num, 2048);
    }
    num
}

fn attacker_bp_mods(attacker: &Mon, mv: &Used, fairy_aura: bool, mut m: i64) -> (i64, i64) {
    // (the item's chain, the ability's chain), each from 4096
    let mut item_mod = 4096;
    if let Some(item) = attacker.using() {
        if type_boost(item).is_some_and(|t| mv.type_is(t)) {
            item_mod = chain(item_mod, 4915);
        }
        if item == "muscleband" && mv.category == "Physical" {
            item_mod = chain(item_mod, 4505);
        }
        if item == "wiseglasses" && mv.category == "Special" {
            item_mod = chain(item_mod, 4505);
        }
    }
    let ab = attacker.ability;
    let mut ability_mod = 4096;
    let flag_boost = match ab {
        "toughclaws" => Some(("contact", 5325)),
        "megalauncher" => Some(("pulse", 6144)),
        "strongjaw" => Some(("bite", 6144)),
        "ironfist" => Some(("punch", 4915)),
        "sharpness" => Some(("slicing", 6144)),
        _ => None,
    };
    if let Some((flag, value)) = flag_boost {
        if mv.flag(flag) {
            ability_mod = chain(ability_mod, value);
        }
    }
    if ab == "technician" && mv.base_power <= 60 {
        ability_mod = chain(ability_mod, 6144);
    }
    if ate_type(ab).is_some() && mv.ate {
        ability_mod = chain(ability_mod, 4915);
    }
    if ab == "sheerforce" && mv.sheer {
        ability_mod = chain(ability_mod, 5325);
    }
    if ab == "firemane" && mv.type_is("Fire") {
        ability_mod = chain(ability_mod, 6144);
    }
    if ab == "analytic" && mv.analytic {
        ability_mod = chain(ability_mod, 5325); // moving last (037)
    }
    if fairy_aura && mv.type_is("Fairy") {
        ability_mod = chain(ability_mod, 5448);
    }
    if ab == "toxicboost" && matches!(attacker.status, Some("psn" | "tox")) && mv.category == "Physical" {
        ability_mod = chain(ability_mod, 8192); // Champions: x2
    }
    m = chain(m, item_mod);
    (m, ability_mod)
}

pub struct Hit<'a> {
    pub crit: bool,
    pub roll: i64,
    pub spread: bool,
    pub ignore: &'a [&'a str],
    pub weather: Option<Id>,
    pub terrain: Option<Id>,
    pub berry_ok: bool,
    pub screens: &'a [Id],
    pub doubles: bool,
    pub hit_mod: i64,
    pub fairy_aura: bool,
    pub friend_guard: bool,
    /// the attacker's partner has Plus or Minus (053)
    pub charged: bool,
}

impl Default for Hit<'_> {
    fn default() -> Self {
        Hit {
            crit: false,
            roll: 100,
            spread: false,
            ignore: &[],
            weather: None,
            terrain: None,
            berry_ok: true,
            screens: &[],
            doubles: false,
            hit_mod: 4096,
            fairy_aura: false,
            friend_guard: false,
            charged: false,
        }
    }
}

pub fn stat_with_stage(value: i64, stage: i64) -> i64 {
    let m = if stage >= 0 { (2 + stage) as f64 / 2.0 } else { 2.0 / (2 - stage) as f64 };
    (value as f64 * m) as i64
}

pub fn damage(attacker: &Mon, defender: &Mon, mv: &Used, hit: &Hit) -> i64 {
    let mut bp = mv.base_power;
    if bp == 0 || mv.is_status() {
        return 0;
    }
    if let Some(rule) = mv.fixed {
        if move_effectiveness(mv, &defender.types, hit.ignore) == 0.0 {
            return 0;
        }
        return match rule {
            Fixed::HalfHp => (defender.hp / 2).max(1),
            Fixed::UserHp => attacker.hp,
            Fixed::Level => 50,
            Fixed::Endeavor => (defender.hp - attacker.hp).max(0),
            Fixed::Ohko => defender.max_hp,
            Fixed::Owed(n) => n,
        };
    }
    let held = !std::ptr::eq(attacker, defender); // confusion's self-hit ignores items, terrain and weather
    let def_ability = if breaks(attacker, defender) { "noability" } else { defender.ability };
    let mut bp_chain = field_bp_mod(hit.weather, hit.terrain, mv, attacker, defender, def_ability);
    if held {
        let (with_item, ability_mod) = attacker_bp_mods(attacker, mv, hit.fairy_aura, bp_chain);
        bp_chain = chain(chain(with_item, ability_mod), hit.hit_mod);
        for _ in 0..attacker.vol("helpinghand").map_or(0, Volatile::int) {
            bp_chain = chain(bp_chain, 6144);
        }
        if mv.type_is("Electric") && attacker.has_vol("charge") {
            bp_chain = chain(bp_chain, 8192); // Charge (053)
        }
    }
    if mv.bp_mod != 4096 {
        bp_chain = chain(bp_chain, mv.bp_mod);
    }
    if bp_chain != 4096 {
        bp = modify(bp, bp_chain).max(1);
    }
    let special = mv.category == "Special";
    let (a_key, d_key) = if special { (SPA, SPD) } else { (ATK, DEF) };
    let (a_key, d_key) = (mv.atk_stat.unwrap_or(a_key), mv.def_stat.unwrap_or(d_key));
    let (mut a_stage, mut d_stage) = (attacker.stages[a_key], defender.stages[d_key]);
    // stats are (hp, atk, def, spa, spd, spe): one past the stage index
    let mut a_base = defending_stat(attacker, a_key);
    if mv.foul_play {
        // Foul Play: the target's Attack, with its stages (037)
        (a_base, a_stage) = (defender.stats[ATK + 1], defender.stages[ATK]);
    }
    if held && def_ability == "unaware" {
        a_stage = 0;
    }
    if held && attacker.ability == "unaware" {
        d_stage = 0;
    }
    if hit.crit {
        a_stage = a_stage.max(0);
        d_stage = d_stage.min(0);
    }
    if mv.ignore_stages {
        d_stage = 0;
    }
    let own_attack = held && mv.atk_stat.is_none(); // Body Press: nothing that raises Attack applies to it
    let mut a = stat_with_stage(a_base, a_stage);
    if own_attack {
        if attacker.using() == Some("lightball") && attacker.species == data().light_ball_species {
            a *= 2;
        }
        if (attacker.ability == "hugepower" || attacker.ability == "purepower") && !special {
            a *= 2;
        }
        if attacker.ability == "solarpower" && hit.weather == Some("sun") && special {
            a = a * 3 / 2;
        }
        // the volatile, not the ability: the boost outlives the ability (Mega Evolution)
        if attacker.has_vol("flashfire") && mv.type_is("Fire") {
            a = a * 3 / 2;
        }
        let boost = match attacker.ability {
            "dragonsmaw" => Some(("Dragon", 6144)),
            "transistor" => Some(("Electric", 5325)),
            _ => None,
        };
        if let Some((_, value)) = boost.filter(|(kind, _)| mv.type_is(kind)) {
            a = modify(a, value);
        }
        let pinch = match attacker.ability {
            "blaze" => Some("Fire"),
            "torrent" => Some("Water"),
            "overgrow" => Some("Grass"),
            _ => None,
        };
        if pinch.is_some_and(|kind| mv.type_is(kind)) && attacker.hp * 3 <= attacker.max_hp {
            a = a * 3 / 2;
        }
        if attacker.ability == "slowstart" && attacker.has_vol("slowstart") && !special {
            a /= 2;
        }
        if def_ability == "thickfat" && (mv.type_is("Fire") || mv.type_is("Ice")) {
            a /= 2;
        }
    }
    let mut d = stat_with_stage(defending_stat(defender, d_key), d_stage);
    if (hit.weather == Some("sand") && d_key == SPD && defender.has_type("rock"))
        || (hit.weather == Some("snow") && d_key == DEF && defender.has_type("ice"))
    {
        d = d * 3 / 2;
    }
    if held {
        if own_attack && special && hit.charged && CHARGED.contains(&attacker.ability) {
            a = modify(a, 6144); // Plus, Minus (053)
        }
        if own_attack && attacker.using() == Some(if special { "choicespecs" } else { "choiceband" }) {
            a = modify(a, 6144);
        }
        if defender.using() == Some("assaultvest") && d_key == SPD {
            d = modify(d, 6144);
        }
        if def_ability == "marvelscale" && defender.status.is_some() && d_key == DEF {
            d = modify(d, 6144); // Marvel Scale: x1.5 Defense with a status (037)
        }
    }
    let guts = attacker.ability == "guts" && attacker.status.is_some() && !special && mv.atk_stat.is_none();
    if guts {
        a = a * 3 / 2;
    }
    let eff = move_effectiveness(mv, &defender.types, hit.ignore);
    if eff == 0.0 {
        return 0;
    }
    let mut dmg = (2 * 50 / 5 + 2) * bp * a / d / 50 + 2;
    if hit.spread {
        dmg = dmg * 3 / 4;
    }
    let boosted = match hit.weather {
        Some("sun") => Some(("Fire", "Water")),
        Some("rain") => Some(("Water", "Fire")),
        _ => None,
    };
    if let Some((up, down)) = boosted {
        if mv.type_is(up) {
            dmg = modify(dmg, 6144);
        } else if mv.type_is(down) {
            dmg = modify(dmg, 2048);
        }
    }
    if hit.crit {
        dmg = dmg * 3 / 2;
    }
    dmg = dmg * hit.roll / 100;
    if mv.kind.is_some_and(|k| attacker.types.contains(&k)) {
        let (n, over) = if attacker.ability == "adaptability" { (2, 1) } else { (3, 2) };
        dmg = dmg * n / over;
    }
    dmg = (dmg as f64 * eff) as i64;
    if attacker.status == Some("brn") && !special && !guts {
        dmg /= 2;
    }
    if held {
        let mut fm = 4096;
        if !hit.crit {
            let up = |name: &str| hit.screens.iter().any(|s| *s == name);
            if up("auroraveil") || (up("reflect") && mv.category == "Physical") || (up("lightscreen") && special) {
                fm = if hit.doubles { 2732 } else { 2048 };
            }
        }
        if attacker.using() == Some("lifeorb") {
            fm = chain(fm, 5324);
        }
        if attacker.using() == Some("expertbelt") && eff > 1.0 {
            fm = chain(fm, 4915);
        }
        if hit.berry_ok && berry_halves(defender.using(), mv.kind, eff) {
            fm = chain(fm, 2048);
        }
        let mut defense = 4096;
        if def_ability == "auraguard" && mv.flag("contact") {
            defense = chain(defense, 2048);
        }
        if def_ability == "multiscale" && defender.hp == defender.max_hp {
            defense = chain(defense, 2048);
        }
        if (def_ability == "filter" || def_ability == "solidrock") && eff > 1.0 {
            defense = chain(defense, 3072);
        }
        fm = chain(fm, defense);
        if hit.friend_guard && !MOLD_BREAKERS.contains(&attacker.ability) {
            fm = chain(fm, 3072);
        }
        if defender.has_vol("glaiverush") {
            fm = chain(fm, 8192); // it used Glaive Rush: x2 until its next move (051)
        }
        if defender.has_vol("minimize") && mv.flag("minimize") {
            fm = chain(fm, 8192); // Body Slam and the like flatten a Minimized target (053)
        }
        if mv.hit_hidden {
            fm = chain(fm, 8192);
        }
        if fm != 4096 {
            dmg = modify(dmg, fm);
        }
    }
    dmg.max(1)
}
