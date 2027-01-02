//! Pokémon that change form in battle, and Illusion (engine/forms.py, 042).

use crate::calc::{breaks, Used};
use crate::data::{data, Id};
use crate::game::level50;
use crate::state::{Battle, Mon, Volatile, Who, V};

fn busted_form(species: &str) -> Option<Id> {
    match species {
        "mimikyu-disguised" => Some("mimikyu-busted"),
        "mimikyu-totem-disguised" => Some("mimikyu-totem-busted"),
        _ => None,
    }
}

fn own_stance(species: &str) -> Option<Id> {
    match species {
        "aegislash-shield" => Some("shield"),
        "aegislash-blade" => Some("blade"),
        _ => None,
    }
}

// ---- Disguise ----

pub fn disguised(m: &Mon) -> bool {
    m.ability == "disguise" && busted_form(m.species).is_some() && m.form != Some("busted")
}

/// Does `target`'s Disguise take this hit for it? Not from Mold Breaker.
pub fn absorbs(user: &Mon, target: &Mon) -> bool {
    disguised(target) && !breaks(user, target)
}

pub fn bust_cost(m: &Mon) -> i64 {
    (m.max_hp / 8).max(1)
}

pub fn bust(b: &mut Battle, who: Who) {
    b.mon_mut(who).form = Some("busted");
    let form = V::opt(busted_form(b.mon(who).species));
    b.log_mon("form", who, [("form", form), ("ability", V::S("disguise"))]);
}

// ---- Stance Change ----

fn stance(m: &Mon) -> Option<Id> {
    let own = own_stance(m.species)?;
    (m.ability == "stancechange").then(|| m.form.unwrap_or(own))
}

fn species_of(stance: Id) -> Id {
    if stance == "blade" { "aegislash-blade" } else { "aegislash-shield" }
}

fn wear(m: &mut Mon, name: Id) {
    let stats = data().species.get(species_of(name)).and_then(|s| level50(&s.stats, m.nature, &m.sp).ok());
    if let Some(stats) = stats {
        m.stats[1..].copy_from_slice(&stats[1..]);
    }
    m.pop_vol("own_stats"); // the stance's own stats stand (053)
    m.form = if own_stance(m.species) == Some(name) { None } else { Some(name) };
}

/// As the move goes off, before it is announced: Blade Forme for an attack, Shield Forme for King's Shield.
pub fn take_stance(b: &mut Battle, who: Who, mv: &Used) {
    let Some(now) = stance(b.mon(who)) else { return };
    let want = if mv.id == "kingsshield" {
        "shield"
    } else if !mv.is_status() {
        "blade"
    } else {
        return;
    };
    if now != want {
        wear(b.mon_mut(who), want);
        b.log_mon("form", who, [("form", V::S(species_of(want))), ("ability", V::S("stancechange"))]);
    }
}

/// Off the field it goes back to the stance it came with. A busted Disguise stays busted.
pub fn leave(m: &mut Mon) {
    if let (Some("blade" | "shield"), Some(own)) = (m.form, own_stance(m.species)) {
        wear(m, own);
    }
    if matches!(m.form, Some("fullbelly" | "hangry")) {
        m.form = None;
    }
}

/// `user` as it stands when its attack lands, when that isn't as it stands now.
pub fn as_attacker(user: &Mon, mv: &Used) -> Option<Mon> {
    if stance(user) != Some("shield") || mv.is_status() {
        return None;
    }
    let mut out = user.clone();
    wear(&mut out, "blade");
    Some(out)
}

// ---- Hunger Switch (051) ----

pub fn hunger(species: &str) -> Option<Id> {
    match species {
        "morpeko-full-belly" => Some("fullbelly"),
        "morpeko-hangry" => Some("hangry"),
        _ => None,
    }
}

pub fn hangry(m: &Mon) -> bool {
    m.form.or(hunger(m.species)) == Some("hangry")
}

/// End of the turn: the other form, which only Aura Wheel's type reads.
pub fn hunger_switch(b: &mut Battle, who: Who) {
    let m = b.mon(who);
    let Some(own) = hunger(m.species).filter(|_| m.ability == "hungerswitch" && !m.fainted()) else { return };
    let (new, look) = if hangry(m) { ("fullbelly", "morpeko-full-belly") } else { ("hangry", "morpeko-hangry") };
    b.mon_mut(who).form = (own != new).then_some(new);
    b.log_mon("form", who, [("form", V::S(look)), ("ability", V::S("hungerswitch"))]);
}

// ---- Illusion ----

/// It is seen for who it is.
pub fn show_itself(b: &mut Battle, who: Who) {
    if let Some(Volatile::Int(i)) = b.mon_mut(who).pop_vol("illusion") {
        let looked = V::S(b.mon((who.0, i as usize)).id);
        b.log_mon("illusion", who, [("looked", looked)]);
    }
}

/// Coming in: it looks like the last member of its party still standing, unless that is itself.
pub fn take_illusion(b: &mut Battle, who: Who) {
    let m = b.mon(who);
    if m.ability != "illusion" || m.fainted() {
        return;
    }
    let side = &b.sides[who.0];
    let last = side.order.iter().take(side.team.len()).rev().map(|i| usize::from(*i)).find(|i| !side.team[*i].fainted());
    if let Some(i) = last.filter(|i| *i != who.1) {
        b.mon_mut(who).set_vol("illusion", Volatile::Int(i as i64));
    }
}

/// The species whose picture it shows now, its Illusion aside: its Mega's, its other stance's, or its own (`forms.look`).
pub fn look(m: &Mon) -> Id {
    if m.mega {
        return crate::rules::mega_form(m).unwrap_or(m.species);
    }
    match m.form {
        Some("blade") => "aegislash-blade",
        Some("shield") => "aegislash-shield",
        _ if hunger(m.species).is_some() => if hangry(m) { "morpeko-hangry" } else { "morpeko-full-belly" },
        _ => m.species,
    }
}
