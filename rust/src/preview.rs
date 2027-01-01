//! The team-preview search (spec 017): which four of its six the engine brings, which two lead and which of the other two
//! comes in first. Each side has a list of brings (sent in by the caller, so there is one definition of them); the search
//! learns a mix over its brings against a mix over mine by regret matching, playing each pairing out from its opening.
//! Rust only (constitution 2): the same seed and count give the same result.

use std::time::{Duration, Instant};

use crate::game::{self, battle_of, build_mon};
use crate::json::Json;
use crate::mcts::{playout, Policy};
use crate::rng::Random;
use crate::slot::strategy;
use crate::state::Mon;

const EXPLORE: f64 = 0.2;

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
    let mut rnd = Random::new(u64::try_from((i128::from(seed) * 1_000_003).unsigned_abs()).map_err(|_| "seed too large")?);
    let (n, m) = (lists[0].len(), lists[1].len());
    let mut table = Table::new(n, m);
    let mut done = 0u64;
    loop {
        match iterations {
            Some(target) if done >= target => break,
            None if done >= 1 && started.elapsed() >= budget => break,
            _ => {}
        }
        let i = table.pick(0, &mut rnd);
        let j = table.pick(1, &mut rnd);
        let team = |side: usize, which: usize| -> Vec<Mon> { lists[side][which].iter().map(|k| mons[side][*k].clone()).collect() };
        let game_seed = u64::from(rnd.getrandbits(32));
        let mut b = battle_of([team(0, i), team(1, j)], game_seed);
        game::start(&mut b, game_seed as i64)?;
        let v = playout(&mut b, Policy::Greedy, &mut rnd)?;
        done += 1;
        table.learn(i, j, v);
    }
    let Table { total, tries, mix, visits, sum_v, .. } = table;
    let shares = |side: usize, len: usize| -> Json {
        let all: f64 = mix[side].iter().sum();
        Json::Arr(
            (0..len)
                .map(|k| {
                    let (count, sum) = if side == 0 {
                        (0..m).fold((0u64, 0.0), |(c, s), j| (c + tries[k * m + j], s + total[k * m + j]))
                    } else {
                        (0..n).fold((0u64, 0.0), |(c, s), i| (c + tries[i * m + k], s + total[i * m + k]))
                    };
                    Json::Obj(vec![
                        ("p".into(), Json::Num(if all > 0.0 { mix[side][k] / all } else { 1.0 / len as f64 })),
                        ("n".into(), Json::Int(count as i64)),
                        ("total".into(), Json::Num(sum)),
                    ])
                })
                .collect(),
        )
    };
    let seconds = started.elapsed().as_secs_f64();
    let line = Json::Obj(vec![
        ("engine".into(), Json::Str("preview".into())),
        ("value".into(), Json::Num(if visits != 0 { sum_v / visits as f64 } else { 0.0 })),
        ("rows".into(), shares(0, n)),
        ("cols".into(), shares(1, m)),
        ("iterations".into(), Json::Int(done as i64)),
        ("seconds".into(), Json::Num(seconds)),
    ]);
    Ok((line, done))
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
    fn exploring_does_not_bend_the_mix() {
        let mut rnd = Random::new(5);
        let mut pay = || (0..15).map(|_| (0..15).map(|_| 2.0 * rnd.random() - 1.0).collect()).collect::<Vec<Vec<f64>>>();
        let games: Vec<_> = (0..8).map(|_| pay()).collect();
        let mean = games.iter().map(|g| gap(g, 200_000, &mut rnd)).sum::<f64>() / 8.0;
        println!("15 by 15: gap {mean:.3}");
        assert!(mean < 0.05, "gap {mean:.3}");
    }
}
