//! What a move is expected to do, for the greedy playout (solver/prior.pressure). Who a move reaches and what stops it
//! come from the rules.

use crate::calc::{self, Hit, Used};
use crate::data::{Id, ATK, DEF, SPE};
use crate::forms;
use crate::game::Choice;
use crate::moves::final_accuracy;
use crate::rules::*;
use crate::state::{Battle, Who};

const AVG_ROLL: i64 = 92;
const PRIORITY_BONUS: f64 = 0.10;

/// The damage one hit does at an average roll: 0 if the move is blocked.
fn hit_damage(b: &Battle, user: Who, target: Who, mv: &Used, spread: bool) -> i64 {
    let (u, t) = (b.mon(user), b.mon(target));
    if out_of_reach(user, None, b, target, mv.reaches).is_some() || absorbed_by(u, mv, t).is_some() || immunity(u, mv, t, false, user.0 == target.0).is_some() {
        return 0;
    }
    if forms::absorbs(u, t) {
        return forms::bust_cost(t); // all an attack does to a Disguise (042)
    }
    let as_blade = forms::as_attacker(u, mv);
    let u = as_blade.as_ref().unwrap_or(u);
    let ignore = ignored_immunities(u, mv, t);
    calc::damage(u, t, &against(b, user, target, u, mv), &Hit { roll: AVG_ROLL, spread, ignore, ..Hit::default() })
}

/// Is hitting its own ally a play worth weighing (087)? See engine/decisions.ally_hit_pays. What an ability asks of the
/// hit is as in `effects::on_damaging_hit`.
pub fn ally_hit_pays(b: &Battle, user: Who, ally: Who, id: Id) -> bool {
    let (u, a) = (b.mon(user), b.mon(ally));
    let raised = match a.ability {
        "weakarmor" => Some(SPE),
        "justified" | "thermalexchange" => Some(ATK),
        "stamina" | "watercompaction" => Some(DEF),
        _ => None,
    };
    let raises = raised.is_some_and(|stat| a.stages[stat] < 6);
    let policy = a.using() == Some("weaknesspolicy");
    if (!raises && !policy) || checked(id).effects.keys.contains(&"pollen_puff") {
        return false;
    }
    let mv = move_used(b, user, id);
    if !mv.damaging() || !SINGLE_TARGET.contains(&mv.target) {
        return false;
    }
    let set_off = match a.ability {
        "weakarmor" => mv.category == "Physical",
        "justified" => mv.type_is("Dark"),
        "thermalexchange" => mv.type_is("Fire"),
        "watercompaction" => mv.type_is("Water"),
        _ => true,
    };
    let pays = raises && set_off;
    if !pays && !(policy && calc::move_effectiveness(&mv, &a.types, ignored_immunities(u, &mv, a)) > 1.0) {
        return false;
    }
    let hits = mv.multihit.map_or(1, |n| n.unwrap_or(5));
    let dealt = hit_damage(b, user, ally, &mv, false) * hits * 2;
    0 < dealt && dealt <= a.hp
}

fn share_removed(b: &Battle, target: Who, damage: i64) -> f64 {
    (damage as f64 / b.mon(target).hp.max(1) as f64).min(1.0)
}

/// Expected damage, as a share of the targets' HP, of a move choice. Allies count against it. None for a status move.
pub fn pressure(b: &Battle, user: Who, choice: &Choice) -> Option<f64> {
    let Choice::Move { mv: id, target, .. } = choice else { return None };
    let data = checked(id);
    let mv = move_used(b, user, id);
    if !mv.damaging() {
        return None;
    }
    let aimed = targets(b, user, *target, &mv).mons;
    let spread = SPREAD.contains(&mv.target) && aimed.len() > 1;
    let landed: Vec<Who> = aimed
        .into_iter()
        .filter(|t| {
            let (u, tm) = (b.mon(user), b.mon(*t));
            !blocks_priority(b, user, *t, mv.priority)
                && out_of_reach(user, None, b, *t, mv.reaches).is_none()
                && absorbed_by(u, &mv, tm).is_none()
                && immunity(u, &mv, tm, false, user.0 == t.0).is_none()
        })
        .collect();
    let mut total = 0.0;
    for t in &landed {
        let hit = match mv.accuracy {
            None => 1.0,
            Some(acc) => (final_accuracy_plain(b, user, *t, acc, mv.ignore_stages) as f64 / 100.0).min(1.0),
        };
        let share = share_removed(b, *t, hit_damage(b, user, *t, &mv, spread)) * hit;
        total += if t.0 == user.0 { -share } else { share };
    }
    Some(total + if data.priority > 0 && !landed.is_empty() { PRIORITY_BONUS } else { 0.0 })
}

/// Accuracy with stages and held items only: the estimate asks without weather or who has moved.
fn final_accuracy_plain(b: &Battle, user: Who, target: Who, base: i64, ignore_eva: bool) -> i64 {
    final_accuracy(b.mon(user), b.mon(target), base, None, false, ignore_eva)
}
