//! Simultaneous-move Monte Carlo tree search with regret matching (solver/mcts.py), draw for draw. Where Python
//! uses sum(), this uses 3.12's compensated float sum; where it uses +=, plain addition.

use std::sync::atomic::{AtomicBool, AtomicU8, Ordering};
use std::time::{Duration, Instant};

use crate::data::Map;
use crate::game::{self, Choice};
use crate::policy;
use crate::prior::{candidate_joint_actions, pressure, Root};
use crate::rng::{float_sum, Random};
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
    pub root: Root,
    pub explore: f64,
    pub workers: u64,
    /// Stop mode: run until `STOP` is raised, a worker's tree reaches `max_nodes`, or the budget runs out.
    pub until_stopped: bool,
    pub max_nodes: usize,
}

/// Raised (by the stdin watcher, or by a worker that hits a limit) to end a search in stop mode.
pub static STOP: AtomicBool = AtomicBool::new(false);
/// Why a stop-mode search ended: 0 not yet, then the first reason any worker gave.
static STOPPED_BY: AtomicU8 = AtomicU8::new(0);
pub const BY_STOP: u8 = 1;
pub const BY_NODES: u8 = 2;
pub const BY_BUDGET: u8 = 3;

pub fn stop_now(reason: u8) {
    let _ = STOPPED_BY.compare_exchange(0, reason, Ordering::SeqCst, Ordering::SeqCst);
    STOP.store(true, Ordering::SeqCst);
}

pub fn stopped_by() -> &'static str {
    match STOPPED_BY.load(Ordering::SeqCst) {
        BY_NODES => "nodes",
        BY_BUDGET => "budget",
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
    }
    for condition in [b.arena.weather, b.arena.terrain] {
        put_option(&mut key, condition.map(|(which, _)| which));
        put(&mut key, condition.map_or(0, |(_, turns)| turns));
    }
    put(&mut key, b.arena.trick_room);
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
fn playout(b: &mut Battle, policy: Policy, rnd: &mut Random) -> Result<f64, String> {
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

// ---- the tree ----

struct Node {
    rows: Vec<Vec<Choice>>,
    cols: Vec<Vec<Choice>>,
    total: Vec<f64>,
    n: Vec<u64>,
    visits: u64,
    sum_v: f64,
    /// cumulative regrets and cumulative strategies of each side
    regret: [Vec<f64>; 2],
    strategy: [Vec<f64>; 2],
}

fn strategy(regret: &[f64]) -> Vec<f64> {
    let positive: Vec<f64> = regret.iter().map(|r| if *r > 0.0 { *r } else { 0.0 }).collect();
    let total = float_sum(positive.iter().copied());
    if total > 0.0 {
        positive.iter().map(|p| p / total).collect()
    } else {
        vec![1.0 / regret.len() as f64; regret.len()]
    }
}

fn sample(weights: &[f64], rnd: &mut Random) -> usize {
    let x = rnd.random() * float_sum(weights.iter().copied());
    let mut acc = 0.0;
    for (k, w) in weights.iter().enumerate() {
        acc += w;
        if x < acc {
            return k;
        }
    }
    weights.len() - 1
}

impl Node {
    fn new(b: &Battle, root: Root) -> Node {
        let rows = candidate_joint_actions(b, 0, root);
        let cols = candidate_joint_actions(b, 1, root);
        let (n, m) = (rows.len(), cols.len());
        Node {
            rows,
            cols,
            total: vec![0.0; n * m],
            n: vec![0; n * m],
            visits: 0,
            sum_v: 0.0,
            regret: [vec![0.0; n], vec![0.0; m]],
            strategy: [vec![0.0; n], vec![0.0; m]],
        }
    }

    /// The cell's mean result; an untried cell counts as the node's average so far.
    fn mean(&self, i: usize, j: usize) -> f64 {
        let at = i * self.cols.len() + j;
        if self.n[at] != 0 {
            self.total[at] / self.n[at] as f64
        } else if self.visits != 0 {
            self.sum_v / self.visits as f64
        } else {
            0.0
        }
    }

    fn pick(&mut self, rnd: &mut Random, explore: f64) -> (usize, usize) {
        let mut picked = [0, 0];
        for side in 0..2 {
            let strat = strategy(&self.regret[side]);
            for (k, p) in strat.iter().enumerate() {
                self.strategy[side][k] += p;
            }
            let even = explore / strat.len() as f64;
            let weights: Vec<f64> = strat.iter().map(|p| (1.0 - explore) * p + even).collect();
            picked[side] = sample(&weights, rnd);
        }
        (picked[0], picked[1])
    }

    fn update(&mut self, i: usize, j: usize, v: f64) {
        let at = i * self.cols.len() + j;
        self.total[at] += v;
        self.n[at] += 1;
        self.visits += 1;
        self.sum_v += v;
        let here = self.mean(i, j);
        for a in 0..self.rows.len() {
            let gain = self.mean(a, j) - here;
            self.regret[0][a] += gain;
        }
        for b in 0..self.cols.len() {
            let gain = here - self.mean(i, b);
            self.regret[1][b] += gain;
        }
    }
}

struct Tree {
    nodes: Vec<Node>,
    index: Map<Vec<u8>, usize>,
}

/// One iteration. Returns (depth reached, whether a playout was played).
fn iterate(battle: &Battle, tree: &mut Tree, s: &Settings, rnd: &mut Random) -> Result<(usize, bool), String> {
    let mut b = battle.clone();
    b.rng = Random::new(rnd.getrandbits(32) as u64);
    b.record = false;
    let (mut node, mut path, mut played) = (0, Vec::new(), false);
    let v = loop {
        if b.winner.is_some() {
            break result(&b);
        }
        if tree.nodes[node].rows.is_empty() || tree.nodes[node].cols.is_empty() {
            played = true;
            break playout(&mut b, s.policy, rnd)?;
        }
        let (i, j) = tree.nodes[node].pick(rnd, s.explore);
        let mut choices = tree.nodes[node].rows[i].clone();
        choices.extend_from_slice(&tree.nodes[node].cols[j]);
        if game::validate(&b, &choices).is_err() {
            played = true; // a shared node's options may not fit this exact position
            break playout(&mut b, s.policy, rnd)?;
        }
        path.push((node, i, j));
        game::play_turn(&mut b, &choices)?;
        if b.winner.is_some() {
            break result(&b);
        }
        let key = node_key(&b);
        match tree.index.get(&key) {
            Some(next) => node = *next,
            None => {
                tree.index.insert(key, tree.nodes.len());
                tree.nodes.push(Node::new(&b, s.root));
                played = true;
                break playout(&mut b, s.policy, rnd)?;
            }
        }
    };
    for (node, i, j) in &path {
        tree.nodes[*node].update(*i, *j, v);
    }
    Ok((path.len(), played))
}

struct Part {
    total: Vec<f64>,
    n: Vec<u64>,
    strategy: [Vec<f64>; 2],
    iterations: u64,
    nodes: usize,
    max_depth: usize,
    playouts: u64,
}

/// Grow one worker's tree and return its root's statistics.
fn grow(battle: &Battle, s: &Settings, iterations: Option<u64>, seed: u64) -> Result<Part, String> {
    let mut rnd = Random::new(seed);
    let mut tree = Tree { nodes: vec![Node::new(battle, s.root)], index: Map::default() };
    tree.index.insert(node_key(battle), 0);
    let started = Instant::now();
    let budget = Duration::from_secs_f64(s.budget);
    let (mut done, mut playouts, mut max_depth) = (0u64, 0u64, 0usize);
    loop {
        if s.until_stopped {
            if done >= 1 {
                if STOP.load(Ordering::Relaxed) {
                    stop_now(BY_STOP);
                    break;
                }
                if tree.nodes.len() >= s.max_nodes {
                    stop_now(BY_NODES);
                    break;
                }
                if started.elapsed() >= budget {
                    stop_now(BY_BUDGET);
                    break;
                }
            }
        } else {
            match iterations {
                Some(target) if done >= target => break,
                None if done >= 1 && started.elapsed() >= budget => break,
                _ => {}
            }
        }
        let (depth, played) = iterate(battle, &mut tree, s, &mut rnd)?;
        done += 1;
        playouts += u64::from(played);
        max_depth = max_depth.max(depth);
    }
    let nodes = tree.nodes.len();
    let root = tree.nodes.swap_remove(0);
    Ok(Part { total: root.total, n: root.n, strategy: root.strategy, iterations: done, nodes, max_depth, playouts })
}

pub struct Found {
    pub value: f64,
    pub rows: Vec<Vec<Choice>>,
    pub cols: Vec<Vec<Choice>>,
    pub matrix: Vec<Vec<f64>>,
    pub row_mix: Vec<f64>,
    pub col_mix: Vec<f64>,
    pub counts: Vec<Vec<u64>>,
    pub iterations: u64,
    pub nodes: usize,
    pub max_depth: usize,
    pub playouts: u64,
}

/// Search the battle, which is not changed. More than one worker: one tree each, on its own thread and from its own
/// seed, with the root statistics summed in worker order.
pub fn solve(battle: &Battle, s: &Settings) -> Result<Found, String> {
    let rows = candidate_joint_actions(battle, 0, s.root);
    let cols = candidate_joint_actions(battle, 1, s.root);
    if battle.winner.is_some() || rows.is_empty() || cols.is_empty() {
        let value = result(battle);
        return Ok(Found {
            value,
            rows: vec![vec![]],
            cols: vec![vec![]],
            matrix: vec![vec![value]],
            row_mix: vec![1.0],
            col_mix: vec![1.0],
            counts: vec![vec![0]],
            iterations: 0,
            nodes: 1,
            max_depth: 0,
            playouts: 0,
        });
    }
    let workers = s.workers.max(1);
    let each = s.iterations.map(|total| total.div_ceil(workers).max(1));
    let seed_of = |k: u64| (i128::from(s.seed) * 1_000_003 + i128::from(k)).unsigned_abs();
    let seeds: Vec<u64> = (0..workers)
        .map(|k| u64::try_from(seed_of(k)).map_err(|_| "the search seed is too large".to_string()))
        .collect::<Result<_, _>>()?;
    let parts: Vec<Part> = if workers == 1 {
        vec![grow(battle, s, each, seeds[0])?]
    } else {
        // Each thread gets its own copy of the battle; the random stream in it is never drawn from.
        std::thread::scope(|scope| {
            let handles: Vec<_> = seeds
                .iter()
                .map(|seed| {
                    let (own, seed) = (battle.clone(), *seed);
                    scope.spawn(move || grow(&own, s, each, seed))
                })
                .collect();
            handles
                .into_iter()
                .map(|h| h.join().unwrap_or_else(|_| Err("a search worker failed".into())))
                .collect::<Result<Vec<_>, _>>()
        })?
    };
    let (n, m) = (rows.len(), cols.len());
    let total: Vec<f64> = (0..n * m).map(|at| float_sum(parts.iter().map(|p| p.total[at]))).collect();
    let flat: Vec<u64> = (0..n * m).map(|at| parts.iter().map(|p| p.n[at]).sum()).collect();
    let mix = |side: usize, len: usize| -> Vec<f64> {
        let sums: Vec<f64> = (0..len).map(|k| float_sum(parts.iter().map(|p| p.strategy[side][k]))).collect();
        let all = float_sum(sums.iter().copied());
        sums.iter().map(|v| v / all).collect()
    };
    let seen: u64 = flat.iter().sum();
    let average = if seen != 0 {
        float_sum((0..n).map(|i| float_sum(total[i * m..(i + 1) * m].iter().copied()))) / seen as f64
    } else {
        0.0
    };
    let matrix: Vec<Vec<f64>> = (0..n)
        .map(|i| {
            (0..m)
                .map(|j| if flat[i * m + j] != 0 { total[i * m + j] / flat[i * m + j] as f64 } else { average })
                .collect()
        })
        .collect();
    let (row_mix, col_mix) = (mix(0, n), mix(1, m));
    let value = float_sum(
        (0..n).flat_map(|i| (0..m).map(move |j| (i, j))).map(|(i, j)| row_mix[i] * col_mix[j] * matrix[i][j]),
    );
    Ok(Found {
        value,
        counts: (0..n).map(|i| flat[i * m..(i + 1) * m].to_vec()).collect(),
        rows,
        cols,
        matrix,
        row_mix,
        col_mix,
        iterations: parts.iter().map(|p| p.iterations).sum(),
        nodes: parts.iter().map(|p| p.nodes).sum(),
        max_depth: parts.iter().map(|p| p.max_depth).max().unwrap_or(0),
        playouts: parts.iter().map(|p| p.playouts).sum(),
    })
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
