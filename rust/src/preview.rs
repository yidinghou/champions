//! The team-preview search (spec 017): which four of its six the engine brings, which two lead and which of the other two
//! comes in first. Each side has a list of brings (sent in by the caller, so there is one definition of them); the search
//! learns a mix over its brings against a mix over mine by regret matching, playing each pairing out from its opening.
//! Rust only (constitution 2): the same seed and count give the same result.

use std::time::{Duration, Instant};

use crate::game::{self, battle_of, build_mon};
use crate::json::Json;
use crate::mcts::{playout, Policy};
use crate::rng::Random;
use crate::state::Mon;

const EXPLORE: f64 = 0.2;

fn strategy(regret: &[f64]) -> Vec<f64> {
    let positive: Vec<f64> = regret.iter().map(|r| r.max(0.0)).collect();
    let total: f64 = positive.iter().sum();
    if total > 0.0 {
        positive.iter().map(|p| p / total).collect()
    } else {
        vec![1.0 / regret.len() as f64; regret.len()]
    }
}

fn pick(regret: &[f64], sum: &mut [f64], rnd: &mut Random) -> usize {
    let strat = strategy(regret);
    for (s, p) in sum.iter_mut().zip(&strat) {
        *s += p;
    }
    let even = EXPLORE / strat.len() as f64;
    let weights: Vec<f64> = strat.iter().map(|p| (1.0 - EXPLORE) * p + even).collect();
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
    let (mut total, mut tries) = (vec![0.0f64; n * m], vec![0u64; n * m]);
    let mut regret = [vec![0.0f64; n], vec![0.0f64; m]];
    let mut mix = [vec![0.0f64; n], vec![0.0f64; m]];
    let (mut visits, mut sum_v, mut done) = (0u64, 0.0f64, 0u64);
    loop {
        match iterations {
            Some(target) if done >= target => break,
            None if done >= 1 && started.elapsed() >= budget => break,
            _ => {}
        }
        let i = pick(&regret[0], &mut mix[0], &mut rnd);
        let j = pick(&regret[1], &mut mix[1], &mut rnd);
        let team = |side: usize, which: usize| -> Vec<Mon> { lists[side][which].iter().map(|k| mons[side][*k].clone()).collect() };
        let game_seed = u64::from(rnd.getrandbits(32));
        let mut b = battle_of([team(0, i), team(1, j)], game_seed);
        game::start(&mut b, game_seed as i64)?;
        let v = playout(&mut b, Policy::Greedy, &mut rnd)?;
        done += 1;
        let at = i * m + j;
        total[at] += v;
        tries[at] += 1;
        visits += 1;
        sum_v += v;
        let base = sum_v / visits as f64;
        let mean = |a: usize, c: usize| if tries[a * m + c] != 0 { total[a * m + c] / tries[a * m + c] as f64 } else { base };
        let here = mean(i, j);
        for a in 0..n {
            regret[0][a] += mean(a, j) - here;
        }
        for c in 0..m {
            regret[1][c] += here - mean(i, c);
        }
    }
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
