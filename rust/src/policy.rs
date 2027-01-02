//! The solver's options per slot (solver/actions.slot_choices) and the random playout policy
//! (solver/rollout.random_choices).

use crate::few::Few;
use crate::game::{legal_choices, Choice};
use crate::rng::Random;
use crate::rules::{checked, fails_not_first_turn, move_used, SINGLE_TARGET};
use crate::state::Battle;

/// The engine's legal choices per slot, without duplicates and without moves that are sure to fail (unless that
/// would leave the slot with nothing).
pub fn slot_choices(b: &Battle, side: usize) -> Vec<(usize, Vec<Choice>)> {
    let mut slots: Vec<(usize, Vec<Choice>)> = Vec::new();
    let mut seen: Vec<(usize, &str, bool, Option<usize>)> = Vec::with_capacity(8);
    for c in legal_choices(b, side) {
        if let Choice::Move { slot, mv, mega, pivot_to, .. } = c {
            let kind = b.at(side, slot).map_or(checked(mv).target, |user| move_used(b, user, mv).target);
            if !SINGLE_TARGET.contains(&kind) && kind != "adjacentAllyOrSelf" {
                if seen.contains(&(slot, mv, mega, pivot_to)) {
                    continue;
                }
                seen.push((slot, mv, mega, pivot_to)); // who comes in, or back, is a choice of its own (051)
            }
        }
        let slot = c.spot().1;
        match slots.iter_mut().find(|(s, _)| *s == slot) {
            Some((_, list)) => list.push(c),
            None => {
                let mut list = Vec::with_capacity(24);
                list.push(c);
                slots.push((slot, list));
            }
        }
    }
    for (slot, choices) in &mut slots {
        let Some(user) = b.at(side, *slot) else { continue };
        let user = b.mon(user);
        let sure_to_fail = |c: &Choice| matches!(c, Choice::Move { mv, .. } if fails_not_first_turn(user, mv));
        if !choices.iter().all(sure_to_fail) {
            choices.retain(|c| !sure_to_fail(c));
        }
    }
    slots
}

/// One choice per active slot of `side`, picked by `choose(slot, legal)`. No two slots switch to the same Pokemon
/// and at most one Mega Evolves; a slot left with nothing legal is skipped.
pub fn pick_slots(b: &Battle, side: usize, out: &mut Vec<Choice>, mut choose: impl FnMut(usize, &[Choice]) -> Choice) {
    let mut switched: Few<usize> = Few::new();
    let mut mega_chosen = false;
    for (slot, mut legal) in slot_choices(b, side) {
        legal.retain(|c| match c {
            Choice::Switch { to, .. } => !switched.contains(to),
            Choice::Move { mega, .. } => !(*mega && mega_chosen),
        });
        if legal.is_empty() {
            continue;
        }
        let c = choose(slot, &legal);
        match c {
            Choice::Switch { to, .. } => switched.push(to),
            Choice::Move { mega, .. } => mega_chosen |= mega,
        }
        out.push(c);
    }
}

/// Uniform over each slot's legal choices.
pub fn random_choices(b: &Battle, side: usize, rnd: &mut Random, out: &mut Vec<Choice>) {
    pick_slots(b, side, out, |_, legal| legal[rnd.choice_index(legal.len())]);
}
