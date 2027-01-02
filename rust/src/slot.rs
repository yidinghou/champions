//! The per-slot search (spec 016): the engine's search in play. Each Pokémon on each side chooses on its own, from
//! every legal option it has, and learns from the turn's result by regret matching over its own options. What a
//! slot learns about a move is shared across every choice of its partner. The pair a side plays is the two slots'
//! picks together. Nothing here knows about a move, a weather or a pivot.
//!
//! This search lives in Rust alone (constitution §2): it runs one tree on one worker. Its checks are its own: the same
//! seed and count give the same result, a stop at N iterations equals an N-iteration search, a peek changes nothing,
//! and it plays only legal options.

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use crate::data::{data, Map};
use crate::few::Few;
use crate::game::{self, Choice};
use crate::json::Json;
use crate::mcts::{self, node_key, playout, result, Settings};
use crate::policy::slot_choices;
use crate::rng::Random;
use crate::search::choice_json;
use crate::rules;
use crate::state::{Battle, Mon, Volatile};

/// "This slot has no pick" in a turn's list of option numbers.
const NONE: u8 = u8::MAX;
type Picks = [[u8; 2]; 2];

#[derive(Clone)]
pub struct SlotStats {
    slot: usize,
    options: Vec<Choice>,
    regret: Vec<f64>,
    /// the strategy summed over every visit: its normal form is the slot's mix
    strategy: Vec<f64>,
    total: Vec<f64>,
    n: Vec<u64>,
    /// at the root of a search that draws sets: the iterations whose draw held each option (spec 029)
    held: Vec<u64>,
}

impl SlotStats {
    fn new(slot: usize, options: Vec<Choice>) -> SlotStats {
        let len = options.len();
        SlotStats { slot, options, regret: vec![0.0; len], strategy: vec![0.0; len], total: vec![0.0; len], n: vec![0; len], held: vec![0; len] }
    }
    fn grown(&mut self) {
        let len = self.options.len();
        self.regret.resize(len, 0.0);
        self.strategy.resize(len, 0.0);
        self.total.resize(len, 0.0);
        self.n.resize(len, 0);
        self.held.resize(len, 0);
    }
}

// ---- their sets, drawn each iteration (spec 029) ----

/// Per team member of `side`: none (it plays as it stands) or its sets, as (cumulative weight, the set as built).
pub struct Draws {
    pub side: usize,
    pub sets: Vec<Option<Vec<(f64, Mon)>>>,
}

impl Draws {
    /// Each Pokémon's set for this iteration, from the draw's own stream (the search's seed and the iteration), so the
    /// search's own draws are untouched.
    fn wear_all(&self, b: &mut Battle, seed: u64, iteration: u64) {
        let mut r = Random::new(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15).wrapping_add(iteration.wrapping_mul(0x2545_F491_4F6C_DD1D)) >> 1);
        for (i, sets) in self.sets.iter().enumerate() {
            let Some(sets) = sets else { continue };
            let total = sets.last().map_or(0.0, |(c, _)| *c);
            let x = r.random() * total;
            let at = sets.iter().position(|(c, _)| x < *c).unwrap_or(sets.len() - 1);
            wear(&mut b.sides[self.side].team[i], &sets[at].1);
        }
    }
}

/// Put a set on a Pokémon in play: its moves (PP kept for those it already had), item, ability, nature and stat
/// points, with its HP kept as the same share. One that has Mega Evolved keeps its item and ability.
pub fn wear(m: &mut Mon, set: &Mon) {
    if m.has_vol("transformed") {
        return; // what it has now is its target's (053)
    }
    let (hp, max) = (m.hp, m.max_hp);
    let pp = set.moves.iter().zip(&set.pp).map(|(mv, full)| m.moves.iter().position(|x| x == mv).map_or(*full, |k| m.pp[k])).collect();
    m.moves = set.moves.clone();
    m.pp = pp;
    m.nature = set.nature;
    m.sp = set.sp;
    if m.mega {
        m.stats[0] = set.stats[0];
        if let Some(form) = rules::mega_form(m) {
            if let Ok(st) = game::level50(&data().species[form].stats, m.nature, &m.sp) {
                m.stats[1..].copy_from_slice(&st[1..]);
            }
        }
    } else {
        m.item = set.item;
        m.ability = set.ability;
        m.stats = set.stats;
    }
    m.max_hp = m.stats[0];
    if m.max_hp != max {
        m.hp = if hp <= 0 { 0 } else { ((hp as f64 / max as f64) * m.max_hp as f64).round().clamp(1.0, m.max_hp as f64) as i64 };
    }
}

/// Which of the root's options the drawn sets can play, per slot of the drawn side.
struct Mask {
    side: usize,
    ok: Vec<Vec<bool>>,
}

impl Mask {
    fn allows(mask: Option<&Mask>, side: usize, k: usize, a: usize) -> bool {
        mask.map_or(true, |m| m.side != side || m.ok.get(k).map_or(true, |v| v[a]))
    }
}

struct Node {
    sides: [Vec<SlotStats>; 2],
    visits: u64,
    sum_v: f64,
}

impl Node {
    fn new(b: &Battle) -> Node {
        let side = |s: usize| slot_choices(b, s).into_iter().map(|(slot, options)| SlotStats::new(slot, options)).collect();
        Node { sides: [side(0), side(1)], visits: 0, sum_v: 0.0 }
    }

    /// The root of a search that draws sets: each drawn slot takes the options of every set its Pokémon could wear,
    /// after its own.
    fn rooted(b: &Battle, draws: Option<&Draws>) -> Node {
        let mut node = Node::new(b);
        let Some(d) = draws else { return node };
        for st in node.sides[d.side].iter_mut() {
            let Some(who) = b.at(d.side, st.slot) else { continue };
            let Some(Some(sets)) = d.sets.get(who.1) else { continue };
            for (_, set) in sets {
                let mut worn = b.clone();
                wear(worn.mon_mut(who), set);
                for (slot, options) in slot_choices(&worn, d.side) {
                    if slot != st.slot {
                        continue;
                    }
                    for c in options {
                        if !st.options.contains(&c) && st.options.len() < usize::from(NONE) {
                            st.options.push(c);
                        }
                    }
                }
            }
            st.grown();
        }
        node
    }

    /// What this iteration's drawn sets can play at the root, counted as held.
    fn mask(&mut self, b: &Battle, side: usize) -> Mask {
        let legal = slot_choices(b, side);
        let ok: Vec<Vec<bool>> = self.sides[side]
            .iter_mut()
            .map(|st| {
                let list = legal.iter().find(|(slot, _)| *slot == st.slot).map(|(_, o)| o.as_slice()).unwrap_or(&[]);
                let ok: Vec<bool> = st.options.iter().map(|c| list.contains(c)).collect();
                for (h, yes) in st.held.iter_mut().zip(&ok) {
                    *h += u64::from(*yes);
                }
                ok
            })
            .collect();
        Mask { side, ok }
    }

    /// One pick per slot of each side, from the slots' current strategies. No two slots of a side switch to the same
    /// Pokémon and at most one Mega Evolves.
    fn pick(&mut self, explore: f64, rnd: &mut Random, picks: &mut Picks, out: &mut Vec<Choice>, mask: Option<&Mask>) {
        for side in 0..2 {
            let mut taken = Taken::default();
            for (k, st) in self.sides[side].iter_mut().enumerate() {
                let strat = strategy(&st.regret);
                for (a, (sum, p)) in st.strategy.iter_mut().zip(&strat).enumerate() {
                    if Mask::allows(mask, side, k, a) {
                        *sum += p; // an option the draw can't play is not counted in the mix
                    }
                }
                let open = taken.open(&st.options, side, k, mask);
                let Some((_, chance)) = odds(&strat, &open, explore) else { continue };
                let x = rnd.random();
                let mut acc = 0.0;
                let mut at = 0;
                for (a, p) in chance.iter().enumerate() {
                    acc += p;
                    if *p > 0.0 {
                        at = a;
                        if x < acc {
                            break;
                        }
                    }
                }
                taken.add(&st.options[at]);
                picks[side][k] = at as u8;
                out.push(st.options[at]);
            }
        }
    }

    /// Credit the turn's result to the options picked, and move each slot's regrets. A slot's options are compared on
    /// what each is worth against what the others play now, not on their averages: those come from different times, when
    /// the others played differently. The estimate is the option's average, corrected for the one played by how far the
    /// result was from it over the chance of playing it, which is right on average whatever the average was.
    fn update(&mut self, picks: &Picks, v: f64, explore: f64, mask: Option<&Mask>) {
        let base = if self.visits != 0 { self.sum_v / self.visits as f64 } else { 0.0 };
        self.visits += 1;
        self.sum_v += v;
        for side in 0..2 {
            let mut taken = Taken::default();
            for (k, st) in self.sides[side].iter_mut().enumerate() {
                if picks[side][k] == NONE {
                    continue;
                }
                let a = picks[side][k] as usize;
                let open = taken.open(&st.options, side, k, mask);
                taken.add(&st.options[a]);
                let Some((plays, chance)) = odds(&strategy(&st.regret), &open, explore) else { continue };
                let mut worth: Vec<f64> =
                    st.n.iter().zip(&st.total).map(|(n, total)| if *n != 0 { total / *n as f64 } else { base }).collect();
                worth[a] += (v - worth[a]) / chance[a];
                let now: f64 = plays.iter().zip(&worth).map(|(p, w)| p * w).sum();
                for i in (0..worth.len()).filter(|i| open[*i]) {
                    let gain = worth[i] - now; // an option that wasn't open keeps its regret
                    st.regret[i] += if side == 0 { gain } else { -gain };
                }
                st.total[a] += v;
                st.n[a] += 1;
            }
        }
    }
}

/// What the slots of a side that have picked leave closed to the next one.
#[derive(Default)]
struct Taken {
    switched: Few<usize>,
    evolving: bool,
}

impl Taken {
    fn open(&self, options: &[Choice], side: usize, k: usize, mask: Option<&Mask>) -> Vec<bool> {
        let free = |c: &Choice| match c {
            Choice::Switch { to, .. } => !self.switched.contains(to),
            Choice::Move { mega, .. } => !(*mega && self.evolving),
        };
        options.iter().enumerate().map(|(a, c)| Mask::allows(mask, side, k, a) && free(c)).collect()
    }
    fn add(&mut self, c: &Choice) {
        match c {
            Choice::Switch { to, .. } => self.switched.push(*to),
            Choice::Move { mega, .. } => self.evolving |= mega,
        }
    }
}

/// A slot's strategy over its open options, and the chance it picks each: the strategy with a share `explore` spread
/// evenly. None when nothing is open.
pub fn odds(strat: &[f64], open: &[bool], explore: f64) -> Option<(Vec<f64>, Vec<f64>)> {
    let count = open.iter().filter(|ok| **ok).count();
    if count == 0 {
        return None;
    }
    let even = 1.0 / count as f64;
    let total: f64 = strat.iter().zip(open).filter(|(_, ok)| **ok).map(|(p, _)| p).sum();
    let share = |(p, ok): (&f64, &bool)| if !*ok { 0.0 } else if total > 0.0 { p / total } else { even };
    let plays: Vec<f64> = strat.iter().zip(open).map(share).collect();
    let chance = plays.iter().zip(open).map(|(p, ok)| if *ok { (1.0 - explore) * p + explore * even } else { 0.0 }).collect();
    Some((plays, chance))
}

pub fn strategy(regret: &[f64]) -> Vec<f64> {
    let positive: Vec<f64> = regret.iter().map(|r| r.max(0.0)).collect();
    let total: f64 = positive.iter().sum();
    if total > 0.0 {
        positive.iter().map(|p| p / total).collect()
    } else {
        vec![1.0 / regret.len() as f64; regret.len()]
    }
}

/// A cell of the root's table: my pair against its pair, as the option numbers of the four slots.
fn cell(picks: &Picks) -> u32 {
    let side = |p: &[u8; 2]| u32::from(p[0]) << 8 | u32::from(p[1]);
    side(&picks[0]) << 16 | side(&picks[1])
}

/// In the index: a position met once, whose tables aren't built yet.
const MET: usize = usize::MAX;
/// How many positions met once take the room of one with its tables: about 2.4 KB measured, against 13 KB, and some margin.
const MET_PER_NODE: usize = 5;

struct Tree {
    /// The positions with tables. Most positions are met once and never again, so a position gets its tables the second
    /// time it is met. Building them draws nothing, so when it happens changes no number.
    nodes: Vec<Node>,
    index: Map<Vec<u8>, usize>,
    /// how often each pair of mine met each pair of its at the root, and what it came to
    cells: Map<u32, (u64, f64)>,
}

impl Tree {
    /// The tree's size against its cap, in nodes with tables.
    fn size(&self) -> usize {
        self.nodes.len() + (self.index.len() - self.nodes.len()) / MET_PER_NODE
    }
}

/// Nobody on the other side sees where a charge is aimed (spec 022): at the root, each iteration draws the aim of every
/// pending charge at random among the foes' two slots, so the search's choice is the same whichever foe it was aimed at.
/// The draw is made only when a Pokémon there is charging at a foe and two foes stand: any other search draws nothing extra.
fn hide_aims(b: &mut Battle, choices: &mut [Choice], rnd: &mut Random) {
    for side in 0..2 {
        let foes: Vec<usize> = (0..2).filter(|slot| b.at(1 - side, *slot).is_some_and(|w| !b.mon(w).fainted())).collect();
        if foes.len() != 2 {
            continue;
        }
        for slot in 0..2 {
            let Some(who) = b.at(side, slot) else { continue };
            let Some(Volatile::Charge { target: Some((target_side, _)), .. }) = b.mon(who).vol("charging") else { continue };
            if *target_side != 1 - side {
                continue;
            }
            let aim = Some((1 - side, foes[rnd.choice_index(foes.len())]));
            if let Some(Volatile::Charge { target, .. }) = b.mon_mut(who).vol_mut("charging") {
                *target = aim;
            }
            for c in choices.iter_mut() {
                if let Choice::Move { side: s, slot: sl, target, .. } = c {
                    if (*s, *sl) == (side, slot) {
                        *target = aim;
                    }
                }
            }
        }
    }
}

/// One iteration. Returns (depth reached, whether a playout was played).
fn iterate(battle: &Battle, tree: &mut Tree, s: &Settings, rnd: &mut Random, draw: Option<(&Draws, u64, u64)>) -> Result<(usize, bool), String> {
    let mut b = battle.clone();
    b.rng = Random::new(rnd.getrandbits(32) as u64);
    b.record = false;
    let mask = draw.map(|(d, seed, iteration)| {
        d.wear_all(&mut b, seed, iteration);
        tree.nodes[0].mask(&b, d.side)
    });
    let (mut node, mut path, mut played) = (0, Vec::<(usize, Picks)>::new(), false);
    let v = loop {
        if b.winner.is_some() {
            break result(&b);
        }
        let (mut picks, mut choices) = ([[NONE; 2]; 2], Vec::with_capacity(4));
        tree.nodes[node].pick(s.explore, rnd, &mut picks, &mut choices, if path.is_empty() { mask.as_ref() } else { None });
        if path.is_empty() {
            hide_aims(&mut b, &mut choices, rnd);
        }
        if choices.is_empty() || game::validate(&b, &choices).is_err() {
            played = true; // a shared node's options may not fit this exact position
            break playout(&mut b, s.policy, rnd)?;
        }
        path.push((node, picks));
        game::play_turn(&mut b, &choices)?;
        if b.winner.is_some() {
            break result(&b);
        }
        let key = node_key(&b);
        match tree.index.get_mut(&key) {
            Some(next) => {
                if *next == MET {
                    *next = tree.nodes.len();
                    tree.nodes.push(Node::new(&b));
                }
                node = *next;
            }
            None => {
                tree.index.insert(key, MET);
                played = true;
                break playout(&mut b, s.policy, rnd)?;
            }
        }
    };
    if let Some((_, picks)) = path.first() {
        let at = tree.cells.entry(cell(picks)).or_insert((0, 0.0));
        at.0 += 1;
        at.1 += v;
    }
    for (i, (node, picks)) in path.iter().enumerate() {
        tree.nodes[*node].update(picks, v, s.explore, if i == 0 { mask.as_ref() } else { None });
    }
    Ok((path.len(), played))
}

/// What a peek or the end reads: the root's slots and cells, and the counts.
#[derive(Clone)]
pub struct Part {
    slots: [Vec<SlotStats>; 2],
    cells: Map<u32, (u64, f64)>,
    visits: u64,
    sum_v: f64,
    pub iterations: u64,
    nodes: usize,
    max_depth: usize,
    playouts: u64,
    /// the side whose sets the search drew: its slots carry `in_set`
    drawn: Option<usize>,
}

impl Part {
    /// My mean result over the search.
    pub fn value(&self) -> f64 {
        if self.visits != 0 { self.sum_v / self.visits as f64 } else { self.sum_v }
    }
}

fn part(tree: &Tree, iterations: u64, max_depth: usize, playouts: u64, drawn: Option<usize>) -> Part {
    let root = &tree.nodes[0];
    Part {
        drawn,
        slots: root.sides.clone(),
        cells: tree.cells.clone(),
        visits: root.visits,
        sum_v: root.sum_v,
        iterations,
        nodes: tree.index.len(),
        max_depth,
        playouts,
    }
}

/// The deposit a peek is waiting for: (the peek it answers, the root).
static SNAP: Mutex<(u64, Option<Part>)> = Mutex::new((0, None));
/// The search has begun and has not finished: peeks wait for the one and stop at the other.
static LIVE: AtomicBool = AtomicBool::new(false);

fn grow(battle: &Battle, s: &Settings, iterations: Option<u64>, seed: u64, draws: Option<&Draws>) -> Result<Part, String> {
    struct Done;
    impl Drop for Done {
        fn drop(&mut self) {
            LIVE.store(false, Ordering::SeqCst);
        }
    }
    let _done = Done;
    let mut seen_peek = 0u64;
    let mut rnd = Random::new(seed);
    let mut tree = Tree { nodes: vec![Node::rooted(battle, draws)], index: Map::default(), cells: Map::default() };
    tree.index.insert(node_key(battle), 0);
    let started = Instant::now();
    let budget = Duration::from_secs_f64(s.budget);
    let (mut done, mut playouts, mut max_depth) = (0u64, 0u64, 0usize);
    loop {
        if s.until_stopped {
            if done >= 1 {
                let want = mcts::PEEKS.load(Ordering::SeqCst);
                if want > seen_peek {
                    seen_peek = want;
                    if let Ok(mut snap) = SNAP.lock() {
                        *snap = (want, Some(part(&tree, done, max_depth, playouts, draws.map(|d| d.side))));
                    }
                }
                if mcts::STOP.load(Ordering::Relaxed) {
                    mcts::stop_now(mcts::BY_STOP);
                    break;
                }
                if tree.size() >= s.max_nodes {
                    mcts::stop_now(mcts::BY_NODES);
                    break;
                }
                if iterations.is_some_and(|target| done >= target) {
                    mcts::stop_now(mcts::BY_COUNT); // a fixed count that can be peeked at on the way (070)
                    break;
                }
                if iterations.is_none() && started.elapsed() >= budget {
                    mcts::stop_now(mcts::BY_BUDGET);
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
        let (depth, played) = iterate(battle, &mut tree, s, &mut rnd, draws.map(|d| (d, seed, done)))?;
        done += 1;
        playouts += u64::from(played);
        max_depth = max_depth.max(depth);
    }
    Ok(part(&tree, done, max_depth, playouts, draws.map(|d| d.side)))
}

/// Search the battle, which is not changed.
pub fn solve(battle: &Battle, s: &Settings, draws: Option<&Draws>) -> Result<Part, String> {
    if s.workers > 1 {
        return Err("the per-slot search runs one tree, with one worker".into());
    }
    let root = Node::rooted(battle, draws);
    if battle.winner.is_some() || root.sides.iter().all(Vec::is_empty) {
        return Ok(Part {
            slots: [Vec::new(), Vec::new()],
            cells: Map::default(),
            visits: 0,
            sum_v: result(battle),
            iterations: 0,
            nodes: 1,
            max_depth: 0,
            playouts: 0,
            drawn: None,
        });
    }
    let seed = u64::try_from((i128::from(s.seed) * 1_000_003).unsigned_abs()).map_err(|_| "the search seed is too large".to_string())?;
    if s.until_stopped {
        if let Ok(mut snap) = SNAP.lock() {
            *snap = (0, None);
        }
    }
    LIVE.store(true, Ordering::SeqCst);
    mcts::BEGUN.store(true, Ordering::SeqCst);
    grow(battle, s, s.iterations, seed, draws)
}

/// The search as it stands, for peek number `id`: waits for the worker to deposit its root at its next iteration
/// boundary. None when the search has ended (the caller then reads the final reply).
pub fn peek(id: u64) -> Option<Part> {
    let waited = Instant::now();
    loop {
        let begun = mcts::BEGUN.load(Ordering::SeqCst);
        if mcts::ENDED.load(Ordering::SeqCst) || (begun && !LIVE.load(Ordering::SeqCst)) {
            return None;
        }
        if begun {
            if let Ok(snap) = SNAP.lock() {
                if snap.0 >= id {
                    return snap.1.clone();
                }
            }
        }
        if waited.elapsed() > Duration::from_secs(10) {
            return None;
        }
        std::thread::sleep(Duration::from_micros(200));
    }
}

// ---- the reply ----

/// One side's pairs: every legal pick of its slots together, each with its share of the side's mix (the slots'
/// mixes multiplied, over the legal pairs), as (the option numbers, the share).
fn pairs(slots: &[SlotStats]) -> Vec<([u8; 2], f64)> {
    let mixes: Vec<Vec<f64>> = slots.iter().map(mix).collect();
    let mut out: Vec<([u8; 2], f64)> = Vec::new();
    let sizes: Vec<usize> = slots.iter().map(|s| s.options.len()).collect();
    let mut at = vec![0usize; slots.len()];
    loop {
        let combo: Vec<&Choice> = at.iter().enumerate().map(|(k, a)| &slots[k].options[*a]).collect();
        let switches: Vec<usize> = combo.iter().filter_map(|c| if let Choice::Switch { to, .. } = c { Some(*to) } else { None }).collect();
        let twice = switches.iter().enumerate().any(|(i, to)| switches[..i].contains(to));
        let megas = combo.iter().filter(|c| matches!(c, Choice::Move { mega: true, .. })).count();
        if !twice && megas <= 1 {
            let mut picks = [NONE; 2];
            let mut p = 1.0;
            for (k, a) in at.iter().enumerate() {
                picks[k] = *a as u8;
                p *= mixes[k][*a];
            }
            out.push((picks, p));
        }
        // the next combination, the last slot fastest
        let mut k = slots.len();
        loop {
            if k == 0 {
                let total: f64 = out.iter().map(|(_, p)| p).sum();
                if total > 0.0 {
                    out.iter_mut().for_each(|(_, p)| *p /= total);
                }
                return out;
            }
            k -= 1;
            at[k] += 1;
            if at[k] < sizes[k] {
                break;
            }
            at[k] = 0;
        }
    }
}

/// A slot's mix: its summed strategy as shares.
fn mix(st: &SlotStats) -> Vec<f64> {
    let total: f64 = st.strategy.iter().sum();
    if total > 0.0 {
        st.strategy.iter().map(|p| p / total).collect()
    } else {
        vec![1.0 / st.options.len() as f64; st.options.len()]
    }
}

/// The result line. `reason`: how it ended in stop mode ("peek" for a snapshot of a search still running).
pub fn line(found: &Part, seconds: f64, reason: Option<&str>) -> Json {
    let int = |n: u64| Json::Int(n as i64);
    let numbers = |v: &[f64]| Json::Arr(v.iter().map(|n| Json::Num(*n)).collect());
    let slots = Json::Arr(
        found
            .slots
            .iter()
            .enumerate()
            .map(|(side_no, side)| {
                Json::Arr(
                    side.iter()
                        .map(|st| {
                            let tried = |i: usize| if st.n[i] != 0 { Json::Num(st.total[i] / st.n[i] as f64) } else { Json::Null };
                            let mut fields = vec![
                                ("slot".into(), Json::Int(st.slot as i64)),
                                ("options".into(), Json::Arr(st.options.iter().map(choice_json).collect())),
                                ("mix".into(), numbers(&mix(st))),
                                ("n".into(), Json::Arr(st.n.iter().map(|n| int(*n)).collect())),
                                ("mean".into(), Json::Arr((0..st.options.len()).map(tried).collect())),
                            ];
                            if found.drawn == Some(side_no) {
                                let share = |h: &u64| Json::Num(if found.iterations != 0 { *h as f64 / found.iterations as f64 } else { 0.0 });
                                fields.push(("in_set".into(), Json::Arr(st.held.iter().map(share).collect())));
                            }
                            Json::Obj(fields)
                        })
                        .collect(),
                )
            })
            .collect(),
    );
    let sides = [pairs(&found.slots[0]), pairs(&found.slots[1])];
    let key = |picks: &[u8; 2]| u16::from(picks[0]) << 8 | u16::from(picks[1]);
    let at: [Map<u16, usize>; 2] = [0, 1].map(|s| sides[s].iter().enumerate().map(|(i, (picks, _))| (key(picks), i)).collect());
    let mut tried: [Vec<(u64, f64)>; 2] = [vec![(0, 0.0); sides[0].len()], vec![(0, 0.0); sides[1].len()]];
    let mut cells: Vec<(usize, usize, u64, f64)> = Vec::new();
    let mut entries: Vec<(&u32, &(u64, f64))> = found.cells.iter().collect();
    entries.sort_by_key(|(packed, _)| **packed); // a fixed order, so the sums are the same every time
    for (packed, (n, total)) in entries {
        let (r, c) = (at[0].get(&((packed >> 16) as u16)), at[1].get(&(*packed as u16)));
        if let (Some(r), Some(c)) = (r, c) {
            tried[0][*r].0 += n;
            tried[0][*r].1 += total;
            tried[1][*c].0 += n;
            tried[1][*c].1 += total;
            cells.push((*r, *c, *n, *total));
        }
    }
    let rows = |side: usize| {
        Json::Arr(
            sides[side]
                .iter()
                .zip(&tried[side])
                .map(|((picks, p), (n, total))| {
                    let combo = picks.iter().filter(|a| **a != NONE).map(|a| int(u64::from(*a))).collect();
                    Json::Obj(vec![
                        ("combo".into(), Json::Arr(combo)),
                        ("p".into(), Json::Num(*p)),
                        ("n".into(), int(*n)),
                        ("total".into(), Json::Num(*total)),
                    ])
                })
                .collect(),
        )
    };
    let value = found.value();
    let mut out = vec![
        ("engine", Json::Str("slot".into())),
        ("value", Json::Num(value)),
        ("slots", slots),
        ("rows", rows(0)),
        ("cols", rows(1)),
        (
            "cells",
            Json::Arr(
                cells
                    .iter()
                    .map(|(r, c, n, total)| Json::Arr(vec![int(*r as u64), int(*c as u64), int(*n), Json::Num(*total)]))
                    .collect(),
            ),
        ),
        ("iterations", int(found.iterations)),
        ("nodes", int(found.nodes as u64)),
        ("max_depth", int(found.max_depth as u64)),
        ("playouts", int(found.playouts)),
        ("seconds", Json::Num(seconds)),
    ];
    if let Some(reason) = reason {
        out.push(("stopped_by", Json::Str(reason.into())));
    }
    Json::Obj(out.into_iter().map(|(k, v)| (k.to_string(), v)).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn slot(slot: usize, switches: &[usize], strategy: &[f64]) -> SlotStats {
        let options = switches.iter().map(|to| Choice::Switch { side: 0, slot, to: *to }).collect();
        SlotStats { strategy: strategy.to_vec(), ..SlotStats::new(slot, options) }
    }

    #[test]
    fn two_slots_never_switch_to_the_same_pokemon() {
        let slots = [slot(0, &[2, 3], &[1.0, 1.0]), slot(1, &[2, 3], &[1.0, 1.0])];
        let all = pairs(&slots);
        let picks: Vec<[u8; 2]> = all.iter().map(|(p, _)| *p).collect();
        assert_eq!(picks, vec![[0, 1], [1, 0]]);
        assert!((all.iter().map(|(_, p)| p).sum::<f64>() - 1.0).abs() < 1e-12);
    }

    #[test]
    fn a_pairs_share_is_its_slots_mixes_multiplied() {
        let slots = [slot(0, &[2, 3], &[3.0, 1.0]), slot(1, &[4, 5], &[1.0, 1.0])];
        let all = pairs(&slots);
        assert_eq!(all.len(), 4);
        assert!((all[0].1 - 0.375).abs() < 1e-12); // 3/4 of the first slot, half of the second
        assert!((all[3].1 - 0.125).abs() < 1e-12);
    }

    #[test]
    fn a_side_with_no_slots_has_one_empty_pair() {
        assert_eq!(pairs(&[]).len(), 1);
    }

    #[test]
    fn regret_matching_plays_what_has_paid() {
        assert_eq!(strategy(&[0.0, 3.0, 1.0]), vec![0.0, 0.75, 0.25]);
        assert_eq!(strategy(&[-1.0, -2.0]), vec![0.5, 0.5]);
    }

    /// Search a one-turn game with a known answer, one slot a side: `pay[i][j]` is my mean result, met as a win or a
    /// loss. Returns each side's mix.
    fn learn(pay: &[Vec<f64>], iterations: usize, seed: u64) -> [Vec<f64>; 2] {
        let options = |side: usize, n: usize| (0..n).map(|to| Choice::Switch { side, slot: 0, to }).collect();
        let sides = [vec![SlotStats::new(0, options(0, pay.len()))], vec![SlotStats::new(0, options(1, pay[0].len()))]];
        let mut node = Node { sides, visits: 0, sum_v: 0.0 };
        let mut rnd = Random::new(seed);
        for _ in 0..iterations {
            let (mut picks, mut out) = ([[NONE; 2]; 2], Vec::new());
            node.pick(0.2, &mut rnd, &mut picks, &mut out, None);
            let p = pay[usize::from(picks[0][0])][usize::from(picks[1][0])];
            let v = if rnd.random() < (p + 1.0) / 2.0 { 1.0 } else { -1.0 };
            node.update(&picks, v, 0.2, None);
        }
        [mix(&node.sides[0][0]), mix(&node.sides[1][0])]
    }

    /// How far a pair of mixes is from equilibrium: what both sides could gain by best replying. 0 is exact.
    fn gap(pay: &[Vec<f64>], [x, y]: &[Vec<f64>; 2]) -> f64 {
        let row = |i: usize| y.iter().enumerate().map(|(j, q)| q * pay[i][j]).sum::<f64>();
        let col = |j: usize| x.iter().enumerate().map(|(i, p)| p * pay[i][j]).sum::<f64>();
        (0..x.len()).map(row).fold(f64::MIN, f64::max) - (0..y.len()).map(col).fold(f64::MAX, f64::min)
    }

    #[test]
    fn it_solves_rock_paper_scissors() {
        let pay = vec![vec![0.0, -1.0, 1.0], vec![1.0, 0.0, -1.0], vec![-1.0, 1.0, 0.0]];
        for seed in 1..=5 {
            let found = learn(&pay, 50_000, seed);
            println!("rps seed {seed}: gap {:.3} mixes {found:.3?}", gap(&pay, &found));
            assert!(gap(&pay, &found) < 0.15, "seed {seed}: {found:?}");
        }
    }

    #[test]
    fn it_comes_near_equilibrium_in_random_games() {
        let mut rnd = Random::new(5);
        for size in [5, 12] {
            let gaps: Vec<f64> = (0..10)
                .map(|k| {
                    let pay: Vec<Vec<f64>> = (0..size).map(|_| (0..size).map(|_| rnd.random() * 2.0 - 1.0).collect()).collect();
                    gap(&pay, &learn(&pay, 50_000, k))
                })
                .collect();
            let mean = gaps.iter().sum::<f64>() / gaps.len() as f64;
            println!("random {size}x{size}: mean gap {mean:.3}");
            assert!(mean < 0.2, "{size} options: {gaps:?}");
        }
    }
}
