//! champions-rs: the Rust engine and search. `champions-rs COMMAND FILE [flags]`; FILE "-" reads standard input.
//! One JSON line per input item, in order, and one timing line on standard error.

mod calc;
mod changes;
mod conditions;
mod data;
mod effects;
mod forms;
mod few;
mod game;
mod held;
mod json;
mod mcts;
mod moves;
mod policy;
mod preview;
mod prior;
mod restore;
mod rng;
mod rooms;
mod rules;
mod search;
mod slot;
mod state;
mod turns;

use std::io::{Read, Write};
use std::panic::{self, AssertUnwindSafe};
use std::time::Instant;

use crate::json::Json;
use crate::rng::Random;

const DATA_NAME: &str = "engine_data.json";
const USAGE: &str = "usage: champions-rs run FILE [--record] [--repeat N] | champions-rs mcts FILE";

struct Played {
    turns: i64,
    events: Vec<Json>,
    states: Vec<Json>,
    error: Option<String>,
}

fn number(item: &Json, name: &str, default: i64) -> Result<i64, String> {
    match item.some(name) {
        None => Ok(default),
        Some(v) => v.as_i64().ok_or_else(|| format!("{name} is a whole number")),
    }
}

/// Play one game with random choices for both sides, from its teams or from a snapshot.
fn play(item: &Json, record: bool, out: &mut Played) -> Result<(), String> {
    let seed = number(item, "seed", 0)?;
    let policy_seed = number(item, "policy_seed", 0)?;
    let max_turns = number(item, "max_turns", 60)?;
    let format = item.some("format").and_then(Json::as_str).unwrap_or("doubles");
    let snapshot = item.some("state");
    let mut battle = match snapshot {
        Some(state) => restore::battle(state)?,
        None => game::build_battle(item.some("teams").ok_or("a game needs teams or a state")?, seed.unsigned_abs(), format)?,
    };
    battle.record = record;
    let mut rnd = Random::new(policy_seed.unsigned_abs());
    // The log and the states are kept even when a later turn fails.
    let result = panic::catch_unwind(AssertUnwindSafe(|| -> Result<(), String> {
        if snapshot.is_none() {
            game::start(&mut battle, seed)?;
        }
        if record {
            out.states.push(battle.digest());
        }
        while battle.winner.is_none() && battle.turn < max_turns {
            let mut choices = Vec::new();
            for side in 0..2 {
                policy::random_choices(&battle, side, &mut rnd, &mut choices);
            }
            game::play_turn(&mut battle, &choices)?;
            if record {
                out.states.push(battle.digest());
            }
        }
        Ok(())
    }));
    out.turns = battle.turn;
    out.events = battle.log.iter().map(state::Event::json).collect();
    result.unwrap_or_else(|cause| Err(failure(cause)))
}

fn run(items: &[Json], record: bool, repeat: i64) -> Result<(), String> {
    let started = Instant::now();
    let (mut games, mut turns, mut errors) = (0i64, 0i64, 0i64);
    let stdout = std::io::stdout();
    let mut stdout = stdout.lock();
    for item in items {
        let mut line = None;
        for round in 0..repeat.max(1) {
            let recording = record && round == 0;
            let mut played = Played { turns: 0, events: Vec::new(), states: Vec::new(), error: None };
            played.error = play(item, recording, &mut played).err();
            games += 1;
            turns += played.turns;
            errors += i64::from(played.error.is_some());
            if round == 0 {
                line = Some(played);
            }
        }
        let Some(played) = line else { continue };
        let error = played.error.map_or(Json::Null, Json::Str);
        let out = if record {
            Json::Obj(vec![
                ("events".into(), Json::Arr(played.events)),
                ("states".into(), Json::Arr(played.states)),
                ("error".into(), error),
            ])
        } else if error != Json::Null {
            Json::Obj(vec![("error".into(), error)])
        } else {
            continue;
        };
        writeln!(stdout, "{}", out.text()).map_err(|e| format!("can't write: {e}"))?;
    }
    let seconds = started.elapsed().as_secs_f64();
    eprintln!(
        "games={games} turns={turns} errors={errors} seconds={seconds:.3} games/s={:.0} ms/turn={:.4}",
        games as f64 / seconds.max(1e-9),
        seconds * 1000.0 / turns.max(1) as f64
    );
    Ok(())
}

/// One search per item: a line each, then the timing line.
fn mcts_command(items: &[Json]) -> Result<(), String> {
    let (mut iterations, mut seconds) = (0u64, 0.0f64);
    for item in items {
        let started = Instant::now();
        let done = panic::catch_unwind(AssertUnwindSafe(|| search::search(item)))
            .unwrap_or_else(|cause| Err(failure(cause)));
        let line = match done {
            Ok((line, n)) => {
                iterations += n;
                seconds += line.get("seconds").and_then(Json::as_f64).unwrap_or(0.0);
                line
            }
            Err(error) => {
                seconds += started.elapsed().as_secs_f64();
                Json::Obj(vec![("error".into(), Json::Str(error))])
            }
        };
        let _guard = mcts::OUT.lock();
        mcts::ENDED.store(true, std::sync::atomic::Ordering::SeqCst); // no peek line may follow the final reply
        writeln!(std::io::stdout().lock(), "{}", line.text()).map_err(|e| format!("can't write: {e}"))?;
    }
    eprintln!(
        "iterations={iterations} seconds={seconds:.3} iterations/s={:.0}",
        iterations as f64 / seconds.max(1e-9)
    );
    Ok(())
}

/// What a panic said.
fn failure(cause: Box<dyn std::any::Any + Send>) -> String {
    let text = cause
        .downcast_ref::<&str>()
        .map(|s| s.to_string())
        .or_else(|| cause.downcast_ref::<String>().cloned())
        .unwrap_or_else(|| "the engine failed".into());
    format!("engine failure: {text}")
}

/// The data file sits beside the binary, wherever the binary is.
fn load_data() -> Result<(), String> {
    let exe = std::env::current_exe().map_err(|e| format!("can't find this program: {e}"))?;
    let path = exe.with_file_name(DATA_NAME);
    let text = std::fs::read_to_string(&path).map_err(|_| {
        format!("missing engine data: {} (rebuild it with: python3 -m champions.rustbin)", path.display())
    })?;
    data::load(&text).map_err(|e| {
        format!("bad engine data in {}: {e} (rebuild it with: python3 -m champions.rustbin)", path.display())
    })
}

/// A "peek" line: write the search as it stands, as a result line, and carry on. Nothing after the search has ended.
fn peek() {
    if preview::RUNNING.load(std::sync::atomic::Ordering::SeqCst) {
        if let Some(line) = preview::peek() {
            answer(&line.text());
        }
        return;
    }
    let id = mcts::PEEKS.fetch_add(1, std::sync::atomic::Ordering::SeqCst) + 1;
    let started = search::STARTED.get().copied().unwrap_or_else(Instant::now);
    let Some(found) = slot::peek(id) else { return };
    let text = slot::line(&found, started.elapsed().as_secs_f64(), Some("peek")).text();
    answer(&text);
}

/// Write a peek's line, unless the final reply has gone out.
fn answer(text: &str) {
    let _guard = mcts::OUT.lock();
    if !mcts::ENDED.load(std::sync::atomic::Ordering::SeqCst) {
        let stdout = std::io::stdout();
        let mut stdout = stdout.lock();
        let _ = writeln!(stdout, "{text}");
        let _ = stdout.flush();
    }
}

/// The input text. For `mcts -`, the first line alone may be a complete input that asks for a search that runs until
/// stopped: then the rest of standard input is left to a watcher, which raises the stop on a "stop" line or at EOF,
/// and the search starts at once.
fn read_input(file: &str, search: bool) -> Result<String, String> {
    use std::io::BufRead;
    let cant = |e: std::io::Error| format!("can't read {file}: {e}");
    if file != "-" {
        return std::fs::read_to_string(file).map_err(cant);
    }
    let mut first = String::new();
    std::io::stdin().lock().read_line(&mut first).map_err(cant)?;
    if search {
        let parsed = json::parse(&first).ok();
        let items = parsed.as_ref().and_then(Json::as_arr);
        let stops = items.is_some_and(|items| items.iter().any(|i| i.some("until_stopped").and_then(Json::as_bool) == Some(true)));
        if stops {
            let preview = items.is_some_and(|items| items.iter().any(|i| i.some("engine").and_then(Json::as_str) == Some("preview")));
            preview::RUNNING.store(preview, std::sync::atomic::Ordering::SeqCst);
            std::thread::spawn(|| {
                for line in std::io::stdin().lock().lines() {
                    let Ok(text) = line else { break };
                    match text.trim() {
                        "peek" => peek(),
                        "stop" => break,
                        _ => {}
                    }
                }
                mcts::stop_now(mcts::BY_STOP);
            });
            return Ok(first);
        }
    }
    let mut rest = String::new();
    std::io::stdin().read_to_string(&mut rest).map_err(cant)?;
    first.push_str(&rest);
    Ok(first)
}

fn cli(args: &[String]) -> Result<(), String> {
    let [command, file, flags @ ..] = args else { return Err(USAGE.into()) };
    if command != "run" && command != "mcts" {
        return Err(format!("unknown command: {command}. {USAGE}"));
    }
    let (mut record, mut repeat) = (false, 1);
    if command == "mcts" && !flags.is_empty() {
        return Err(format!("mcts takes no flags. {USAGE}"));
    }
    let mut flags = flags.iter();
    while let Some(flag) = flags.next() {
        match flag.as_str() {
            "--record" => record = true,
            "--repeat" => repeat = flags.next().and_then(|n| n.parse().ok()).ok_or("--repeat needs a number")?,
            _ => return Err(format!("unknown flag: {flag}. {USAGE}")),
        }
    }
    load_data()?;
    let text = read_input(file, command == "mcts")?;
    let parsed = json::parse(&text).map_err(|e| format!("malformed input: {e}"))?;
    let items = parsed.as_arr().ok_or("malformed input: expected a list of games")?;
    match command.as_str() {
        "mcts" => mcts_command(items),
        _ => run(items, record, repeat),
    }
}

fn main() {
    panic::set_hook(Box::new(|_| {}));
    let args: Vec<String> = std::env::args().skip(1).collect();
    if let Err(message) = cli(&args) {
        eprintln!("{}", message.replace('\n', " "));
        std::process::exit(1);
    }
}
