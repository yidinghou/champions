//! What the searches share: their settings, how one is stopped or peeked at, which positions share a node, and the
//! playouts.

use std::sync::atomic::{AtomicBool, AtomicU64, AtomicU8, Ordering};
use std::sync::Mutex;

use crate::game::{self, Choice};
use crate::policy;
use crate::prior::pressure;
use crate::rng::Random;
use crate::state::{Battle, Volatile};

const MAX_PLAYOUT_TURNS: i64 = 60;
const HP_STEPS: i64 = 10;
const GREEDY_EXPLORE: f64 = 0.1;

#[derive(Clone, Copy, PartialEq)]
pub enum Policy {
    Random,
    Greedy,
}

#[derive(Clone, Copy)]
pub struct Settings {
    pub budget: f64,
    pub iterations: Option<u64>,
    pub policy: Policy,
    pub seed: i64,
    pub explore: f64,
    pub workers: u64,
    /// Stop mode: run until `STOP` is raised, the tree reaches `max_nodes`, or the budget runs out.
    pub until_stopped: bool,
    pub max_nodes: usize,
}

/// Raised (by the stdin watcher, or by a search that hits a limit) to end a search in stop mode.
pub static STOP: AtomicBool = AtomicBool::new(false);
/// Why a stop-mode search ended: 0 not yet, then the first reason given.
static STOPPED_BY: AtomicU8 = AtomicU8::new(0);
pub const BY_STOP: u8 = 1;
pub const BY_NODES: u8 = 2;
pub const BY_BUDGET: u8 = 3;
pub const BY_COUNT: u8 = 4;

/// Peeks asked for so far (stop mode): the search deposits its root at its next iteration boundary.
pub static PEEKS: AtomicU64 = AtomicU64::new(0);
/// The search has begun (a peek that arrives earlier waits for it).
pub static BEGUN: AtomicBool = AtomicBool::new(false);
/// Set (under the output lock) when the final reply is about to be written: no peek line may follow it.
pub static ENDED: AtomicBool = AtomicBool::new(false);
/// Whoever writes a result line holds this, so a peek never follows the final reply.
pub static OUT: Mutex<()> = Mutex::new(());

pub fn stop_now(reason: u8) {
    let _ = STOPPED_BY.compare_exchange(0, reason, Ordering::SeqCst, Ordering::SeqCst);
    STOP.store(true, Ordering::SeqCst);
}

pub fn stopped_by() -> &'static str {
    match STOPPED_BY.load(Ordering::SeqCst) {
        BY_NODES => "nodes",
        BY_BUDGET => "budget",
        BY_COUNT => "fixed",
        _ => "stop",
    }
}

// ---- positions that share a node ----

fn put(key: &mut Vec<u8>, n: i64) {
    key.extend_from_slice(&n.to_le_bytes());
}
fn put_text(key: &mut Vec<u8>, s: &str) {
    key.push(s.len() as u8);
    key.extend_from_slice(s.as_bytes());
}
fn put_option(key: &mut Vec<u8>, s: Option<&str>) {
    match s {
        Some(s) => {
            key.push(1);
            put_text(key, s);
        }
        None => key.push(0),
    }
}
fn put_spot(key: &mut Vec<u8>, spot: Option<(usize, usize)>) {
    put(key, spot.map_or(-1, |(side, slot)| (side * 2 + slot) as i64));
}

fn put_volatile(key: &mut Vec<u8>, value: &Volatile) {
    match value {
        Volatile::True => key.push(0),
        Volatile::Int(n) => {
            key.push(1);
            put(key, *n);
        }
        Volatile::Name(s) => {
            key.push(2);
            put_text(key, s);
        }
        Volatile::Timed { mv, turns } => {
            key.push(3);
            put_text(key, mv);
            put(key, *turns);
        }
        Volatile::Seed { side, slot } => {
            key.push(4);
            put_spot(key, Some((*side, *slot)));
        }
        Volatile::Trap { by, turns, dmg, band } => {
            key.push(5);
            put_text(key, by);
            put(key, turns.unwrap_or(i64::MIN));
            key.push(u8::from(*dmg));
            key.push(u8::from(*band));
        }
        Volatile::Substitute { hp } => {
            key.push(6);
            put(key, *hp);
        }
        Volatile::Types(types) => {
            key.push(7);
            key.push(types.len() as u8);
            types.iter().for_each(|t| key.push(*t as u8));
        }
        Volatile::Charge { mv, target } => {
            key.push(8);
            put_text(key, mv);
            put_spot(key, *target);
        }
        Volatile::Rampage { mv, turns, held } => {
            key.push(10);
            put_text(key, mv);
            put(key, *turns * 10 + *held);
        }
        Volatile::Moves { moves, pp } => {
            key.push(11);
            moves.iter().for_each(|m| put_text(key, m));
            pp.iter().for_each(|n| put(key, *n));
        }
        Volatile::Spot(spot) => {
            key.push(12);
            put_spot(key, Some(*spot));
        }
        Volatile::Stats(own) => {
            key.push(9);
            own.iter().for_each(|n| put(key, *n));
        }
    }
}

/// Everything that affects the future, with HP rounded up to tenths of max HP (0 only when fainted).
pub fn node_key(b: &Battle) -> Vec<u8> {
    let mut key = Vec::with_capacity(1024);
    for side in &b.sides {
        for m in &side.team {
            put_option(&mut key, m.item);
            put_text(&mut key, m.ability);
            key.push(m.types.len() as u8);
            m.types.iter().for_each(|t| key.push(*t as u8));
            m.stats.iter().for_each(|n| put(&mut key, *n));
            put(&mut key, if m.hp <= 0 { 0 } else { (m.hp * HP_STEPS + m.max_hp - 1) / m.max_hp });
            put_option(&mut key, m.status);
            put(&mut key, m.status_turns);
            m.stages.iter().for_each(|n| key.push(*n as u8));
            let mut volatiles: Vec<_> = m.volatiles.iter().collect();
            volatiles.sort_by_key(|(name, _)| *name);
            key.push(volatiles.len() as u8);
            for (name, value) in volatiles {
                put_text(&mut key, name);
                put_volatile(&mut key, value);
            }
            put_option(&mut key, m.last_move);
            put(&mut key, m.turns_out);
            m.pp.iter().for_each(|n| put(&mut key, *n));
            key.push(u8::from(m.mega));
            key.push(u8::from(m.move_failed) | u8::from(m.failed_last_turn) << 1);
            put(&mut key, m.times_attacked);
            put_option(&mut key, m.form);
        }
    }
    for side in &b.sides {
        side.active.iter().for_each(|a| put(&mut key, a.map_or(-1, |i| i as i64)));
        let mut conditions = side.conditions.clone();
        conditions.sort_by_key(|(name, _)| *name);
        key.push(conditions.len() as u8);
        for (name, value) in conditions {
            put_text(&mut key, name);
            put(&mut key, value);
        }
        key.push(u8::from(side.mega_used));
        key.extend_from_slice(&side.order);
    }
    for condition in [b.arena.weather, b.arena.terrain] {
        put_option(&mut key, condition.map(|(which, _)| which));
        put(&mut key, condition.map_or(0, |(_, turns)| turns));
    }
    put(&mut key, b.arena.trick_room);
    b.arena.rooms.iter().for_each(|n| key.push(*n as u8));
    put_option(&mut key, b.arena.last_used);
    key.push(b.arena.moved.len() as u8);
    b.arena.moved.iter().for_each(|m| put_text(&mut key, m));
    put(&mut key, b.turn);
    put(&mut key, b.winner.unwrap_or(i64::MIN));
    key
}

// ---- playouts ----

pub fn result(b: &Battle) -> f64 {
    match b.winner {
        Some(0) => 1.0,
        Some(1) => -1.0,
        _ => 0.0,
    }
}

/// Each slot uses its strongest move (ties at random); one time in ten a random choice.
fn greedy_choices(b: &Battle, side: usize, rnd: &mut Random, out: &mut Vec<Choice>) {
    policy::pick_slots(b, side, out, |slot, legal| {
        if rnd.random() < GREEDY_EXPLORE {
            return legal[rnd.choice_index(legal.len())];
        }
        let Some(user) = b.at(side, slot) else { return legal[rnd.choice_index(legal.len())] };
        let scored: Vec<(f64, Choice)> = legal.iter().filter_map(|c| pressure(b, user, c).map(|p| (p, *c))).collect();
        if scored.is_empty() {
            let mut moves: Vec<Choice> = legal.iter().copied().filter(|c| matches!(c, Choice::Move { .. })).collect();
            if moves.is_empty() {
                moves = legal.to_vec();
            }
            return moves[rnd.choice_index(moves.len())];
        }
        let top = scored.iter().map(|(p, _)| *p).fold(f64::NEG_INFINITY, f64::max);
        let best: Vec<Choice> = scored.iter().filter(|(p, _)| *p == top).map(|(_, c)| *c).collect();
        best[rnd.choice_index(best.len())]
    });
}

/// Play the battle to the end with the policy choosing for both sides.
pub fn playout(b: &mut Battle, policy: Policy, rnd: &mut Random) -> Result<f64, String> {
    for _ in 0..MAX_PLAYOUT_TURNS {
        if b.winner.is_some() {
            break;
        }
        let mut choices = Vec::new();
        for side in 0..2 {
            match policy {
                Policy::Random => policy::random_choices(b, side, rnd, &mut choices),
                Policy::Greedy => greedy_choices(b, side, rnd, &mut choices),
            }
        }
        if choices.is_empty() {
            break;
        }
        game::play_turn(b, &choices)?;
    }
    Ok(result(b))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stop_reasons_are_named() {
        stop_now(BY_NODES);
        stop_now(BY_STOP); // the first reason stays
        assert_eq!(stopped_by(), "nodes");
        assert!(STOP.load(Ordering::SeqCst));
    }
}
