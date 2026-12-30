//! The cheap ranking that picks each node's options before they are played (solver/prior.py). Who a move reaches and
//! what stops it come from the rules.

use crate::calc::{self, Hit, Used};
use crate::forms;
use crate::game::Choice;
use crate::moves::final_accuracy;
use crate::policy::slot_choices;
use crate::rules::*;
use crate::state::{Battle, Who};

const AVG_ROLL: i64 = 92;
const STATUS_SCORE: f64 = 0.10;
const PRIORITY_BONUS: f64 = 0.10;
/// The protect effects that simply block the turn.
const SELF_SHIELDS: [&str; 4] = ["protect", "kingsshield", "spikyshield", "banefulbunker"];

/// How many of each kind of option a slot keeps.
#[derive(Clone, Copy)]
pub struct Root {
    pub moves: usize,
    pub status: usize,
    pub switches: usize,
    pub protect: usize,
}

/// The damage one hit does at an average roll: 0 if the move is blocked.
fn hit_damage(b: &Battle, user: Who, target: Who, mv: &Used, spread: bool) -> i64 {
    let (u, t) = (b.mon(user), b.mon(target));
    if out_of_reach(user, None, b, target).is_some() || absorbed_by(u, mv, t).is_some() || immunity(u, mv, t, false, user.0 == target.0).is_some() {
        return 0;
    }
    if forms::absorbs(u, t) {
        return forms::bust_cost(t); // all an attack does to a Disguise (042)
    }
    let as_blade = forms::as_attacker(u, mv);
    let u = as_blade.as_ref().unwrap_or(u);
    let ignore = ignored_immunities(u, mv, t);
    calc::damage(u, t, &against(u, t, mv), &Hit { roll: AVG_ROLL, spread, ignore, ..Hit::default() })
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
                && out_of_reach(user, None, b, *t).is_none()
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

/// The biggest share of a foe's HP any of the user's moves removes.
fn best_attack(b: &Battle, user: Who, foes: &[Who]) -> f64 {
    let mut best = 0.0f64;
    for id in &b.mon(user).moves {
        let mv = move_used(b, user, id);
        if !mv.damaging() || !(SINGLE_TARGET.contains(&mv.target) || SPREAD.contains(&mv.target)) {
            continue;
        }
        for t in foes {
            best = best.max(share_removed(b, *t, hit_damage(b, user, *t, &mv, false)));
        }
    }
    best
}

fn switch_score(b: &Battle, side: usize, to: usize) -> f64 {
    let me = (side, to);
    let foes = b.foes(side);
    let threat = foes.iter().map(|f| best_attack(b, *f, &[me])).fold(None, |top: Option<f64>, v| {
        Some(top.map_or(v, |t| t.max(v)))
    });
    best_attack(b, me, &foes) - threat.unwrap_or(0.0)
}

/// The best `n`, biggest score first; ties stay in candidate order.
fn rank(mut items: Vec<(f64, Choice)>, n: usize) -> impl Iterator<Item = Choice> {
    items.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal));
    items.into_iter().take(n).map(|(_, c)| c)
}

fn candidate_slot_choices(b: &Battle, side: usize, root: Root) -> Vec<Vec<Choice>> {
    slot_choices(b, side)
        .into_iter()
        .map(|(slot, choices)| {
            let user = b.at(side, slot).unwrap_or((side, 0));
            let (mut damaging, mut status, mut shields, mut switches) = (vec![], vec![], vec![], vec![]);
            for c in &choices {
                match c {
                    Choice::Switch { to, .. } => switches.push((switch_score(b, side, *to), *c)),
                    Choice::Move { mv, .. }
                        if root.protect > 0 && checked(mv).effects.protect.is_some_and(|k| SELF_SHIELDS.contains(&k)) =>
                    {
                        shields.push((STATUS_SCORE, *c))
                    }
                    Choice::Move { .. } => match pressure(b, user, c) {
                        None => status.push((STATUS_SCORE, *c)),
                        Some(p) => damaging.push((p, *c)),
                    },
                }
            }
            let picked: Vec<Choice> = rank(damaging, root.moves)
                .chain(rank(status, root.status))
                .chain(rank(shields, root.protect))
                .chain(rank(switches, root.switches))
                .collect();
            if picked.is_empty() {
                choices
            } else {
                picked
            }
        })
        .collect()
}

/// Every combination of the slots' candidates, the last slot changing fastest. Two slots may not switch to the same
/// Pokemon, and only one may Mega Evolve.
pub fn candidate_joint_actions(b: &Battle, side: usize, root: Root) -> Vec<Vec<Choice>> {
    let mut out: Vec<Vec<Choice>> = vec![Vec::new()];
    for choices in candidate_slot_choices(b, side, root) {
        let mut next = Vec::with_capacity(out.len() * choices.len());
        for combo in &out {
            for c in &choices {
                let clash = combo.iter().any(|other| match (other, c) {
                    (Choice::Switch { to: a, .. }, Choice::Switch { to: b, .. }) => a == b,
                    (Choice::Move { mega: true, .. }, Choice::Move { mega: true, .. }) => true,
                    _ => false,
                });
                if !clash {
                    let mut joined = combo.clone();
                    joined.push(*c);
                    next.push(joined);
                }
            }
        }
        out = next;
    }
    out
}
