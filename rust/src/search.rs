//! The `mcts` command: read a position and the search's settings, answer with what the search found.

use crate::data::intern;
use crate::game::{self, Choice};
use crate::json::Json;
use crate::mcts::{self, Policy, Settings};
use crate::restore;
use crate::slot;
use crate::state::Battle;

const MAX_WORKERS: u64 = 256;
const MAX_STOP_BUDGET: f64 = 120.0;

fn spot(v: &Json) -> Option<(usize, usize)> {
    match v.as_arr()? {
        [side, slot] => Some((usize::try_from(side.as_i64()?).ok()?, usize::try_from(slot.as_i64()?).ok()?)),
        _ => None,
    }
}

/// The engine's choice dict.
pub fn choice(v: &Json) -> Result<Choice, String> {
    let bad = || format!("bad choice: {}", v.text());
    let index = |name: &str| v.get(name).and_then(Json::as_i64).and_then(|n| usize::try_from(n).ok()).ok_or_else(bad);
    let (side, slot) = (index("side")?, index("slot")?);
    if side > 1 || slot > 1 {
        return Err(bad());
    }
    if v.get("switch").is_some() {
        return Ok(Choice::Switch { side, slot, to: index("switch")? });
    }
    let mv = intern(v.get("move").and_then(Json::as_str).ok_or_else(bad)?);
    let target = match v.some("target") {
        Some(t) => Some(spot(t).filter(|(side, slot)| *side < 2 && *slot < 2).ok_or_else(bad)?),
        None => None,
    };
    let pivot_to = v.some("pivot_to").map(|_| index("pivot_to")).transpose()?;
    Ok(Choice::Move { side, slot, mv, target, mega: v.some("mega").and_then(Json::as_bool).unwrap_or(false), pivot_to })
}

pub fn choice_json(c: &Choice) -> Json {
    let int = |n: usize| Json::Int(n as i64);
    let mut out = Vec::new();
    let mut put = |name: &str, value: Json| out.push((name.to_string(), value));
    let (side, slot) = c.spot();
    put("side", int(side));
    put("slot", int(slot));
    match c {
        Choice::Switch { to, .. } => put("switch", int(*to)),
        Choice::Move { mv, target, mega, pivot_to, .. } => {
            put("move", Json::Str((*mv).into()));
            put("target", target.map_or(Json::Null, |(a, b)| Json::Arr(vec![int(a), int(b)])));
            if *mega {
                put("mega", Json::Bool(true));
            }
            if let Some(to) = pivot_to {
                put("pivot_to", int(*to));
            }
        }
    }
    Json::Obj(out)
}

/// A snapshot, or teams and seed with the turns played since.
fn position(item: &Json) -> Result<Battle, String> {
    if let Some(state) = item.some("state") {
        let mut battle = restore::battle(state)?;
        battle.record = false;
        return Ok(battle);
    }
    let teams = item.some("teams").ok_or("a search needs teams or a state")?;
    let seed = item.some("seed").and_then(Json::as_i64).unwrap_or(0);
    let format = item.some("format").and_then(Json::as_str).unwrap_or("doubles");
    let mut battle = game::build_battle(teams, seed.unsigned_abs(), format)?;
    battle.record = false;
    game::start(&mut battle, seed)?;
    for turn in item.some("turns").and_then(Json::as_arr).unwrap_or(&[]) {
        let choices: Vec<Choice> = turn.as_arr().ok_or("a turn is a list of choices")?.iter().map(choice).collect::<Result<_, _>>()?;
        game::validate(&battle, &choices)?;
        game::play_turn(&mut battle, &choices)?;
    }
    Ok(battle)
}

fn settings(item: &Json) -> Result<Settings, String> {
    let whole = |v: &Json, name: &str| -> Result<i64, String> { v.as_i64().ok_or_else(|| format!("{name} is a whole number")) };
    let iterations = match item.some("iterations") {
        None => None,
        Some(v) => Some(u64::try_from(whole(v, "iterations")?).map_err(|_| "iterations can't be negative".to_string())?),
    };
    let budget = match item.some("budget") {
        None => 5.0,
        Some(v) => v.as_f64().filter(|b| (0.0..=86_400.0).contains(b)).ok_or("budget is a number of seconds")?,
    };
    let policy = match item.some("policy").map(|v| v.as_str()) {
        None | Some(Some("random")) => Policy::Random,
        Some(Some("greedy")) => Policy::Greedy,
        Some(other) => return Err(format!("unknown playout policy: {}", other.unwrap_or("(not text)"))),
    };
    let explore = match item.some("explore") {
        None => 0.2,
        Some(v) => v.as_f64().ok_or("explore is a number")?,
    };
    let seed = item.some("mcts_seed").map_or(Ok(0), |v| whole(v, "mcts_seed"))?;
    let workers = item.some("workers").map_or(Ok(1), |v| whole(v, "workers"))?.max(1) as u64;
    if workers > MAX_WORKERS {
        return Err(format!("at most {MAX_WORKERS} workers"));
    }
    let until_stopped = match item.some("until_stopped") {
        None => false,
        Some(v) => v.as_bool().ok_or("until_stopped is true or false")?,
    };
    let max_nodes = match item.some("max_nodes") {
        None => usize::MAX,
        Some(v) => usize::try_from(whole(v, "max_nodes")?).map_err(|_| "max_nodes can't be negative".to_string())?.max(1),
    };
    if until_stopped && iterations.is_some() {
        return Err("until_stopped and iterations can't both be set".into());
    }
    if until_stopped && budget > MAX_STOP_BUDGET {
        return Err(format!("a search that runs until stopped has a budget of at most {MAX_STOP_BUDGET} seconds"));
    }
    Ok(Settings { budget, iterations, policy, seed, explore, workers, until_stopped, max_nodes })
}

/// When the search started (stop mode has one search a process): a peek's line reports the time so far.
pub static STARTED: std::sync::OnceLock<std::time::Instant> = std::sync::OnceLock::new();

/// Their sets to draw from each iteration (spec 029): `sets`, per Pokémon of player 2 (or of `sets_side`), null or a
/// list of {w, set}. Each set is built and checked as a team member is; one the engine can't play is an error that names it.
fn draws(item: &Json, battle: &Battle) -> Result<Option<slot::Draws>, String> {
    let Some(given) = item.some("sets").filter(|v| !matches!(v, Json::Null)) else { return Ok(None) };
    let side = match item.some("sets_side") {
        None | Some(Json::Null) => 1,
        Some(v) => match v.as_i64() {
            Some(0) => 0,
            Some(1) => 1,
            _ => return Err("sets_side is 0 or 1".into()),
        },
    };
    let list = given.as_arr().ok_or("sets is a list, one entry per Pokémon")?;
    let team = &battle.sides[side].team;
    if list.len() != team.len() {
        return Err(format!("sets has {} entries for a team of {}", list.len(), team.len()));
    }
    let mut out = Vec::with_capacity(list.len());
    for (i, entry) in list.iter().enumerate() {
        if matches!(entry, Json::Null) {
            out.push(None);
            continue;
        }
        let mon = &team[i];
        let mut sets = Vec::new();
        let mut total = 0.0;
        for (k, one) in entry.as_arr().ok_or("a Pokémon's sets are a list")?.iter().enumerate() {
            let w = one.some("w").and_then(Json::as_f64).filter(|w| *w >= 0.0 && w.is_finite()).ok_or("a set's w is a weight")?;
            let spec = one.some("set").ok_or("a set needs its set")?;
            let named = |e: String| format!("set {} of {}: {e}", k + 1, mon.species);
            let built = game::build_mon(spec, side).map_err(named)?;
            if built.species != mon.species {
                return Err(named(format!("is a {}", built.species)));
            }
            game::validate_mon(&built).map_err(named)?;
            if w > 0.0 {
                total += w;
                sets.push((total, built));
            }
        }
        out.push((!sets.is_empty()).then_some(sets));
    }
    Ok(Some(slot::Draws { side, sets: out }))
}

/// One output line, and how many iterations it took. The item names its `engine`: "slot", the per-slot search, or
/// "preview".
pub fn search(item: &Json) -> Result<(Json, u64), String> {
    match item.some("engine").map(|v| v.as_str()) {
        Some(Some("slot")) => {}
        Some(Some("preview")) => return crate::preview::run(item),
        None => return Err("a search names its engine: slot or preview".into()),
        Some(other) => return Err(format!("unknown search engine: {}", other.unwrap_or("(not text)"))),
    }
    let battle = position(item)?;
    let started = *STARTED.get_or_init(std::time::Instant::now);
    let set = settings(item)?;
    let draws = draws(item, &battle)?;
    let found = slot::solve(&battle, &set, draws.as_ref())?;
    let seconds = started.elapsed().as_secs_f64();
    let reason = set.until_stopped.then(mcts::stopped_by);
    Ok((slot::line(&found, seconds, reason), found.iterations))
}
