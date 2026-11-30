//! The solver's options per slot (solver/actions.slot_choices) and the random playout policy
//! (solver/rollout.random_choices).

use crate::game::{legal_choices, Choice};
use crate::rng::Random;
use crate::rules::{checked, fails_not_first_turn, SINGLE_TARGET};
use crate::state::Battle;

/// The engine's legal choices per slot, without duplicates and without moves that are sure to fail (unless that
/// would leave the slot with nothing).
pub fn slot_choices(b: &Battle, side: usize) -> Vec<(usize, Vec<Choice>)> {
    let mut slots: Vec<(usize, Vec<Choice>)> = Vec::new();
    let mut seen: Vec<(usize, &str, bool)> = Vec::new();
    for c in legal_choices(b, side) {
        if let Choice::Move { slot, mv, mega, .. } = c {
            if !SINGLE_TARGET.contains(&checked(mv).target) {
                if seen.contains(&(slot, mv, mega)) {
                    continue;
                }
                seen.push((slot, mv, mega));
            }
        }
        let slot = c.spot().1;
        match slots.iter_mut().find(|(s, _)| *s == slot) {
            Some((_, list)) => list.push(c),
            None => slots.push((slot, vec![c])),
        }
    }
    for (slot, choices) in &mut slots {
        let Some(user) = b.at(side, *slot) else { continue };
        let user = b.mon(user);
        let can_work: Vec<Choice> = choices
            .iter()
            .copied()
            .filter(|c| !matches!(c, Choice::Move { mv, .. } if fails_not_first_turn(user, mv)))
            .collect();
        if !can_work.is_empty() {
            *choices = can_work;
        }
    }
    slots
}

/// Uniform over each slot's legal choices. No two slots switch to the same Pokemon and at most one Mega Evolves; a
/// slot left with nothing legal is skipped.
pub fn random_choices(b: &Battle, side: usize, rnd: &mut Random, out: &mut Vec<Choice>) {
    let mut switched: Vec<usize> = Vec::new();
    let mut mega_chosen = false;
    for (_, choices) in slot_choices(b, side) {
        let legal: Vec<Choice> = choices
            .into_iter()
            .filter(|c| match c {
                Choice::Switch { to, .. } => !switched.contains(to),
                Choice::Move { mega, .. } => !(*mega && mega_chosen),
            })
            .collect();
        if legal.is_empty() {
            continue;
        }
        let c = legal[rnd.choice_index(legal.len())];
        match c {
            Choice::Switch { to, .. } => switched.push(to),
            Choice::Move { mega, .. } => mega_chosen |= mega,
        }
        out.push(c);
    }
}
