//! The team-preview search (spec 017): which four of its six the engine brings, which two lead and which of the other two
//! comes in first. Each side has a list of brings (sent in by the caller, so there is one definition of them); the search
//! learns a mix over its brings against a mix over mine by regret matching, playing each pairing out from its opening.
//! Rust only (constitution 2): the same seed and count give the same result.

use std::cell::Cell;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{mpsc, Mutex};
use std::time::{Duration, Instant};

use crate::game::{self, battle_of, build_mon};
use crate::json::Json;
use crate::mcts::{playout, Policy, Settings, ENDED, STOP};
use crate::rng::Random;
use crate::slot::{self, strategy};
use crate::state::Mon;

const EXPLORE: f64 = 0.2;

/// Stop mode: this process runs a preview search, so a peek asks this file and not the turn search.
pub static RUNNING: AtomicBool = AtomicBool::new(false);
/// A peek waits for the search to leave its result so far here, between two games.
static WANTED: AtomicBool = AtomicBool::new(false);
static LEFT: Mutex<Option<Json>> = Mutex::new(None);

/// A peek's line: the search as it stands. None once it has ended, whose final reply answers the peek.
pub fn peek() -> Option<Json> {
    WANTED.store(true, Ordering::SeqCst);
    loop {
        if let Some(line) = LEFT.lock().ok()?.take() {
            return Some(line);
        }
        if ENDED.load(Ordering::SeqCst) {
            return None;
        }
        std::thread::sleep(Duration::from_micros(200));
    }
}

/// What each bring of mine has come to against each of its, and the mix each side has learned.
struct Table {
    n: usize,
    m: usize,
    total: Vec<f64>,
    tries: Vec<u64>,
    regret: [Vec<f64>; 2],
    mix: [Vec<f64>; 2],
    visits: u64,
    sum_v: f64,
}

impl Table {
    fn new(n: usize, m: usize) -> Self {
        let each = || [vec![0.0; n], vec![0.0; m]];
        Table { n, m, total: vec![0.0; n * m], tries: vec![0; n * m], regret: each(), mix: each(), visits: 0, sum_v: 0.0 }
    }

    /// A bring for a side: drawn from its strategy, with a share EXPLORE drawn evenly.
    fn pick(&mut self, side: usize, rnd: &mut Random) -> usize {
        let strat = strategy(&self.regret[side]);
        for (s, p) in self.mix[side].iter_mut().zip(&strat) {
            *s += p;
        }
        let weights: Vec<f64> = strat.iter().map(|p| chance(*p, strat.len())).collect();
        let x = rnd.random() * weights.iter().sum::<f64>();
        let mut acc = 0.0;
        for (k, w) in weights.iter().enumerate() {
            acc += w;
            if x < acc {
                return k;
            }
        }
        weights.len() - 1
    }

    /// Learn from one game. Each side compares its brings on their averages against the bring the other side played, and
    /// regrets each against what its own strategy is worth there. A bring is often played only to explore: the lesson is
    /// weighed by how much of its chance was the strategy's, so neither side learns to beat a random bring (067).
    fn learn(&mut self, i: usize, j: usize, v: f64) {
        let at = i * self.m + j;
        self.total[at] += v;
        self.tries[at] += 1;
        self.visits += 1;
        self.sum_v += v;
        let base = self.sum_v / self.visits as f64;
        let mean = |a: usize, c: usize| {
            let at = a * self.m + c;
            if self.tries[at] != 0 { self.total[at] / self.tries[at] as f64 } else { base }
        };
        let worth = [(0..self.n).map(|a| mean(a, j)).collect::<Vec<f64>>(), (0..self.m).map(|c| mean(i, c)).collect()];
        let strat = [strategy(&self.regret[0]), strategy(&self.regret[1])];
        let meant = |side: usize, k: usize| strat[side][k] / chance(strat[side][k], strat[side].len());
        let weight = [meant(1, j), meant(0, i)];
        for side in 0..2 {
            let now: f64 = strat[side].iter().zip(&worth[side]).map(|(p, w)| p * w).sum();
            let sign = if side == 0 { weight[0] } else { -weight[1] };
            for (r, w) in self.regret[side].iter_mut().zip(&worth[side]) {
                *r += sign * (w - now);
            }
        }
    }

    /// A side's brings: each one's share of the mix, how often it was played and what it came to, and its worth: my mean
    /// result with it against the other side's mix.
    fn shares(&self, side: usize) -> Json {
        let (own, other) = (&self.mix[side], &self.mix[1 - side]);
        let (all, others) = (own.iter().sum::<f64>(), other.iter().sum::<f64>());
        let base = if self.visits != 0 { self.sum_v / self.visits as f64 } else { 0.0 };
        let share = |k: usize| {
            let (mut count, mut sum, mut worth) = (0u64, 0.0, 0.0);
            for (o, weight) in other.iter().enumerate() {
                let at = if side == 0 { k * self.m + o } else { o * self.m + k };
                count += self.tries[at];
                sum += self.total[at];
                worth += weight * if self.tries[at] != 0 { self.total[at] / self.tries[at] as f64 } else { base };
            }
            Json::Obj(vec![
                ("p".into(), Json::Num(if all > 0.0 { own[k] / all } else { 1.0 / own.len() as f64 })),
                ("n".into(), Json::Int(count as i64)),
                ("total".into(), Json::Num(sum)),
                ("worth".into(), Json::Num(if others > 0.0 { worth / others } else { base })),
            ])
        };
        Json::Arr((0..own.len()).map(share).collect())
    }

    fn line(&self, done: u64, seconds: f64, peek: bool) -> Json {
        let mut out = vec![
            ("engine".into(), Json::Str("preview".into())),
            ("value".into(), Json::Num(if self.visits != 0 { self.sum_v / self.visits as f64 } else { 0.0 })),
            ("rows".into(), self.shares(0)),
            ("cols".into(), self.shares(1)),
            ("iterations".into(), Json::Int(done as i64)),
            ("seconds".into(), Json::Num(seconds)),
        ];
        if peek {
            out.push(("stopped_by".into(), Json::Str("peek".into())));
        }
        Json::Obj(out)
    }
}

/// How likely a bring is to be played, given its share of the strategy.
fn chance(p: f64, count: usize) -> f64 {
    (1.0 - EXPLORE) * p + EXPLORE / count as f64
}

fn brings(item: &Json, side: usize) -> Result<Vec<Vec<usize>>, String> {
    let all = item.some("brings").and_then(Json::as_arr).filter(|a| a.len() == 2).ok_or("brings is a list of two lists")?;
    all[side]
        .as_arr()
        .ok_or("a side's brings is a list")?
        .iter()
        .map(|b| {
            b.as_arr()
                .ok_or("a bring is a list")?
                .iter()
                .map(|i| i.as_i64().and_then(|i| usize::try_from(i).ok()).ok_or_else(|| "a bring is team indexes".to_string()))
                .collect()
        })
        .collect()
}

/// Play one pairing out from its opening by quick moves, and learn from it.
fn quick_game(mons: &[Vec<Mon>], lists: &[Vec<Vec<usize>>; 2], table: &mut Table, rnd: &mut Random) -> Result<(), String> {
    let i = table.pick(0, rnd);
    let j = table.pick(1, rnd);
    let team = |side: usize, which: usize| -> Vec<Mon> { lists[side][which].iter().map(|k| mons[side][*k].clone()).collect() };
    let game_seed = u64::from(rnd.getrandbits(32));
    let mut b = battle_of([team(0, i), team(1, j)], game_seed);
    game::start(&mut b, game_seed as i64)?;
    let v = playout(&mut b, Policy::Greedy, rnd)?;
    table.learn(i, j, v);
    Ok(())
}

/// One reply line, and how many iterations it took.
pub fn run(item: &Json) -> Result<(Json, u64), String> {
    let started = Instant::now();
    let teams = item.some("teams").and_then(Json::as_arr).filter(|t| t.len() == 2).ok_or("preview needs two teams")?;
    let mut mons: Vec<Vec<Mon>> = Vec::new();
    for (side, team) in teams.iter().enumerate() {
        mons.push(team.as_arr().ok_or("a team is a list")?.iter().map(|spec| build_mon(spec, side)).collect::<Result<_, _>>()?);
    }
    let lists = [brings(item, 0)?, brings(item, 1)?];
    for (side, list) in lists.iter().enumerate() {
        if list.is_empty() || list.iter().flatten().any(|i| *i >= mons[side].len()) {
            return Err("a bring names a Pokémon the team doesn't have".into());
        }
    }
    let iterations = match item.some("iterations") {
        None | Some(Json::Null) => None,
        Some(v) => Some(u64::try_from(v.as_i64().ok_or("iterations is a whole number")?).map_err(|_| "iterations can't be negative")?),
    };
    let budget = Duration::from_secs_f64(item.some("budget").and_then(Json::as_f64).unwrap_or(60.0));
    let seed = item.some("mcts_seed").and_then(Json::as_i64).unwrap_or(0);
    let until_stopped = item.some("until_stopped").and_then(Json::as_bool) == Some(true);
    let limits = Limits { started, iterations, budget, until_stopped };
    match item.some("judge").and_then(Json::as_str) {
        Some("search") => return judge(&mons, &lists, seed, &limits),
        Some("grow") => return grow(&mons, &lists, seed, &limits),
        _ => {}
    }
    let mut rnd = Random::new(u64::try_from((i128::from(seed) * 1_000_003).unsigned_abs()).map_err(|_| "seed too large")?);
    let mut table = Table::new(lists[0].len(), lists[1].len());
    let mut done = 0u64;
    loop {
        if until_stopped && done >= 1 && STOP.load(Ordering::Relaxed) {
            break; // the same numbers as a search of this many games
        }
        match iterations {
            Some(target) if done >= target => break,
            None if done >= 1 && started.elapsed() >= budget => break,
            _ => {}
        }
        quick_game(&mons, &lists, &mut table, &mut rnd)?;
        done += 1;
        limits.leave(|| table.line(done, limits.seconds(), true));
    }
    Ok((table.line(done, started.elapsed().as_secs_f64(), false), done))
}

/// Judging by short searches (071): every pairing is searched from its opening this long, then again longer. The last
/// search of a pairing is its verdict.
const PASSES: [u64; 5] = [300, 1000, 3000, 10_000, 30_000];
/// How many of those passes: with my pair known there are only 15 pairings, so there is time for all of them (072).
const FEW: usize = 15;
const SHORT: usize = 3;
const JUDGES: usize = 4;
/// Turns of regret matching on the finished table, to find both sides' mixes.
const SETTLE: u32 = 4000;

/// One short search to do: which it is, counted from 0 (its seed), its pass, and the pairing.
#[derive(Clone, Copy)]
struct Job {
    k: u64,
    pass: usize,
    i: usize,
    j: usize,
}

/// When a preview search by short searches ends.
#[derive(Clone, Copy)]
struct Limits {
    started: Instant,
    iterations: Option<u64>,
    budget: Duration,
    until_stopped: bool,
}

impl Limits {
    fn over(&self) -> bool {
        self.until_stopped && STOP.load(Ordering::Relaxed) || self.iterations.is_none() && self.started.elapsed() >= self.budget
    }
    fn seconds(&self) -> f64 {
        self.started.elapsed().as_secs_f64()
    }
    /// Answer a waiting peek with `line`.
    fn leave(&self, line: impl FnOnce() -> Json) {
        if self.until_stopped && WANTED.swap(false, Ordering::Relaxed) {
            if let Ok(mut left) = LEFT.lock() {
                *left = Some(line());
            }
        }
    }
}

/// A pairing's verdict: the pass that gave it, and my result.
type Verdict = Option<(usize, f64)>;

/// A short search of one pairing.
fn short(mons: &[Vec<Mon>], lists: &[Vec<Vec<usize>>; 2], seed: i64, job: Job) -> Result<f64, String> {
    let team = |side: usize, which: usize| -> Vec<Mon> { lists[side][which].iter().map(|k| mons[side][*k].clone()).collect() };
    let game_seed = (i128::from(seed) * 1_000_003 + i128::from(job.k)).unsigned_abs() as u32;
    let mut b = battle_of([team(0, job.i), team(1, job.j)], u64::from(game_seed));
    game::start(&mut b, i64::from(game_seed))?;
    let set = Settings {
        budget: 0.0,
        iterations: Some(PASSES[job.pass]),
        policy: Policy::Random,
        seed: i64::from(game_seed),
        explore: EXPLORE,
        workers: 1,
        until_stopped: false,
        max_nodes: usize::MAX,
    };
    Ok(slot::solve(&b, &set, None)?.value())
}

/// Do these searches on a few threads, and keep each verdict in the table of `m` columns. `beat` hears the table and how
/// many are done after each. They are handed out in order, and every one handed out is waited for, so what is done is
/// always the first so many. Returns how many.
fn hand_out(
    jobs: &[Job],
    verdicts: &mut [Verdict],
    m: usize,
    limits: &Limits,
    one: &(dyn Fn(Job) -> Result<f64, String> + Sync),
    mut beat: impl FnMut(&[Verdict], usize),
) -> Result<usize, String> {
    let (mut done, mut failed) = (0usize, None);
    let (next, halt) = (AtomicU64::new(0), AtomicBool::new(false));
    let (tell, told) = mpsc::channel::<(Job, Result<f64, String>)>();
    std::thread::scope(|scope| {
        for _ in 0..JUDGES {
            let (tell, next, halt) = (tell.clone(), &next, &halt);
            scope.spawn(move || {
                while !halt.load(Ordering::SeqCst) {
                    let Some(job) = jobs.get(next.fetch_add(1, Ordering::SeqCst) as usize) else { break };
                    if tell.send((*job, one(*job))).is_err() {
                        break;
                    }
                }
            });
        }
        drop(tell);
        loop {
            match told.recv_timeout(Duration::from_millis(2)) {
                Ok((job, Ok(v))) => {
                    let cell = &mut verdicts[job.i * m + job.j];
                    if cell.is_none_or(|(was, _)| was < job.pass) {
                        *cell = Some((job.pass, v));
                    }
                    done += 1;
                }
                Ok((_, Err(e))) => {
                    failed = Some(e);
                    halt.store(true, Ordering::SeqCst);
                }
                Err(mpsc::RecvTimeoutError::Timeout) => {}
                Err(mpsc::RecvTimeoutError::Disconnected) => break, // every search handed out has come back
            }
            if (done >= 1 || jobs[0].k > 0) && limits.over() {
                halt.store(true, Ordering::SeqCst);
            }
            beat(verdicts, done);
        }
    });
    failed.map_or(Ok(done), Err)
}

/// The preview search by short turn searches instead of quick games, for lists short enough to try every pairing.
/// `iterations` counts searches. They are handed out in one order and each has its own seed, so a run stopped after N of
/// them, by however many threads, is what a run of N gives.
fn judge(mons: &[Vec<Mon>], lists: &[Vec<Vec<usize>>; 2], seed: i64, limits: &Limits) -> Result<(Json, u64), String> {
    let (n, m) = (lists[0].len(), lists[1].len());
    let passes = if n * m <= FEW { PASSES.len() } else { SHORT };
    let (round, all) = ((n * m) as u64, (n * m * passes) as u64);
    let count = limits.iterations.map_or(all, |target| target.clamp(1, all));
    // the k-th search: its pass, and the pairing. Each stretch of n searches meets every bring of mine once
    let plan = |k: u64| {
        let (pass, at) = ((k / round) as usize, (k % round) as usize);
        Job { k, pass, i: at % n, j: (at % n + at / n) % m }
    };
    let jobs: Vec<Job> = (0..count).map(plan).collect();
    let work: u64 = jobs.iter().map(|job| PASSES[job.pass]).sum();
    let seats = [(0..n).collect::<Vec<_>>(), (0..m).collect()];
    let mut verdicts: Vec<Verdict> = vec![None; n * m];
    let line = |verdicts: &[Verdict], done: usize, part: f64, peek: bool| {
        let mut line = judged(verdicts, n, m, &seats).line(done as u64, limits.seconds(), peek);
        put(&mut line, "of", Json::Int(count as i64));
        put(&mut line, "part", Json::Num(part));
        line
    };
    let done = hand_out(&jobs, &mut verdicts, m, limits, &|job| short(mons, lists, seed, job), |verdicts, done| {
        if done >= 1 {
            let spent: u64 = jobs[..done].iter().map(|job| PASSES[job.pass]).sum();
            limits.leave(|| line(verdicts, done, spent as f64 / work as f64, true));
        }
    })?;
    Ok((line(&verdicts, done, 1.0, false), done as u64))
}

fn put(line: &mut Json, key: &str, value: Json) {
    if let Json::Obj(fields) = line {
        fields.push((key.into(), value));
    }
}

/// Both sides' best mixes on the verdicts among the brings `seats` names; the others have no share. A pairing of theirs
/// not yet searched counts as the mean.
fn judged(verdicts: &[Verdict], n: usize, m: usize, seats: &[Vec<usize>; 2]) -> Table {
    let (rows, cols) = (&seats[0], &seats[1]);
    let cells = || rows.iter().flat_map(|i| cols.iter().map(move |j| i * m + j));
    let known: Vec<f64> = cells().filter_map(|at| verdicts[at]).map(|(_, v)| v).collect();
    let mean = known.iter().sum::<f64>() / known.len().max(1) as f64;
    let pay: Vec<f64> = cells().map(|at| verdicts[at].map_or(mean, |(_, v)| v)).collect();
    let (found, value) = settle(&pay, rows.len(), cols.len());
    let mut table = Table::new(n, m);
    for (at, v) in cells().zip(pay) {
        (table.total[at], table.tries[at]) = (v, 1);
    }
    for side in 0..2 {
        for (k, p) in seats[side].iter().zip(&found[side]) {
            table.mix[side][*k] = *p;
        }
    }
    table.visits = (n * m) as u64;
    table.sum_v = value * table.visits as f64;
    table
}

/// Judging when there are too many pairings to search them all (076): a shortlist a side, from this many quick games.
const QUICK: u64 = 40_000;
const SEATS: usize = 10;
/// A bring off the shortlist is tried against this many of the other side's likeliest, and this many a side may join.
const AGAINST: usize = 3;
const JOIN: usize = 5;
/// The pairings of this many of each side's likeliest are searched again for longer, one pass longer each time round.
const DEEPEN: usize = 6;

/// The preview search for lists too long to try every pairing: quick games choose a shortlist, its pairings are searched,
/// and brings off it that do better against the other side's mix join it, over and over. Ends by itself once nobody
/// joins and the likeliest pairings have had the longest pass.
fn grow(mons: &[Vec<Mon>], lists: &[Vec<Vec<usize>>; 2], seed: i64, limits: &Limits) -> Result<(Json, u64), String> {
    let mut rnd = Random::new(u64::try_from((i128::from(seed) * 1_000_003).unsigned_abs()).map_err(|_| "seed too large")?);
    let mut table = Table::new(lists[0].len(), lists[1].len());
    let quick = |table: &Table, peek: bool| {
        let mut line = table.line(0, limits.seconds(), peek);
        put(&mut line, "part", Json::Num(0.0));
        line
    };
    for _ in 0..QUICK {
        if limits.over() {
            return Ok((quick(&table, false), 0));
        }
        quick_game(mons, lists, &mut table, &mut rnd)?;
        limits.leave(|| quick(&table, true));
    }
    let seats = [0, 1].map(|side| likeliest(&table.mix[side], SEATS));
    widen(table.n, table.m, seats, limits, &|job| short(mons, lists, seed, job))
}

/// The `count` brings with the biggest shares, biggest first.
fn likeliest(mix: &[f64], count: usize) -> Vec<usize> {
    let mut all: Vec<usize> = (0..mix.len()).collect();
    all.sort_by(|a, b| mix[*b].total_cmp(&mix[*a]));
    all.truncate(count);
    all
}

/// `grow` from its shortlist on. Each step's searches are settled before it starts, so a count gives one answer.
fn widen(
    n: usize,
    m: usize,
    mut seats: [Vec<usize>; 2],
    limits: &Limits,
    one: &(dyn Fn(Job) -> Result<f64, String> + Sync),
) -> Result<(Json, u64), String> {
    let mut verdicts: Vec<Verdict> = vec![None; n * m];
    let mut done = 0u64;
    let widened = Cell::new(0i64); // how many times everyone off the list has been tried
    let line = |verdicts: &[Verdict], seats: &[Vec<usize>; 2], done: u64, peek: bool| {
        let mut line = judged(verdicts, n, m, seats).line(done, limits.seconds(), peek);
        let part = if peek { limits.iterations.map_or(0.0, |target| done as f64 / target.max(1) as f64) } else { 1.0 };
        put(&mut line, "part", Json::Num(part));
        put(&mut line, "widened", Json::Int(widened.get()));
        line
    };
    // search these pairings at a pass, those that haven't had it; false once the whole search is over
    let mut search = |cells: Vec<(usize, usize)>, pass: usize, seats: &[Vec<usize>; 2], verdicts: &mut Vec<Verdict>| {
        let mut jobs: Vec<Job> = Vec::new();
        for (i, j) in cells {
            if verdicts[i * m + j].is_none_or(|(was, _)| was < pass) {
                jobs.push(Job { k: done + jobs.len() as u64, pass, i, j });
            }
        }
        let left = limits.iterations.map_or(u64::MAX, |target| target.max(1) - done);
        let whole = jobs.len();
        jobs.truncate(usize::try_from(left).unwrap_or(usize::MAX));
        if jobs.is_empty() {
            return Ok::<_, String>(whole == 0);
        }
        let before = done;
        let did = hand_out(&jobs, verdicts, m, limits, one, |verdicts, more| {
            limits.leave(|| line(verdicts, seats, before + more as u64, true));
        })?;
        done += did as u64;
        Ok(did == whole)
    };
    let pairs = |rows: &[usize], cols: &[usize]| -> Vec<(usize, usize)> {
        rows.iter().flat_map(|i| cols.iter().map(move |j| (*i, *j))).collect()
    };
    let mut going = search(pairs(&seats[0], &seats[1]), 1, &seats, &mut verdicts)?;
    let mut deep = 2;
    while going {
        // try everyone off the list against the other side's likeliest
        let table = judged(&verdicts, n, m, &seats);
        let value = table.sum_v / table.visits as f64;
        let top = [likeliest(&table.mix[0], AGAINST), likeliest(&table.mix[1], AGAINST)];
        let off = [n, m].map(|count| (0..count).collect::<Vec<_>>());
        let off = [0, 1].map(|side| off[side].iter().copied().filter(|k| !seats[side].contains(k)).collect::<Vec<_>>());
        let mut tries = pairs(&off[0], &top[1]);
        tries.extend(pairs(&top[0], &off[1]));
        going = search(tries, 0, &seats, &mut verdicts)?;
        if !going {
            break;
        }
        // those that beat what the side has now join, the best first, once their pairings have been searched
        let mut wider = seats.clone();
        for side in 0..2 {
            let sign = if side == 0 { 1.0 } else { -1.0 };
            let weight = |o: &usize| table.mix[1 - side][*o];
            let all: f64 = top[1 - side].iter().map(weight).sum();
            let gain = |k: usize| {
                let cell = |o: usize| verdicts[if side == 0 { k * m + o } else { o * m + k }].map_or(value, |(_, v)| v);
                sign * (top[1 - side].iter().map(|o| weight(o) * cell(*o)).sum::<f64>() / all - value)
            };
            let mut better: Vec<(f64, usize)> = off[side].iter().map(|k| (gain(*k), *k)).filter(|(g, _)| *g > 0.0).collect();
            better.sort_by(|a, b| b.0.total_cmp(&a.0));
            wider[side].extend(better.iter().take(JOIN).map(|(_, k)| *k));
        }
        let joined = wider != seats;
        going = search(pairs(&wider[0], &wider[1]), 1, &seats, &mut verdicts)?;
        if !going {
            break;
        }
        seats = wider;
        widened.set(widened.get() + 1);
        let table = judged(&verdicts, n, m, &seats);
        let top = [0, 1].map(|side| likeliest(&table.mix[side], DEEPEN));
        going = search(pairs(&top[0], &top[1]), deep, &seats, &mut verdicts)?;
        if deep == PASSES.len() - 1 && !joined {
            break;
        }
        deep = (deep + 1).min(PASSES.len() - 1);
    }
    Ok((line(&verdicts, &seats, done, false), done))
}

/// Both sides' mixes on a table of my results, and its value: regret matching on the whole table at once, later turns
/// weighing more.
fn settle(pay: &[f64], n: usize, m: usize) -> ([Vec<f64>; 2], f64) {
    let mut regret = [vec![0.0f64; n], vec![0.0f64; m]];
    let mut mix = [vec![0.0f64; n], vec![0.0f64; m]];
    for t in 1..=SETTLE {
        let (p, q) = (strategy(&regret[0]), strategy(&regret[1]));
        let mine: Vec<f64> = (0..n).map(|i| (0..m).map(|j| pay[i * m + j] * q[j]).sum()).collect();
        let theirs: Vec<f64> = (0..m).map(|j| (0..n).map(|i| pay[i * m + j] * p[i]).sum()).collect();
        let value: f64 = mine.iter().zip(&p).map(|(w, p)| w * p).sum();
        for i in 0..n {
            regret[0][i] = (regret[0][i] + mine[i] - value).max(0.0);
            mix[0][i] += f64::from(t) * p[i];
        }
        for j in 0..m {
            regret[1][j] = (regret[1][j] + value - theirs[j]).max(0.0);
            mix[1][j] += f64::from(t) * q[j];
        }
    }
    let whole = |side: usize| mix[side].iter().sum::<f64>();
    let value = (0..n).flat_map(|i| (0..m).map(move |j| (i, j))).map(|(i, j)| mix[0][i] * mix[1][j] * pay[i * m + j]).sum::<f64>();
    let value = value / (whole(0) * whole(1));
    (mix, value)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// How far the learned mixes are from equilibrium in a game with known results: what both sides could gain by best
    /// replying. 0 is exact.
    fn gap(pay: &[Vec<f64>], iterations: usize, rnd: &mut Random) -> f64 {
        let (n, m) = (pay.len(), pay[0].len());
        let mut table = Table::new(n, m);
        for _ in 0..iterations {
            let (i, j) = (table.pick(0, rnd), table.pick(1, rnd));
            let v = if rnd.random() < f64::midpoint(pay[i][j], 1.0) { 1.0 } else { -1.0 };
            table.learn(i, j, v);
        }
        let share = |side: usize, k: usize| table.mix[side][k] / table.mix[side].iter().sum::<f64>();
        let row = |i: usize| (0..m).map(|j| share(1, j) * pay[i][j]).sum::<f64>();
        let col = |j: usize| (0..n).map(|i| share(0, i) * pay[i][j]).sum::<f64>();
        (0..n).map(row).fold(f64::MIN, f64::max) - (0..m).map(col).fold(f64::MAX, f64::min)
    }

    #[test]
    fn settling_finds_the_best_mix_of_a_whole_table() {
        let rps = [0.0, -1.0, 1.0, 1.0, 0.0, -1.0, -1.0, 1.0, 0.0];
        let (mix, value) = settle(&rps, 3, 3);
        let all: f64 = mix[0].iter().sum();
        assert!(mix[0].iter().all(|p| (p / all - 1.0 / 3.0).abs() < 0.01) && value.abs() < 0.01);
        let (mix, value) = settle(&[0.5, 0.2, 0.9, 0.3], 2, 2); // my second is best into each; they answer it with their second
        assert!(value > 0.299 && value < 0.301 && mix[0][1] > mix[0][0] * 100.0);
    }

    /// Results where each bring has a strength, with a little of its own for each pairing.
    fn made_up(n: usize, strong: usize) -> impl Fn(Job) -> Result<f64, String> + Sync {
        move |job| {
            let of = |k: usize| if k == strong { 0.6 } else { (k * 7 % n) as f64 / n as f64 * 0.3 };
            Ok(of(job.i) - (job.j * 11 % n) as f64 / n as f64 * 0.3 + ((job.i * 31 + job.j * 17) % 10) as f64 * 0.005)
        }
    }

    fn widened(iterations: Option<u64>) -> (Json, u64) {
        let limits = Limits { started: Instant::now(), iterations, budget: Duration::from_secs(60), until_stopped: false };
        widen(40, 40, [(0..10).collect(), (0..10).collect()], &limits, &made_up(40, 33)).unwrap()
    }

    fn share(line: &Json, k: usize) -> f64 {
        line.some("rows").and_then(Json::as_arr).unwrap()[k].some("p").and_then(Json::as_f64).unwrap()
    }

    #[test]
    fn a_strong_bring_off_the_shortlist_joins_it() {
        let (line, done) = widened(None);
        assert!(share(&line, 33) > 0.99, "share {}", share(&line, 33));
        assert!(done < 40 * 40, "{done} searches"); // it ends by itself, having searched fewer than every pairing
        assert!(share(&widened(Some(50)).0, 33) == 0.0); // not tried yet
    }

    #[test]
    fn widening_stops_at_its_count_with_one_answer() {
        for count in [1, 50, 100, 150, 300, 420] {
            let (a, b) = (widened(Some(count)), widened(Some(count)));
            assert_eq!((a.1, b.1), (count, count));
            assert!((0..40).all(|k| share(&a.0, k).to_bits() == share(&b.0, k).to_bits()));
        }
    }

    #[test]
    fn exploring_does_not_bend_the_mix() {
        let mut rnd = Random::new(5);
        let mut pay = || (0..15).map(|_| (0..15).map(|_| 2.0 * rnd.random() - 1.0).collect()).collect::<Vec<Vec<f64>>>();
        let games: Vec<_> = (0..8).map(|_| pay()).collect();
        let mean = games.iter().map(|g| gap(g, 200_000, &mut rnd)).sum::<f64>() / 8.0;
        println!("15 by 15: gap {mean:.3}");
        assert!(mean < 0.05, "gap {mean:.3}");
    }
}
