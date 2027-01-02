//! The rules the move steps and the turn ask: targeting and immunity (engine/decisions.py), weather and terrain,
//! status, volatiles, side conditions, stat changes, held items and Mega Evolution.

use crate::calc::{self, ate_type, breaks, effectiveness, held_down, is_grounded, modify, Hit, Used};
use crate::data::{Effects, Fixed, data, intern, Id, MoveData, ATK, DEF, SPA, SPD, SPE};
use crate::conditions::stockpiled;
use crate::effects;
use crate::few::Few;
use crate::game;
use crate::held::{fling_power, has_berry};
use crate::rooms::FAIRY_LOCK;
use crate::state::{Battle, Mon, Volatile, Who, V};

pub fn move_data(id: Id) -> Result<&'static MoveData, String> {
    match data().moves.get(id) {
        Some(m) => match &m.unsupported {
            None => Ok(m),
            Some(why) => Err(format!("move not modeled by the Rust engine: {id} ({why})")),
        },
        None => Err(format!("move not modeled: {id}")),
    }
}

/// The data of a move already checked at the start of the game.
pub fn checked(id: Id) -> &'static MoveData {
    &data().moves[id]
}

// ---- targeting and immunity ----

pub const SINGLE_TARGET: [&str; 3] = ["normal", "any", "adjacentFoe"];
/// and these, whoever picks it: Outrage and the like don't let the player (053)
pub const ONE_TARGET: [&str; 4] = ["normal", "any", "adjacentFoe", "randomNormal"];
pub const SPREAD: [&str; 2] = ["allAdjacent", "allAdjacentFoes"];

pub fn locked_move(mon: &Mon) -> Option<(Id, Option<(usize, usize)>)> {
    match mon.vol("charging") {
        Some(Volatile::Charge { mv, target }) => Some((mv, *target)),
        _ => match mon.vol("rampage") {
            Some(Volatile::Rampage { mv, .. }) => Some((mv, None)),
            _ => mon.has_vol("uproar").then_some(("uproar", None)), // turns.rs (053)
        },
    }
}

pub fn fails_not_first_turn(user: &Mon, id: Id) -> bool {
    checked(id).effects.first_turn_only && user.turns_out > 0
}

pub fn ignored_immunities(user: &Mon, mv: &Used, target: &Mon) -> &'static [&'static str] {
    if user.ability == "scrappy" && (mv.type_is("Normal") || mv.type_is("Fighting")) {
        return &["ghost"];
    }
    if mv.type_is("Ground") && held_down(target) {
        return &["flying"];
    }
    &[]
}

#[derive(Clone, Copy)]
pub enum Absorb {
    Boost(usize),
    Heal(i64),
    Volatile(Id),
}

pub fn absorbed_by(user: &Mon, mv: &Used, target: &Mon) -> Option<Absorb> {
    if std::ptr::eq(user, target) || breaks(user, target) {
        return None;
    }
    let (kind, effect) = match target.ability {
        "lightningrod" => ("Electric", Absorb::Boost(SPA)),
        "stormdrain" => ("Water", Absorb::Boost(SPA)),
        "sapsipper" => ("Grass", Absorb::Boost(ATK)),
        "motordrive" => ("Electric", Absorb::Boost(SPE)),
        "voltabsorb" => ("Electric", Absorb::Heal(4)),
        "waterabsorb" => ("Water", Absorb::Heal(4)),
        "flashfire" => ("Fire", Absorb::Volatile("flashfire")),
        _ => return None,
    };
    mv.type_is(kind).then_some(effect)
}

pub const DISABLE_TURNS: i64 = 4; // counting the one it lands on

/// Does Good as Gold keep `user`'s status moves, an ally's included, off `target` (051)?
pub fn good_as_gold(user: &Mon, target: &Mon) -> bool {
    !std::ptr::eq(user, target) && target.ability == "goodasgold" && !breaks(user, target)
}

/// Does Soundproof keep this sound move, an ally's or a status one too, off `target` (053)?
pub fn soundproof(user: &Mon, target: &Mon, mv: &Used) -> bool {
    target.ability == "soundproof" && mv.flag("sound") && !std::ptr::eq(user, target) && !breaks(user, target)
}

/// `allies`: the two are on the same side (Telepathy).
pub fn immunity(user: &Mon, mv: &Used, target: &Mon, type_immunity: bool, allies: bool) -> Option<&'static str> {
    if mv.is_status() && mv.target != "foeSide" && good_as_gold(user, target) {
        return Some("goodasgold"); // not a hazard sent back by Magic Bounce: that lands on the side (051)
    }
    if soundproof(user, target, mv) {
        return Some("soundproof");
    }
    if mv.fixed == Some(Fixed::Endeavor) && !std::ptr::eq(user, target) && user.hp >= target.hp {
        return Some("healthier"); // Endeavor only brings a target down to its user's HP (053)
    }
    if mv.fixed == Some(Fixed::Ohko) {
        // Fissure and the like (053)
        if target.ability == "sturdy" && !breaks(user, target) {
            return Some("sturdy");
        }
        if mv.type_is("Ice") && target.has_type("ice") {
            return Some("type");
        }
    }
    if mv.id == "octolock" && target.has_type("ghost") {
        return Some("type");
    }
    if !std::ptr::eq(user, target) && mv.flag("powder") {
        if target.has_type("grass") {
            return Some("powder"); // Sleep Powder and the like do nothing to a Grass type (051)
        }
        if target.ability == "overcoat" && !breaks(user, target) {
            return Some("overcoat");
        }
    }
    if std::ptr::eq(user, target) || (!mv.damaging() && !type_immunity) {
        return None;
    }
    let broken = breaks(user, target);
    if target.ability == "bulletproof" && mv.flag("bullet") && !broken {
        return Some("bulletproof");
    }
    if target.ability == "telepathy" && allies && !mv.is_status() && !broken {
        return Some("telepathy"); // Telepathy: an ally's attacks don't touch it (037)
    }
    if mv.type_is("Ground") && !target.has_type("flying") && !is_grounded(target, broken.then_some("noability")) {
        return Some("ungrounded");
    }
    let kind = mv.kind?;
    (effectiveness(kind, &target.types, ignored_immunities(user, mv, target)) == 0.0).then_some("type")
}

/// (who really takes a move aimed at `target`, what drew it or none)
pub fn redirected_to(b: &Battle, user: Who, mv: &Used, target: Who) -> (Who, Option<Id>) {
    let u = b.mon(user);
    if !b.doubles || !(ONE_TARGET.contains(&mv.target) || mv.target == "scripted") || u.ability == "stalwart" || mv.tracks {
        return (target, None);
    }
    let powder_immune = u.has_type("grass") || u.ability == "overcoat";
    let mut drawn: Vec<(i64, Id, Who)> = Vec::new();
    for foe in b.foes(user.0) {
        for kind in ["followme", "ragepowder"] {
            if let Some(v) = b.mon(foe).vol(kind) {
                drawn.push((v.int(), kind, foe));
            }
        }
    }
    if powder_immune && drawn.iter().any(|d| d.1 == "ragepowder") {
        drawn.retain(|d| d.1 != "ragepowder");
    }
    let (mon, cause) = if !drawn.is_empty() {
        let mut best = drawn[0];
        for d in &drawn[1..] {
            if d.0 > best.0 {
                best = *d;
            }
        }
        (best.2, best.1)
    } else {
        let cause = if mv.type_is("Electric") {
            "lightningrod"
        } else if mv.type_is("Water") {
            "stormdrain"
        } else {
            return (target, None);
        };
        let mut best: Option<(i64, Who)> = None;
        for who in b.all_active() {
            if who != user && b.mon(who).ability == cause {
                let s = game::speed(b, who);
                if best.is_none_or(|(top, _)| s > top) {
                    best = Some((s, who));
                }
            }
        }
        match best {
            Some((_, who)) => (who, cause),
            None => return (target, None),
        }
    };
    if mon != target {
        (mon, Some(cause))
    } else {
        (target, None)
    }
}

pub struct Targets {
    pub mons: Few<Who>,
    pub drawn_from: Option<Who>,
    pub cause: Option<Id>,
}

pub fn targets(b: &Battle, user: Who, chosen: Option<(usize, usize)>, mv: &Used) -> Targets {
    let plain = |mons| Targets { mons, drawn_from: None, cause: None };
    let one = |who: Who| -> Few<Who> { std::iter::once(who).collect() };
    let foes = b.foes(user.0);
    let ally: Few<Who> = b.alive_active(user.0).into_iter().map(|(_, w)| w).filter(|w| *w != user).collect();
    match mv.target {
        "normal" | "any" | "adjacentFoe" | "randomNormal" => {
            let mut target = chosen.and_then(|(side, slot)| b.at(side, slot));
            if chosen.is_some_and(|(side, _)| side == user.0) && target.is_none_or(|t| b.mon(t).fainted()) {
                return plain(Few::new()); // a fainted ally isn't retargeted (Heal Pulse, 037)
            }
            if target == Some(user) {
                // aimed at its ally, and Ally Switch has since put it there itself (042)
                let Some(ally) = ally.first() else { return plain(Few::new()) };
                target = Some(*ally);
            }
            if target.is_none_or(|t| b.mon(t).fainted()) {
                target = foes.first().copied();
            }
            let Some(target) = target else { return plain(Few::new()) };
            let (mon, cause) = redirected_to(b, user, mv, target);
            Targets { mons: one(mon), drawn_from: cause.map(|_| target), cause }
        }
        "scripted" => {
            // Counter and the like: whoever stands where the hit came from (053)
            let Some((side, slot, _)) = mv.answers.and_then(|kind| b.mon(user).facts.answered(kind)) else { return plain(Few::new()) };
            let mut target = b.at(side, slot).filter(|t| !b.mon(*t).fainted());
            if target.is_none() && mv.answers == Some("last") {
                target = foes.first().copied(); // Metal Burst and Comeuppance find another
            }
            let Some(target) = target else { return plain(Few::new()) };
            let (mon, cause) = redirected_to(b, user, mv, target);
            Targets { mons: one(mon), drawn_from: cause.map(|_| target), cause }
        }
        "adjacentAllyOrSelf" => {
            let target = match chosen.filter(|(side, _)| *side == user.0) {
                Some((side, slot)) => b.at(side, slot).filter(|t| !b.mon(*t).fainted()),
                None => Some(user),
            };
            plain(target.into_iter().collect()) // Acupressure (053)
        }
        "allAdjacentFoes" => plain(foes),
        "allAdjacent" => plain(foes.into_iter().chain(ally).collect()),
        "adjacentAlly" => plain(ally),
        "allies" => plain(one(user).into_iter().chain(ally).collect()), // Life Dew (037)
        _ => plain(one(user)), // self, and the ones that act on the party or the whole field
    }
}

// ---- weather and terrain ----

/// The weather in force: none while anyone on the field has Cloud Nine, though it still counts down (053).
pub fn weather(b: &Battle) -> Option<Id> {
    let (kind, _) = b.arena.weather?;
    (!b.all_active().into_iter().any(|w| b.mon(w).ability == "cloudnine")).then_some(kind)
}
pub fn weather_for(b: &Battle, mon: Who) -> Option<Id> {
    if b.mon(mon).ability == "megasol" {
        Some("sun")
    } else {
        weather(b)
    }
}
pub fn terrain(b: &Battle) -> Option<Id> {
    b.arena.terrain.map(|(t, _)| t)
}

fn field_turns(b: &Battle, setter: Option<Who>, rock: &str) -> i64 {
    match setter {
        Some(s) if b.mon(s).using().is_some_and(|item| item == rock) => 8,
        _ => 5,
    }
}

fn setter_ref(b: &Battle, setter: Option<Who>) -> V {
    V::opt(setter.map(|s| b.mon(s).id))
}

pub fn set_weather(b: &mut Battle, kind: Id, setter: Option<Who>, cause: Id) -> bool {
    if b.arena.weather.is_some_and(|(now, _)| now == kind) {
        return false;
    }
    let rock = match kind {
        "sun" => "heatrock",
        "rain" => "damprock",
        "sand" => "smoothrock",
        _ => "icyrock",
    };
    let n = field_turns(b, setter, rock);
    b.arena.weather = Some((kind, n));
    let mon = setter_ref(b, setter);
    b.log("field", [("effect", V::S("weather")), ("which", V::S(kind)), ("start", V::B(true)), ("turns", V::I(n)),
                        ("mon", mon), ("cause", V::S(cause))]);
    true
}

pub fn set_terrain(b: &mut Battle, kind: Id, setter: Option<Who>, cause: Id) -> bool {
    if terrain(b) == Some(kind) {
        return false;
    }
    let n = field_turns(b, setter, "terrainextender");
    b.arena.terrain = Some((kind, n));
    let mon = setter_ref(b, setter);
    b.log("field", [("effect", V::S("terrain")), ("which", V::S(kind)), ("start", V::B(true)), ("turns", V::I(n)),
                        ("mon", mon), ("cause", V::S(cause))]);
    true
}

pub fn end_terrain(b: &mut Battle, cause: Id) {
    if let Some((kind, _)) = b.arena.terrain.take() {
        b.log("field", [("effect", V::S("terrain")), ("which", V::S(kind)), ("end", V::B(true)), ("cause", V::S(cause))]);
    }
}

pub fn weather_speed(b: &Battle, mon: Who) -> i64 {
    let ability = b.mon(mon).ability;
    let matches = match weather(b) {
        Some("rain") => ability == "swiftswim",
        Some("sun") => ability == "chlorophyll",
        Some("sand") => ability == "sandrush",
        Some("snow") => ability == "slushrush",
        _ => false,
    };
    if matches || (ability == "surgesurfer" && terrain(b) == Some("electric")) {
        2
    } else {
        1
    }
}

pub fn blocks_status(b: &Battle, mon: Who, status: &str) -> Option<Id> {
    if status == "frz" && weather(b) == Some("sun") {
        return Some("sun");
    }
    if status == "slp" && b.all_active().iter().any(|w| b.mon(*w).has_vol("uproar")) {
        return Some("uproar"); // 053
    }
    let grounded = is_grounded(b.mon(mon), None);
    match terrain(b) {
        Some("misty") if grounded => Some("misty_terrain"),
        Some("electric") if grounded && status == "slp" => Some("electric_terrain"),
        _ => None,
    }
}

pub fn blocks_volatile(b: &Battle, mon: Who, name: &str) -> Option<Id> {
    let grounded = is_grounded(b.mon(mon), None);
    match terrain(b) {
        Some("misty") if grounded && name == "confusion" => Some("misty_terrain"),
        Some("electric") if grounded && name == "yawn" => Some("electric_terrain"),
        // Leaf Guard: no Yawn in sun (037)
        _ if name == "yawn" && b.mon(mon).ability == "leafguard" && weather_for(b, mon) == Some("sun") => Some("leafguard"),
        _ if name == "yawn" && b.mon(mon).ability == "insomnia" => Some("insomnia"), // 053
        _ => None,
    }
}

/// What stops a priority move aimed at a foe: Psychic Terrain, or Armor Tail on the target's side.
pub fn priority_block(b: &Battle, user: Who, target: Who, priority: i64, pranked: bool) -> Option<Id> {
    if target.0 == user.0 {
        return None;
    }
    if priority > 0 && terrain(b) == Some("psychic") && is_grounded(b.mon(target), None) {
        return Some("psychic_terrain");
    }
    // Armor Tail or Queenly Majesty on the target's side, counting Prankster's +1
    let guard = |w: &Who| matches!(b.mon(*w).ability, "armortail" | "queenlymajesty") && !breaks(b.mon(user), b.mon(*w));
    if priority > 0 || pranked {
        if let Some((_, w)) = b.alive_active(target.0).into_iter().find(|(_, w)| guard(w)) {
            return Some(b.mon(w).ability);
        }
    }
    None
}

pub fn blocks_priority(b: &Battle, user: Who, target: Who, priority: i64) -> bool {
    priority_block(b, user, target, priority, false).is_some()
}


/// The move as `user` would use it now: Electric whatever it was if `user` is electrified (053).
pub fn move_used(b: &Battle, user: Who, id: Id) -> Used {
    let mut mv = adjusted(b, user, id);
    if checked(id).effects.struggle {
        mv.kind = None; // Struggle has no type, whatever its data says (053)
        return mv;
    }
    if b.mon(user).has_vol("electrify") {
        mv.kind = data().type_index("Electric");
    }
    mv
}

fn adjusted(b: &Battle, user: Who, id: Id) -> Used {
    let m = checked(id);
    let mut mv = Used::plain(id, m);
    if let Some(c) = &m.effects.charge {
        mv.weak_in = &c.weak_in;
    }
    mv.ignore_stages = m.effects.ignore_stages;
    mv.weight_power = m.effects.weight_power;
    mv.stage_power = m.effects.stage_power;
    mv.knock_off = m.effects.knock_off;
    mv.freeze_dry = m.effects.freeze_dry;
    mv.atk_stat = m.effects.attack_stat;
    mv.def_stat = m.effects.defense_stat;
    mv.target_power = m.effects.target_power;
    if mv.weight_power || (mv.target_power.is_some() && mv.base_power == 0) {
        mv.base_power = 20; // a placeholder: the real power comes with the target (`against`)
    }
    mv.fixed = m.effects.fixed;
    mv.reaches = m.effects.reaches;
    if let Some((last, (n, d))) = m.effects.hits_back {
        let owed = b.mon(user).facts.answered(last).map_or(0, |(_, _, dealt)| (dealt * n / d).max(1));
        mv.fixed = Some(Fixed::Owed(owed)); // Counter and the like (053)
        mv.answers = Some(last);
    }
    mv.tracks = m.effects.keys.contains(&"tracks");
    mv.flying_press = m.effects.keys.contains(&"flying_press");
    mv.side_arm = m.effects.keys.contains(&"side_arm");
    mv.foul_play = m.effects.keys.contains(&"foul_play");
    if mv.fixed.is_some() || m.effects.keys.contains(&"beat_up") {
        mv.base_power = 1; // damaging, with the damage or power set later (037)
    }
    let actor = b.mon(user);
    if actor.ability == "liquidvoice" && mv.flag("sound") {
        mv.kind = data().type_index("Water");
    }
    mv.priority += priority_bonus(b, user, mv.kind, &m.effects);
    match m.effects.power {
        Some("user_hp") => mv.base_power = (mv.base_power * actor.hp / actor.max_hp).max(1),
        Some("facade") if actor.status.is_some_and(|s| s != "slp") => mv.bp_mod = 8192,
        Some("acrobatics") if actor.item.is_none() => mv.base_power *= 2,
        Some("last_respects") => mv.base_power = 50 + 50 * b.sides[user.0].team.iter().filter(|x| x.fainted()).count() as i64,
        Some("rage_fist") => mv.base_power = (50 + 50 * actor.times_attacked).min(350), // 037
        Some("misty_terrain") if terrain(b) == Some("misty") && is_grounded(actor, None) => mv.bp_mod = 6144, // Misty Explosion (051)
        Some("low_hp") => {
            // Flail, Reversal: in 48ths of the user's max HP (053)
            mv.base_power = match (actor.hp * 48 / actor.max_hp).max(1) {
                1 => 200,
                2..=4 => 150,
                5..=9 => 100,
                10..=16 => 80,
                17..=32 => 40,
                _ => 20,
            }
        }
        Some("dropped") if actor.facts.dropped => mv.bp_mod = 8192, // Lash Out
        Some("spit_up") => mv.base_power = 100 * stockpiled(actor),
        Some("fling") => mv.base_power = fling_power(actor),
        Some("round") if b.arena.round == Some(user) => mv.base_power *= 2,
        Some("rising_voltage") if terrain(b) == Some("electric") => mv.rising = true,
        _ => {}
    }
    if id == "curse" && !actor.has_type("ghost") {
        mv.target = "self";
    }
    if m.effects.failed_power && actor.failed_last_turn {
        mv.base_power *= 2; // Stomping Tantrum after a failed move (034)
    }
    if actor.ability == "analytic" && moves_last(b, user) {
        mv.analytic = true; // x1.3 power when nobody moves after it (037)
    }
    if m.effects.terrain_spread.is_some() && m.effects.terrain_spread == terrain(b) && is_grounded(b.mon(user), None) {
        mv.target = "allAdjacentFoes"; // Expanding Force: both foes, x1.5
        mv.bp_mod = 6144;
    }
    let kind = weather_for(b, user);
    if m.effects.weather_ball {
        if let Some(w) = kind {
            let name = match w {
                "sun" => "Fire",
                "rain" => "Water",
                "sand" => "Rock",
                _ => "Ice",
            };
            mv.kind = data().type_index(name);
            mv.base_power *= 2;
            return mv;
        }
    }
    if m.effects.keys.contains(&"terrain_pulse") && is_grounded(b.mon(user), None) {
        if let Some(t) = terrain(b) {
            let name = match t {
                "electric" => "Electric",
                "grassy" => "Grass",
                "misty" => "Fairy",
                _ => "Psychic",
            };
            mv.kind = data().type_index(name);
            mv.base_power *= 2;
            return mv;
        }
    }
    if m.effects.keys.contains(&"aura_wheel") && crate::forms::hangry(b.mon(user)) {
        mv.kind = data().type_index("Dark");
    }
    if m.effects.keys.contains(&"raging_bull") {
        let name = match b.mon(user).species {
            "tauros-paldea-combat-breed" => Some("Fighting"),
            "tauros-paldea-blaze-breed" => Some("Fire"),
            "tauros-paldea-aqua-breed" => Some("Water"),
            _ => None,
        };
        mv.kind = name.map_or(mv.kind, |n| data().type_index(n));
    }
    if let Some(name) = ate_type(b.mon(user).ability) {
        if mv.type_is("Normal") && mv.base_power != 0 {
            mv.kind = data().type_index(name);
            mv.ate = true;
        }
    }
    mv
}

/// Analytic: no other Pokémon on the field still has a move to use this turn.
pub fn moves_last(b: &Battle, user: Who) -> bool {
    if b.arena.pending.is_none() {
        return false; // outside a turn's actions
    }
    !b.all_active().into_iter().any(|w| {
        w != user && b.arena.choices.iter().any(|(c, _)| *c == w) && !b.arena.moved.contains(&b.mon(w).id)
    })
}

/// Has it a move it chose and hasn't used this turn?
pub fn yet_to_move(b: &Battle, who: Who) -> bool {
    b.arena.choices.iter().any(|(w, _)| *w == who) && !b.arena.moved.contains(&b.mon(who).id)
}

/// Does a move with this power rule hit `target` with twice its base power (053)?
fn doubled(b: &Battle, rule: Id, user: Who, target: Who) -> bool {
    let t = b.mon(target);
    match rule {
        "target_status" => t.status.is_some(),                      // Hex, Infernal Parade
        "target_hurt" => t.facts.hurt,                              // Assurance
        "hit_by_target" => b.mon(user).facts.hit_by(target),        // Avalanche
        // Payback: the target is out of moves this turn, and hasn't just come in
        "target_moved" => b.arena.pending.is_some() && b.on_field(target) && t.turns_out > 0 && !yet_to_move(b, target),
        _ => false,
    }
}

/// Priority a move has now beyond its own: Grassy Glide on Grassy Terrain, Gale Wings at full HP.
pub fn priority_bonus(b: &Battle, user: Who, kind: Option<usize>, effects: &Effects) -> i64 {
    let m = b.mon(user);
    if effects.terrain_priority.is_some() && effects.terrain_priority == terrain(b) && is_grounded(m, None) {
        return 1;
    }
    (m.ability == "galewings" && kind.is_some() && kind == data().type_index("Flying") && m.hp == m.max_hp) as i64
}

/// Low Kick's power from the target's weight.
pub fn weight_power(kg: f64) -> i64 {
    if kg >= 200.0 {
        120
    } else if kg >= 100.0 {
        100
    } else if kg >= 50.0 {
        80
    } else if kg >= 25.0 {
        60
    } else if kg >= 10.0 {
        40
    } else {
        20
    }
}

/// Shell Side Arm: a physical move that touches, if that would hurt `target` more by their stats and stages (053).
/// Some(true): physical; None: the same either way.
pub fn side_arm(user: &Mon, target: &Mon) -> Option<bool> {
    let hit = |a: usize, d: usize| {
        let (attack, defense) = (calc::stat_with_stage(user.stats[a + 1], user.stages[a]),
                                 calc::stat_with_stage(calc::defending_stat(target, d), target.stages[d]));
        22 * 90 * attack / defense / 50
    };
    let (physical, special) = (hit(ATK, DEF), hit(SPA, SPD));
    (physical != special).then_some(physical > special)
}

/// The move as it hits one target: Low Kick's power from its weight, Power Trip's from the user's raised stages, and
/// Knock Off's x1.5 against an item that can be lost.
/// `user`: the user as it strikes, in Blade Forme by then if it is an Aegislash.
pub fn against(b: &Battle, user_at: Who, target_at: Who, user: &Mon, mv: &Used) -> Used {
    let target = b.mon(target_at);
    if !mv.hit_hidden && crate::turns::hits_hidden(mv, target) {
        let mut m = mv.clone();
        m.hit_hidden = true;
        return against(b, user_at, target_at, user, &m);
    }
    if mv.side_arm {
        let mut m = mv.clone();
        if side_arm(user, target) == Some(true) {
            (m.category, m.touches) = ("Physical", true);
        }
        return m;
    }
    let weigh = |mon: &Mon| {
        // after Transform, that of the Pokémon it became (053)
        let looks = if let Some(Volatile::Name(name)) = mon.vol("transformed") { name } else { mon.species };
        data().species.get(looks).map_or(0.0, |s| s.weight)
    };
    let with_power = |power: i64| {
        let mut m = mv.clone();
        m.base_power = power;
        m
    };
    if mv.target_power == Some("weight_ratio") {
        let ratio = weigh(user) / weigh(target);
        return with_power(if ratio >= 5.0 { 120 } else if ratio >= 4.0 { 100 } else if ratio >= 3.0 { 80 } else if ratio >= 2.0 { 60 } else { 40 });
    }
    if let Some(rule @ ("target_hp" | "target_hp_100")) = mv.target_power {
        let most = if rule == "target_hp" { 120 } else { 100 }; // Crush Grip, Hard Press
        let part = target.hp * 4096 / target.max_hp;
        return with_power(((most * (100 * part) + 2047) / 4096 / 100).max(1));
    }
    if let Some(rule @ ("faster" | "slower")) = mv.target_power {
        // Electro Ball grows as its user outruns the target, Gyro Ball as the target outruns its user (053)
        let (mine, theirs) = (game::speed(b, user_at), game::speed(b, target_at));
        return with_power(match rule {
            "faster" if theirs == 0 => 40,
            "faster" => [40, 60, 80, 120, 150][(mine / theirs).min(4) as usize],
            _ if mine == 0 => 1,
            _ => (25 * theirs / mine + 1).min(150),
        });
    }
    if mv.target_power == Some("target_poisoned") {
        let mut m = mv.clone(); // Barb Barrage, Venoshock
        if matches!(target.status, Some("psn" | "tox")) {
            m.bp_mod = 8192;
        }
        return m;
    }
    if mv.target_power.is_some_and(|rule| doubled(b, rule, user_at, target_at)) {
        return with_power(mv.base_power * 2);
    }
    if mv.rising && is_grounded(target, None) {
        return with_power(mv.base_power * 2);
    }
    if mv.weight_power {
        let mut m = mv.clone();
        m.base_power = weight_power(weigh(target));
        return m;
    }
    if mv.stage_power {
        let mut m = mv.clone();
        m.base_power = 20 + 20 * user.stages.iter().map(|s| (*s).max(0)).sum::<i64>();
        return m;
    }
    if mv.knock_off && can_lose(target) {
        let mut m = mv.clone();
        m.bp_mod = 6144;
        return m;
    }
    mv.clone()
}

/// Is `item` the Mega Stone of `species` itself? It can't be taken from it, or given to it.
pub fn own_stone(species: Id, item: Id) -> bool {
    data().megas.get(item).is_some_and(|forms| forms.contains_key(species) || forms.values().any(|form| *form == species))
}

/// Can the holder's item be taken from it (Knock Off, Trick)?
pub fn can_lose(mon: &Mon) -> bool {
    mon.item.is_some_and(|item| !own_stone(mon.species, item))
}

pub fn can_get(mon: &Mon, item: Id) -> bool {
    !own_stone(mon.species, item)
}

/// The holder's item is gone (used or taken): Unburden starts.
pub fn left_empty(m: &mut Mon) {
    if m.ability == "unburden" && m.vol("unburden").is_none() {
        m.set_vol("unburden", Volatile::True);
    }
}

pub fn heal_amount(max_hp: i64, kind: Option<Id>) -> i64 {
    modify(max_hp, match kind {
        Some("sun") => 2732,
        None => 2048,
        _ => 1024,
    })
}

/// Living active Pokemon, fastest first.
pub fn by_speed(b: &Battle) -> Few<Who> {
    let mut mons: Few<(i64, Who)> = b.all_active().into_iter().map(|w| (game::speed(b, w), w)).collect();
    mons.sort_by_key(|(s, _)| -s);
    mons.into_iter().map(|(_, w)| w).collect()
}

pub fn weather_residual(b: &mut Battle) {
    let Some((kind, turns)) = b.arena.weather else { return };
    let left = turns - 1;
    if left <= 0 {
        b.arena.weather = None;
        b.log("field", [("effect", V::S("weather")), ("which", V::S(kind)), ("end", V::B(true)), ("cause", V::S("expired"))]);
        return;
    }
    b.arena.weather = Some((kind, left));
    if weather(b).is_none() {
        return; // Cloud Nine: it does nothing to anyone (053)
    }
    for who in by_speed(b) {
        let m = b.mon(who);
        let (ability, max) = (m.ability, m.max_hp);
        let sand_safe = ["rock", "ground", "steel"].iter().any(|t| m.has_type(t))
            || ["overcoat", "magicguard", "sandveil", "sandrush", "sandforce"].contains(&ability)
            || matches!(hidden(m), Some("under" | "water"));
        if kind == "sun" && ability == "solarpower" {
            b.take(who, (max / 8).max(1), Some("solarpower"));
        } else if kind == "sand" && !sand_safe {
            b.take(who, (max / 16).max(1), Some(kind));
        } else if (kind == "rain" && ability == "raindish") || (kind == "snow" && ability == "icebody") {
            b.heal(who, (max / 16).max(1), Some(ability));
        }
    }
}

pub fn terrain_heal(b: &mut Battle) {
    if terrain(b) != Some("grassy") {
        return;
    }
    for who in by_speed(b) {
        if is_grounded(b.mon(who), None) {
            let amount = (b.mon(who).max_hp / 16).max(1);
            b.heal(who, amount, Some("grassy"));
        }
    }
}

pub fn terrain_tick(b: &mut Battle) {
    let Some((kind, turns)) = b.arena.terrain else { return };
    let left = turns - 1;
    if left <= 0 {
        end_terrain(b, "expired");
    } else {
        b.arena.terrain = Some((kind, left));
    }
}

// ---- failures, status and volatiles ----

pub fn fail(b: &mut Battle, who: Who, move_id: Option<Id>, reason: Id) {
    if reason != "substitute" {
        b.fails += 1; // a status move into a Substitute isn't a failure (034)
    }
    b.log_mon("fail", who, [("move", V::opt(move_id)), ("reason", V::S(reason))]);
}

pub fn immune(b: &mut Battle, who: Who, move_id: Option<Id>, ability: Option<Id>) {
    let mut data = vec![("move", V::opt(move_id))];
    if let Some(a) = ability {
        data.push(("ability", V::S(a)));
    }
    b.log_mon("immune", who, data);
}

fn safeguarded(b: &Battle, user: Option<Who>, target: Who) -> bool {
    user.is_some_and(|u| u != target && b.sides[target.0].condition("safeguard") != 0 && b.mon(u).ability != "infiltrator")
}

pub fn try_set_status(b: &mut Battle, target: Who, status: Id, user: Option<Who>, move_id: Option<Id>, announce: bool) -> bool {
    if b.mon(target).fainted() {
        return false;
    }
    if b.mon(target).status.is_some() {
        if announce {
            fail(b, target, move_id, "already_status");
        }
        return false;
    }
    let immune_to: &[&str] = match b.mon(target).ability {
        "thermalexchange" | "waterveil" => &["brn"],
        "immunity" => &["psn", "tox"],
        "magmaarmor" => &["frz"],
        "limber" => &["par"],
        "insomnia" => &["slp"],
        _ => &[],
    };
    let leaf_guard = b.mon(target).ability == "leafguard" && weather_for(b, target) == Some("sun"); // 037
    if immune_to.contains(&status) || leaf_guard {
        if announce {
            let ability = b.mon(target).ability;
            immune(b, target, move_id, Some(ability));
        }
        return false;
    }
    if safeguarded(b, user, target) {
        if announce {
            fail(b, target, move_id, "safeguard");
        }
        return false;
    }
    if user.is_some_and(|u| u != target) && veiled(b, target) {
        if announce {
            fail(b, target, move_id, "flower_veil");
        }
        return false;
    }
    if let Some(reason) = blocks_status(b, target, status) {
        if announce {
            fail(b, target, move_id, reason);
        }
        return false;
    }
    let immune_types: &[&str] = match status {
        "brn" => &["fire"],
        "psn" | "tox" => &["poison", "steel"],
        "par" => &["electric"],
        "frz" => &["ice"],
        _ => &[],
    };
    if immune_types.iter().any(|t| b.mon(target).has_type(t)) {
        if announce {
            immune(b, target, move_id, None);
        }
        return false;
    }
    let mut turns = 0;
    if status == "slp" {
        turns = if b.chance(100.0 / 3.0, "sleep_turns") { 2 } else { 3 };
    }
    b.set_status(target, status, turns);
    // Synchronize (037): a burn, paralysis or poison another Pokémon gave it, that Pokémon gets too
    if let Some(source) = user {
        if b.mon(target).ability == "synchronize" && source != target && ["brn", "par", "psn", "tox"].contains(&status)
            && !matches!(move_id, Some("synchronize" | "toxicspikes"))
        {
            b.log_mon("ability", target, [("ability", V::S("synchronize"))]);
            try_set_status(b, source, status, Some(target), Some("synchronize"), false);
        }
    }
    true
}

/// Sleep, freeze and full paralysis can stop a move. Returns why, if they do.
fn checked_sleep_use(id: Id) -> bool {
    data().moves.get(id).is_some_and(|m| m.effects.sleep_use) // Sleep Talk, Snore (053)
}

pub fn status_before_move(b: &mut Battle, who: Who, mv: &Used) -> Option<Id> {
    match b.mon(who).status {
        Some("slp") => {
            b.mon_mut(who).status_turns -= 1;
            if b.mon(who).status_turns <= 0 {
                b.cure_status(who);
                return None;
            }
            if checked_sleep_use(mv.id) { None } else { Some("asleep") }
        }
        Some("frz") => {
            if mv.flag("defrost") {
                b.cure_status(who); // a move that thaws its own user: no roll, no count
                return None;
            }
            b.mon_mut(who).status_turns += 1;
            if b.mon(who).status_turns >= 3 || b.chance(25.0, "thaw") {
                b.cure_status(who);
                return None;
            }
            Some("frozen")
        }
        Some("par") => b.chance(12.5, "fullpara").then_some("paralyzed"),
        _ => None,
    }
}

pub fn residual_damage(mon: &mut Mon) -> i64 {
    let tox = mon.status == Some("tox");
    if mon.ability == "magicguard" {
        if tox {
            mon.status_turns = (mon.status_turns + 1).min(15);
        }
        return 0;
    }
    match mon.status {
        Some("brn") => (mon.max_hp / 16).max(1),
        Some("psn") => (mon.max_hp / 8).max(1),
        Some("tox") => {
            mon.status_turns = (mon.status_turns + 1).min(15);
            (mon.max_hp / 16).max(1) * mon.status_turns
        }
        _ => 0,
    }
}

/// Flower Veil: a Grass type on the side of a holder (itself included).
pub fn veiled(b: &Battle, who: Who) -> bool {
    b.mon(who).has_type("grass") && b.alive_active(who.0).into_iter().any(|(_, w)| b.mon(w).ability == "flowerveil")
}

pub fn tick_yawn(b: &mut Battle, who: Who) {
    let Some(left) = b.mon(who).vol("yawn").map(Volatile::int) else { return };
    if left - 1 <= 0 {
        b.mon_mut(who).pop_vol("yawn");
        try_set_status(b, who, "slp", None, None, false);
    } else {
        b.mon_mut(who).set_vol("yawn", Volatile::Int(left - 1));
    }
}

fn already(name: &str) -> Id {
    intern(&format!("already_{name}"))
}

pub fn apply_volatile(b: &mut Battle, target: Who, name: Id, user: Who, move_id: Id, announce: bool) -> bool {
    if b.mon(target).fainted() {
        return false;
    }
    let refuse = |b: &mut Battle, reason: Id| {
        if announce {
            fail(b, target, Some(move_id), reason);
        }
        false
    };
    if b.mon(target).has_vol(name) {
        return refuse(b, already(name));
    }
    if name == "confusion" && safeguarded(b, Some(user), target) {
        return refuse(b, "safeguard");
    }
    if let Some(reason) = blocks_volatile(b, target, name) {
        return refuse(b, reason);
    }
    match name {
        "confusion" => {
            let n = b.randint(2, 5, "confusion_turns");
            b.add_volatile(target, name, Volatile::Int(n));
        }
        "taunt" => b.add_volatile(target, name, Volatile::Int(3)),
        "torment" | "aquaring" | "ingrain" => b.add_volatile(target, name, Volatile::True), // 053
        "magnetrise" => b.add_volatile(target, name, Volatile::Int(5)),
        "encore" | "disable" => {
            let Some(last) = b.mon(target).last_move else {
                fail(b, target, Some(move_id), "no_last_move");
                return false;
            };
            if last == "struggle" || (name == "encore" && has_flag(last, "failencore")) {
                fail(b, target, Some(move_id), if name == "encore" { "cannot_encore" } else { "cannot_disable" }); // 053
                return false;
            }
            let turns = if name == "encore" { 3 } else { DISABLE_TURNS };
            b.add_volatile(target, name, Volatile::Timed { mv: last, turns });
        }
        "leechseed" => {
            if b.mon(target).has_type("grass") {
                immune(b, target, Some(move_id), None);
                return false;
            }
            let slot = b.slot_of(user).unwrap_or(0);
            b.add_volatile(target, name, Volatile::Seed { side: user.0, slot });
        }
        _ => {}
    }
    true
}

pub fn trap(b: &mut Battle, target: Who, user: Who, move_id: Id, turns: Option<(i64, i64)>, dmg: bool) {
    if b.mon(target).fainted() || b.mon(target).has_vol("trapped") {
        return;
    }
    if b.mon(target).has_type("ghost") {
        if !dmg {
            immune(b, target, Some(move_id), None);
        }
        return;
    }
    let n = turns.map(|(lo, hi)| b.randint(lo, hi, "trap_turns"));
    let by = b.mon(user).id;
    let band = b.mon(user).using() == Some("bindingband");
    b.add_volatile(target, "trapped", Volatile::Trap { by, turns: n, dmg, band });
}

/// Spite, Eerie Spell: up to `n` PP off the last move `who` used. Returns what was lost (053).
pub fn spite(b: &mut Battle, who: Who, id: Id, n: i64) -> i64 {
    let m = b.mon_mut(who);
    let Some((last, i)) = m.last_move.and_then(|last| Some((last, m.moves.iter().position(|x| *x == last)?))) else { return 0 };
    let lost = n.min(m.pp[i]);
    if lost != 0 {
        m.pp[i] -= lost;
        let left = m.pp[i];
        b.log_mon("pp", who, [("move", V::S(id)), ("of", V::S(last)), ("lost", V::I(lost)), ("left", V::I(left))]);
    }
    lost
}

fn has_flag(move_id: &str, flag: &str) -> bool {
    data().moves.get(move_id).is_some_and(|m| m.flags.iter().any(|f| *f == flag))
}

/// Disable, Gravity, Taunt, confusion and infatuation can stop a move.
pub fn volatile_before_move(b: &mut Battle, who: Who, move_id: Id, status_move: bool) -> Option<Id> {
    if let Some(Volatile::Timed { mv, .. }) = b.mon(who).vol("disable") {
        if *mv == move_id {
            return Some("disabled");
        }
    }
    if b.mon(who).has_vol("gravity") && has_flag(move_id, "gravity") {
        return Some("gravity");
    }
    if b.mon(who).has_vol("taunt") && status_move {
        return Some("taunted");
    }
    if b.mon(who).has_vol("throatchop") && has_flag(move_id, "sound") {
        return Some("throat_chop");
    }
    if b.mon(who).has_vol("healblock") && has_flag(move_id, "heal") {
        return Some("heal_block");
    }
    if let Some(left) = b.mon(who).vol("confusion").map(Volatile::int) {
        b.mon_mut(who).set_vol("confusion", Volatile::Int(left - 1));
        if left - 1 <= 0 {
            b.remove_volatile(who, "confusion");
        } else if b.chance(100.0 / 3.0, "confusion_hit") {
            let roll = b.randint(85, 100, "damage_roll");
            if crate::forms::disguised(b.mon(who)) {
                // a Disguise takes this hit too (042)
                crate::forms::bust(b, who);
                let cost = crate::forms::bust_cost(b.mon(who));
                b.take(who, cost, Some("disguise"));
                return Some("confused");
            }
            let m = b.mon(who);
            let dmg = calc::damage(m, m, &Used::self_hit(), &Hit { roll, ..Hit::default() });
            b.take(who, dmg, Some("confusion"));
            return Some("confused");
        }
    }
    if in_love(b, who).is_some_and(|stays| stays) && b.chance(50.0, "attract") {
        return Some("in_love");
    }
    None
}

/// Infatuated, and is its cause still on the field (053)?
fn in_love(b: &Battle, who: Who) -> Option<bool> {
    match b.mon(who).vol("attract") {
        Some(Volatile::Trap { by, .. }) => Some(trapper_present(b, by)),
        _ => None,
    }
}

/// After every action (053): infatuation ends once its cause has gone, and Insomnia wakes its holder.
fn volatiles_update(b: &mut Battle) {
    for who in b.all_active() {
        if in_love(b, who) == Some(false) {
            b.remove_volatile(who, "attract");
        }
        if b.mon(who).ability == "insomnia" && b.mon(who).status == Some("slp") {
            b.cure_status(who);
        }
    }
}

/// End of turn: Aqua Ring and Ingrain each give 1/16 of max HP, more with a Big Root (053).
pub fn soak_up(b: &mut Battle, who: Who) {
    for name in ["aquaring", "ingrain"] {
        let m = b.mon(who);
        if m.has_vol(name) && !m.fainted() {
            let amount = (m.max_hp / 16).max(1);
            let amount = if m.using() == Some("bigroot") { modify(amount, 5324) } else { amount };
            b.heal(who, amount, Some(name));
        }
    }
}

pub fn forced_move(mon: &Mon, move_id: Id) -> Id {
    match mon.vol("encore") {
        Some(Volatile::Timed { mv, .. }) if move_id != "struggle" => mv,
        _ => move_id,
    }
}

pub fn choice_allows(mon: &Mon, move_id: &str) -> bool {
    match mon.vol("choicelock") {
        Some(Volatile::Name(lock)) => !(mon.using().is_some_and(|i| CHOICE_ITEMS.contains(&i)) && move_id != *lock),
        _ => true,
    }
}

/// Last Resort: has it used every other move it knows since it came in, and does it know another (053)?
pub fn others_used(mon: &Mon) -> bool {
    let used = mon.vol("used").map_or(0, Volatile::int);
    let mut rest = (0..mon.moves.len()).filter(|i| mon.moves[*i] != "lastresort").peekable();
    rest.peek().is_some() && rest.all(|i| used >> i & 1 == 1)
}

/// It knows this move and has no PP left for it.
pub fn out_of_pp(mon: &Mon, move_id: &str) -> bool {
    mon.moves.iter().position(|m| *m == move_id).is_some_and(|i| mon.pp[i] <= 0)
}

pub fn can_choose(mon: &Mon, move_id: Id, status_move: bool) -> bool {
    if out_of_pp(mon, move_id) {
        return false; // 053
    }
    if let Some(Volatile::Timed { mv, .. }) = mon.vol("encore") {
        if *mv != move_id {
            return false;
        }
    }
    if let Some(Volatile::Timed { mv, .. }) = mon.vol("disable") {
        if *mv == move_id {
            return false;
        }
    }
    if mon.has_vol("throatchop") && has_flag(move_id, "sound") || mon.has_vol("healblock") && has_flag(move_id, "heal") {
        return false;
    }
    if mon.has_vol("gravity") && has_flag(move_id, "gravity") || mon.has_vol("torment") && mon.last_move == Some(move_id) {
        return false; // 053
    }
    if move_id == "stuffcheeks" && !has_berry(mon) {
        return false;
    }
    if move_id == "lastresort" && !others_used(mon) {
        return false; // 053
    }
    if mon.last_move == Some(move_id) && checked(move_id).effects.keys.contains(&"not_twice") {
        return false; // Gigaton Hammer (051)
    }
    !(status_move && (mon.has_vol("taunt") || mon.using() == Some("assaultvest")))
}

pub fn is_trapped(b: &Battle, who: Who) -> bool {
    let m = b.mon(who);
    if held(m) {
        return true; // not even a Ghost or Shed Shell gets out of Commander (036)
    }
    if m.has_type("ghost") || m.using() == Some("shedshell") {
        return false;
    }
    b.arena.rooms[FAIRY_LOCK] != 0 || ["trapped", "octolock", "noretreat", "ingrain"].iter().any(|v| m.has_vol(v)) || (m.ability != "shadowtag" && b.foes(who.0).iter().any(|f| b.mon(*f).ability == "shadowtag"))
}

fn trapper_present(b: &Battle, by: &str) -> bool {
    b.all_active().iter().any(|w| b.mon(*w).id == by)
}

/// Octolock: Defense and Sp. Def drop each turn. Syrup Bomb: Speed drops, three times. Both end when their user leaves (053).
fn wears_down(b: &mut Battle, who: Who) {
    for (name, stats) in [("octolock", &[DEF, SPD][..]), ("syrupbomb", &[SPE][..])] {
        let Some(Volatile::Trap { by, turns, dmg, band }) = b.mon(who).vol(name).cloned() else { continue };
        if b.mon(who).fainted() {
            continue;
        }
        let Some(user) = b.all_active().into_iter().find(|w| b.mon(*w).id == by) else {
            b.remove_volatile(who, name);
            continue;
        };
        for stat in stats {
            change_stat(b, who, *stat, -1, Some(user), Cause::Foe);
        }
        if let Some(left) = turns.map(|n| n - 1) {
            b.mon_mut(who).set_vol(name, Volatile::Trap { by, turns: Some(left), dmg, band });
            if left <= 0 {
                b.remove_volatile(who, name);
            }
        }
    }
}

/// End of turn: Leech Seed, a Curse, trapping damage, then the Taunt, Encore and Disable timers.
pub fn volatile_residual(b: &mut Battle, who: Who) {
    if let Some(Volatile::Seed { side, slot }) = b.mon(who).vol("leechseed").cloned() {
        if !b.mon(who).fainted() {
            let amount = (b.mon(who).max_hp / 8).max(1);
            let dealt = b.take(who, amount, Some("leechseed"));
            if let Some(seeder) = b.at(side, slot) {
                if !b.mon(seeder).fainted() {
                    let gain = if b.mon(seeder).using() == Some("bigroot") { dealt * 5324 / 4096 } else { dealt };
                    b.heal(seeder, gain, Some("leechseed"));
                }
            }
        }
    }
    if b.mon(who).has_vol("curse") && !b.mon(who).fainted() && b.mon(who).ability != "magicguard" {
        let amount = (b.mon(who).max_hp / 4).max(1);
        b.take(who, amount, Some("curse"));
    }
    if let Some(Volatile::Trap { by, turns, dmg, band }) = b.mon(who).vol("trapped").cloned() {
        if !b.mon(who).fainted() {
            if !trapper_present(b, by) {
                b.remove_volatile(who, "trapped");
            } else {
                if dmg {
                    let amount = (b.mon(who).max_hp / if band { 6 } else { 8 }).max(1);
                    b.take(who, amount, Some("trapped"));
                }
                if let Some(left) = turns {
                    if !b.mon(who).fainted() {
                        b.mon_mut(who).set_vol("trapped", Volatile::Trap { by, turns: Some(left - 1), dmg, band });
                        if left - 1 <= 0 {
                            b.remove_volatile(who, "trapped");
                        }
                    }
                }
            }
        }
    }
    if b.mon(who).has_vol("saltcure") && !b.mon(who).fainted() && b.mon(who).ability != "magicguard" {
        let m = b.mon(who);
        let amount = (m.max_hp / if m.has_type("water") || m.has_type("steel") { 8 } else { 16 }).max(1);
        b.take(who, amount, Some("saltcure")); // Champions' numbers (051)
    }
    wears_down(b, who);
    crate::turns::tick(b, who);
    if matches!(b.mon(who).vol("encore"), Some(Volatile::Timed { mv, .. }) if out_of_pp(b.mon(who), mv)) && !b.mon(who).fainted() {
        b.remove_volatile(who, "encore"); // nothing left of the move it was held to (053)
    }
    for name in ["taunt", "encore", "disable", "throatchop", "healblock", "magnetrise", "lockon"] {
        if b.mon(who).fainted() {
            continue;
        }
        let done = match b.mon_mut(who).vol_mut(name) {
            Some(Volatile::Timed { turns, .. } | Volatile::Trap { turns: Some(turns), .. }) => {
                *turns -= 1;
                *turns <= 0
            }
            Some(Volatile::Int(n)) => {
                *n -= 1;
                *n <= 0
            }
            _ => continue,
        };
        if done {
            b.remove_volatile(who, name);
        }
    }
}

// ---- side conditions ----

pub const SIDE_CONDITIONS: [&str; 5] = ["reflect", "lightscreen", "auroraveil", "safeguard", "tailwind"];
pub const SCREENS: [&str; 3] = ["reflect", "lightscreen", "auroraveil"];

pub fn active_screens(b: &Battle, side: usize) -> Few<Id> {
    SCREENS.iter().copied().filter(|n| b.sides[side].condition(n) != 0).collect()
}

pub fn side_event(b: &mut Battle, name: Id, side: usize, rest: Vec<(Id, V)>) {
    let mut data = vec![("effect", V::S("side")), ("which", V::S(name)), ("side", V::I(side as i64))];
    data.extend(rest);
    b.log("field", data);
}

/// Put `name` on `side`. Returns why it failed, or none.
pub fn set_condition(b: &mut Battle, side: usize, name: Id, setter: Who, cause: Id) -> Option<Id> {
    if b.sides[side].condition(name) != 0 {
        return Some("already_up");
    }
    if name == "auroraveil" && weather(b) != Some("snow") {
        return Some("no_snow");
    }
    let n = if SCREENS.contains(&name) && b.mon(setter).using() == Some("lightclay") {
        8
    } else if name == "tailwind" {
        4
    } else {
        5
    };
    b.sides[side].set_condition(name, n);
    let mon = V::S(b.mon(setter).id);
    side_event(b, name, side, vec![("start", V::B(true)), ("turns", V::I(n)), ("mon", mon), ("cause", V::S(cause))]);
    None
}

/// Returns true if it was there.
pub fn remove_condition(b: &mut Battle, side: usize, name: Id, cause: Id) -> bool {
    let there = b.sides[side].pop_condition(name).is_some();
    if there {
        side_event(b, name, side, vec![("end", V::B(true)), ("cause", V::S(cause))]);
    }
    there
}

pub fn side_guard_ends(b: &mut Battle, side: usize, name: Id, cause: Id) {
    if b.sides[side].pop_condition(name).is_some_and(|v| v != 0) {
        side_event(b, name, side, vec![("end", V::B(true)), ("cause", V::S(cause))]);
    }
}

pub fn tick_conditions(b: &mut Battle) {
    for side in 0..2 {
        for name in SIDE_CONDITIONS {
            let left = b.sides[side].condition(name);
            if left == 0 {
                continue;
            }
            if left - 1 > 0 {
                b.sides[side].set_condition(name, left - 1);
            } else {
                remove_condition(b, side, name, "expired");
            }
        }
    }
}

// ---- entry hazards (038) ----

/// The hazards, in the order they act on entry (Showdown: the order they were set).
pub const HAZARDS: [&str; 4] = ["stealthrock", "spikes", "toxicspikes", "stickyweb"];

fn max_layers(name: Id) -> i64 {
    match name {
        "spikes" => 3,
        "toxicspikes" => 2,
        _ => 1,
    }
}

/// One more layer of `name` on `side`; Some("max_layers") when it can't take another.
pub fn lay_hazard(b: &mut Battle, side: usize, name: Id, mon: Who, cause: Id) -> Option<Id> {
    let layers = b.sides[side].condition(name);
    if layers >= max_layers(name) {
        return Some("max_layers");
    }
    b.sides[side].set_condition(name, layers + 1);
    let mon = V::S(b.mon(mon).id);
    side_event(b, name, side, vec![("start", V::B(true)), ("layers", V::I(layers + 1)), ("mon", mon), ("cause", V::S(cause))]);
    None
}

/// Every hazard off `side` (Mortal Spin, Rapid Spin, Defog, Tidy Up). Returns true if there was one.
pub fn clear_hazards(b: &mut Battle, side: usize, cause: Id, mon: Who) -> bool {
    let mut found = false;
    for name in HAZARDS {
        if b.sides[side].pop_condition(name).is_some_and(|v| v != 0) {
            let id = V::S(b.mon(mon).id);
            side_event(b, name, side, vec![("end", V::B(true)), ("cause", V::S(cause)), ("mon", id)]);
            found = true;
        }
    }
    found
}

/// Healing Wish (051): `who` leaves a wish at its place. The condition's number is the places it waits at, as bits.
pub fn leave_wish(b: &mut Battle, who: Who) {
    let Some(slot) = b.slot_of(who) else { return };
    let waiting = b.sides[who.0].condition("healingwish");
    b.sides[who.0].set_condition("healingwish", waiting | 1 << slot);
    let id = V::S(b.mon(who).id);
    side_event(b, "healingwish", who.0, vec![("start", V::B(true)), ("mon", id), ("cause", V::S("healingwish"))]);
}

/// `who` now stands at its place, by coming in or by Ally Switch: a wish waiting there heals it if it is hurt or has a status.
pub fn wish_arrives(b: &mut Battle, who: Who) {
    let waiting = b.sides[who.0].condition("healingwish");
    let Some(slot) = b.slot_of(who).filter(|_| waiting != 0) else { return };
    let here = 1 << slot;
    let m = b.mon(who);
    if waiting & here == 0 || m.fainted() || (m.hp == m.max_hp && m.status.is_none()) {
        return;
    }
    let (full, hurt_by) = (m.max_hp, m.status);
    b.heal(who, full, Some("healingwish"));
    if hurt_by.is_some() {
        b.cure_status(who);
    }
    if waiting == here {
        b.sides[who.0].pop_condition("healingwish");
    } else {
        b.sides[who.0].set_condition("healingwish", waiting - here);
    }
    let id = V::S(b.mon(who).id);
    side_event(b, "healingwish", who.0, vec![("end", V::B(true)), ("mon", id), ("cause", V::S("healingwish"))]);
}

/// Wish (053), one for each place: ten times the HP it gives, plus the ends of turn still to come.
pub const WISHES: [&str; 2] = ["wish0", "wish1"];

/// `who` makes a wish at its place. Returns false if one is already waiting there.
pub fn make_wish(b: &mut Battle, who: Who) -> bool {
    let Some(name) = b.slot_of(who).map(|slot| WISHES[slot]) else { return false };
    if b.sides[who.0].condition(name) != 0 {
        return false;
    }
    b.sides[who.0].set_condition(name, (b.mon(who).max_hp / 2).max(1) * 10 + 2);
    let id = V::S(b.mon(who).id);
    side_event(b, name, who.0, vec![("start", V::B(true)), ("mon", id), ("cause", V::S("wish"))]);
    true
}

/// End of the turn, after the weather: whoever stands at its place gets it.
pub fn wishes_come_true(b: &mut Battle) {
    for side in 0..2 {
        for (slot, name) in WISHES.into_iter().enumerate() {
            let held = b.sides[side].condition(name);
            if held == 0 {
                continue;
            }
            if held % 10 > 1 {
                b.sides[side].set_condition(name, held - 1);
                continue;
            }
            b.sides[side].pop_condition(name);
            let here = b.at(side, slot);
            let mut data = vec![("end", V::B(true)), ("cause", V::S("wish"))];
            data.extend(here.map(|who| ("mon", V::S(b.mon(who).id))));
            side_event(b, name, side, data);
            if let Some(who) = here.filter(|w| !b.mon(*w).fainted()) {
                b.heal(who, held / 10, Some("wish"));
            }
        }
    }
}

/// Damp (051): anyone on the field with it, an ally or the user itself too, stops Explosion and its like.
pub fn damped(b: &Battle, user: Who) -> bool {
    b.all_active().into_iter().any(|w| b.mon(w).ability == "damp" && !breaks(b.mon(user), b.mon(w)))
}

/// The hazards on `who`'s side act on it as it comes in, before its ability.
pub fn hazards_on_entry(b: &mut Battle, who: Who) {
    for name in HAZARDS {
        let layers = b.sides[who.0].condition(name);
        if layers == 0 || b.mon(who).fainted() {
            continue;
        }
        let max_hp = b.mon(who).max_hp;
        if name == "stealthrock" {
            if b.mon(who).ability != "magicguard" {
                let rock = data().type_index("rock").expect("the Rock type");
                let mult = effectiveness(rock, &b.mon(who).types, &[]);
                b.take(who, (((max_hp as f64 * mult) as i64) / 8).max(1), Some("stealthrock"));
            }
        } else if !is_grounded(b.mon(who), None) {
            continue;
        } else if name == "spikes" {
            if b.mon(who).ability != "magicguard" {
                let parts = [0, 3, 4, 6][layers.min(3) as usize];
                b.take(who, (parts * max_hp / 24).max(1), Some("spikes"));
            }
        } else if name == "stickyweb" {
            let foe = b.at(1 - who.0, 0);
            change_stat(b, who, SPE, -1, foe, Cause::StickyWeb); // 053
        } else if b.mon(who).has_type("poison") {
            b.sides[who.0].pop_condition(name);
            let id = V::S(b.mon(who).id);
            side_event(b, name, who.0, vec![("end", V::B(true)), ("cause", V::S("absorbed")), ("mon", id)]);
        } else if !b.mon(who).has_type("steel") {
            let foe = b.at(1 - who.0, 0);              // Showdown names the foe's first slot as the source
            let status = if layers >= 2 { "tox" } else { "psn" };
            try_set_status(b, who, status, foe, Some("toxicspikes"), false);
        }
    }
}

// ---- stat changes ----

#[derive(Clone, Copy, PartialEq)]
pub enum Cause {
    Own,
    Foe,
    Intimidate,
    MirrorArmor,
    Commander,
    StickyWeb,
}

impl Cause {
    fn name(self) -> Id {
        match self {
            Cause::Own => "self",
            Cause::Foe => "foe",
            Cause::Intimidate => "intimidate",
            Cause::MirrorArmor => "mirrorarmor",
            Cause::Commander => "commander",
            Cause::StickyWeb => "stickyweb",
        }
    }
}

pub struct StatChange {
    pub mon: Who,
    pub stat: usize,
    pub n: i64,
    pub cause: Cause,
    pub source: Option<Who>,
    pub blocked: bool,
    /// Mirror Armor: the drop goes to this Pokémon instead
    pub bounce_to: Option<Who>,
}

/// Apply a stage change through the abilities that block or flip it. Returns the change applied.
pub fn change_stat(b: &mut Battle, mon: Who, stat: usize, n: i64, source: Option<Who>, cause: Cause) -> i64 {
    let n = match b.mon(mon).ability {
        "contrary" => -n,
        "simple" => 2 * n, // 053
        _ => n,
    };
    let original = n;
    let mut ctx = StatChange { mon, stat, n, cause, source, blocked: false, bounce_to: None };
    let by = match source {
        Some(s) if matches!(cause, Cause::Intimidate | Cause::MirrorArmor | Cause::StickyWeb) => Some(b.mon(s).id),
        _ => None,
    };
    let ignored = cause != Cause::StickyWeb && source.is_some_and(|s| breaks(b.mon(s), b.mon(mon)));
    if !ignored {
        effects::on_try_boost(b, &mut ctx);
    }
    let extra = |mut data: Vec<(Id, V)>| {
        if let Some(by) = by {
            data.push(("by", V::S(by)));
        }
        data
    };
    if cause != Cause::Own && ctx.n < 0 && !ignored && veiled(b, mon) {
        ctx.blocked = true;
    }
    if ctx.blocked || ctx.n == 0 {
        let ability = b.mon(mon).ability;
        let data = extra(vec![("stat", V::S(crate::data::STAGE_NAMES[stat])), ("cause", V::S(cause.name())), ("ability", V::S(ability))]);
        b.log_mon("blocked", mon, data);
        if let Some(to) = ctx.bounce_to {
            if !b.mon(to).fainted() {
                // a fainted source: the drop just doesn't happen
                change_stat(b, to, stat, original, Some(mon), Cause::MirrorArmor);
            }
        }
        if cause == Cause::Intimidate {
            adrenaline(b, mon); // even a blocked Intimidate sets it off
        }
        return 0;
    }
    let change = b.boost(mon, stat, ctx.n, extra(vec![("cause", V::S(cause.name()))]));
    let ability = b.mon(mon).ability;
    let punish = match ability {
        "defiant" => Some((ATK, 2)),
        "competitive" => Some((SPA, 2)),
        _ => None,
    };
    if let Some((stat, n)) = punish {
        if change < 0 && cause != Cause::Own {
            b.boost(mon, stat, n, vec![("cause", V::S(ability))]);
        }
    }
    if cause == Cause::Intimidate && change != 0 {
        adrenaline(b, mon);
    }
    change
}

/// Adrenaline Orb: used up for +1 Speed when its holder is Intimidated.
fn adrenaline(b: &mut Battle, mon: Who) {
    let m = b.mon(mon);
    if m.using() == Some("adrenalineorb") && !m.fainted() && m.stages[SPE] < 6 {
        consume(b, mon, "orb", None);
        change_stat(b, mon, SPE, 1, Some(mon), Cause::Own);
    }
}

// ---- held items ----

/// The items this engine models, besides the type boosts and resist berries the calc knows.
pub const ITEMS: [&str; 49] = [
    "muscleband", "wiseglasses", "lifeorb", "expertbelt", "lightball", "choicescarf", "leftovers", "shellbell",
    "rockyhelmet", "focussash", "focusband", "kingsrock", "scopelens", "widelens", "zoomlens", "brightpowder",
    "bigroot", "bindingband", "shedshell", "ironball", "airballoon", "ejectbutton", "redcard", "mentalherb",
    "whiteherb", "sitrusberry", "oranberry", "lumberry", "persimberry", "leppaberry", "cheriberry", "chestoberry",
    "pechaberry", "rawstberry", "aspearberry", "electricseed", "grassyseed", "mistyseed", "psychicseed", "heatrock",
    "damprock", "choiceband", "choicespecs", "assaultvest", "toxicorb", "flameorb", "weaknesspolicy", "adrenalineorb",
    "mirrorherb",
];
/// Each locks its holder into one move.
pub const CHOICE_ITEMS: [&str; 3] = ["choiceband", "choicespecs", "choicescarf"];
pub const MORE_ITEMS: [&str; 4] = ["smoothrock", "icyrock", "terrainextender", "lightclay"];

pub fn models_item(item: &str) -> bool {
    ITEMS.contains(&item) || MORE_ITEMS.contains(&item) || calc::is_type_item(item)
}

/// The holder uses its item up.
pub fn consume(b: &mut Battle, who: Who, cause: Id, extra: Option<(Id, V)>) {
    let item = b.mon_mut(who).item.take();
    let mut data = vec![("item", V::opt(item)), ("cause", V::S(cause))];
    data.extend(extra);
    b.log_mon("item", who, data);
    left_empty(b.mon_mut(who));
    if let Some(item) = item.filter(|_| cause != "popped") {
        remember(b.mon_mut(who), item);
    }
    if item.is_some_and(|i| i.ends_with("berry")) {
        ate(b.mon_mut(who));
    }
}

/// What Recycle brings back (053). Noted only for a Pokemon that knows it.
pub fn remember(m: &mut Mon, item: Id) {
    if m.moves.contains(&"recycle") {
        m.set_vol("lastitem", Volatile::Name(item));
    }
}

/// Belch works from now on, for the rest of the game (053). Noted only for a Pokemon that knows it.
pub fn ate(m: &mut Mon) {
    if m.moves.contains(&"belch") {
        m.set_vol("ateberry", Volatile::True);
    }
}

/// An item leaves its holder without being used (Knock Off).
pub fn take_item(b: &mut Battle, who: Who, cause: Id, by: Id) {
    let item = b.mon_mut(who).item.take();
    b.mon_mut(who).pop_vol("choicelock");
    b.log_mon("item", who, [("item", V::opt(item)), ("cause", V::S(cause)), ("by", V::S(by))]);
    left_empty(b.mon_mut(who));
}

pub fn can_eat(b: &Battle, who: Who) -> bool {
    b.mon(who).using().is_some() && !b.foes(who.0).iter().any(|f| b.mon(*f).ability == "unnerve")
}

// ---- Commander (036): engine/commander.py ----

/// A Tatsugiri inside its Dondozo: no choice, and every move aimed at it misses.
pub fn inside(m: &Mon) -> bool {
    m.has_vol("commanding")
}

/// A Tatsugiri inside a Dondozo, or a Dondozo with one inside: it can't switch out or be forced out.
pub fn held(m: &Mon) -> bool {
    m.has_vol("commanding") || m.has_vol("commanded")
}

/// Does a move miss `target` because it is a Tatsugiri inside its Dondozo? Helping Hand gets through.
pub fn inside_commander(user: Who, id: Option<Id>, b: &Battle, target: Who) -> bool {
    target != user && inside(b.mon(target)) && id != Some("helpinghand")
}

/// Where `mon` is out of sight on the first turn of a move that hides it: "gone" (Phantom Force, 037), "under" the ground, in
/// the "water" or in the "sky" (053).
pub fn hidden(mon: &Mon) -> Option<Id> {
    match mon.vol("charging") {
        Some(Volatile::Charge { mv, .. }) => checked(mv).effects.charge.as_ref().and_then(|c| c.hide),
        _ => None,
    }
}

/// Lock-On (053): does everything `user` uses reach and hit `target`?
pub fn took_aim(user: &Mon, target: &Mon) -> bool {
    matches!(user.vol("lockon"), Some(Volatile::Trap { by, .. }) if *by == target.id)
}

/// Why a move misses `target` before anything else is checked: inside its Dondozo ("commanding", 036), or hidden by
/// Phantom Force, Dig and the like ("vanished", 037; No Guard on either side reaches it, and so does a move that `reaches`
/// where it is, 053).
pub fn out_of_reach(user: Who, id: Option<Id>, b: &Battle, target: Who, reaches: Option<Id>) -> Option<Id> {
    if took_aim(b.mon(user), b.mon(target)) {
        return None;
    }
    if inside_commander(user, id, b, target) {
        return Some("commanding");
    }
    let (u, t) = (b.mon(user), b.mon(target));
    let at = if target == user { None } else { hidden(t) };
    (at.is_some() && at != reaches && u.ability != "noguard" && t.ability != "noguard").then_some("vanished")
}

/// Imprison (037): a foe on the field that used it knows this move, so `who` can't use it.
pub fn imprisoned(b: &Battle, who: Who, id: &str) -> bool {
    b.foes(who.0).iter().any(|f| b.mon(*f).has_vol("imprison") && b.mon(*f).moves.contains(&id))
}

/// No choice to make this turn: inside its Dondozo (036), or recharging after Hyper Beam (037).
pub fn cannot_act(mon: &Mon) -> bool {
    mon.has_vol("commanding") || mon.has_vol("mustrecharge")
}

/// Dragon Darts (037): the target's partner, whom the second dart hits.
pub fn smart_partner(b: &Battle, user: Who, target: Who) -> Option<Who> {
    b.alive_active(target.0).into_iter().map(|(_, w)| w).find(|w| *w != target && *w != user)
}

/// Each living Tatsugiri with Commander goes in beside a living Dondozo, and comes out once there is none.
pub fn commander_update(b: &mut Battle) {
    if !b.doubles {
        return;
    }
    for side in 0..2 {
        for (_, who) in b.alive_active(side) {
            if b.mon(who).ability != "commander" {
                continue;
            }
            let ally = b.alive_active(side).into_iter().map(|(_, w)| w).find(|w| *w != who);
            let pair = ally.filter(|a| b.mon(who).species.starts_with("tatsugiri") && b.mon(*a).species.starts_with("dondozo"));
            let Some(ally) = pair else {
                b.remove_volatile(who, "commanding");
                continue;
            };
            if b.mon(who).has_vol("commanding") || b.mon(ally).has_vol("commanded") {
                continue; // already in; or this Dondozo was commanded once
            }
            b.add_volatile(who, "commanding", Volatile::Int(ally.1 as i64));
            b.add_volatile(ally, "commanded", Volatile::Int(who.1 as i64));
            for stat in [ATK, SPA, SPE, DEF, SPD] {
                change_stat(b, ally, stat, 2, None, Cause::Commander);
            }
        }
    }
}

/// The stat Order Up raises, by the form of the Tatsugiri inside `user`; None when none is.
pub fn order_up_stat(b: &Battle, user: Who) -> Option<usize> {
    let idx = b.mon(user).vol("commanded")?.int() as usize;
    let form = b.sides[user.0].team[idx].species;
    Some(if form.contains("droopy") { DEF } else if form.contains("stretchy") { SPE } else { ATK })
}

/// A Tatsugiri goes into (or out of) its Dondozo (036), then every active Pokemon may use a berry, herb or seed,
/// fastest first.
pub fn update_all(b: &mut Battle) {
    commander_update(b);
    volatiles_update(b);
    let mons: Few<Who> = by_speed(b).into_iter().filter(|w| b.mon(*w).using().is_some()).collect();
    for who in mons {
        if !b.mon(who).fainted() {
            effects::on_update(b, who);
        }
    }
    // Mirror Herb has had its look at what was raised
    for side in &mut b.sides {
        for m in &mut side.team {
            m.volatiles.retain(|(name, _)| !name.starts_with("raised:"));
        }
    }
}

/// Focus Sash and Focus Band: a hit that would knock out leaves 1 HP instead.
pub fn cap_damage(b: &mut Battle, target: Who, dmg: i64) -> i64 {
    let m = b.mon(target);
    if dmg < m.hp {
        return dmg;
    }
    let (item, hp, max) = (m.using(), m.hp, m.max_hp);
    if item == Some("focussash") && hp == max {
        consume(b, target, "survive", None);
        return hp - 1;
    }
    if item == Some("focusband") && b.chance(10.0, "focusband") {
        b.log_mon("item", target, [("item", V::S("focusband")), ("cause", V::S("survive"))]);
        return hp - 1;
    }
    dmg
}

pub fn switch_candidates(b: &Battle, side: usize) -> Few<usize> {
    let s = &b.sides[side];
    (0..s.team.len()).filter(|i| !s.team[*i].fainted() && !s.active.contains(&Some(*i))).collect()
}

// ---- Mega Evolution ----

pub fn mega_form(mon: &Mon) -> Option<Id> {
    data().megas.get(mon.item?)?.get(mon.species).copied()
}

pub fn can_evolve(b: &Battle, who: Who) -> bool {
    mega_form(b.mon(who)).is_some() && !b.mon(who).mega && !b.sides[who.0].mega_used
}

pub fn evolve(b: &mut Battle, who: Who) {
    let Some(form_name) = mega_form(b.mon(who)) else { return };
    let form = &data().species[form_name];
    let ability = form.abilities[0];
    let m = b.mon_mut(who);
    let stats = game::level50(&form.stats, m.nature, &m.sp).unwrap_or(m.stats);
    m.stats[1..].copy_from_slice(&stats[1..]);
    m.types = form.types.clone();
    m.ability = ability;
    m.mega = true;
    for name in ["illusion", "retyped", "addedtype", "own_stats", "own_ability"] {
        m.pop_vol(name); // the Mega's own types, stats and ability stand (051)
    }
    if m.has_vol("gastroacid") {
        m.borrow_ability("noability"); // Gastro Acid holds the new one down too (053)
    }
    b.sides[who.0].mega_used = true;
    let types: Vec<String> = form.types.iter().map(|t| data().type_name(*t).to_lowercase()).collect();
    b.log_mon("mega", who, [("form", V::S(form_name)), ("ability", V::S(ability)), ("types", V::Owned(types.join("/")))]);
    effects::on_switch_in(b, who);
}
