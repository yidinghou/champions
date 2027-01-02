//! A battle from the Python engine's snapshot (engine/replay.snapshot), its random stream included. Any name this
//! engine doesn't know is an error that names it.

use crate::data::{data, intern, stage_index, Id, LONG_STATS, STAGE_NAMES};
use crate::game;
use crate::json::Json;
use crate::rng::Random;
use crate::rooms;
use crate::rules;
use crate::state::{Arena, Battle, Facts, Mon, Side, Volatile, BROUGHT};

const STATUSES: [&str; 6] = ["brn", "par", "psn", "tox", "slp", "frz"];
const WEATHERS: [&str; 4] = ["sun", "rain", "sand", "snow"];
const TERRAINS: [&str; 4] = ["electric", "grassy", "misty", "psychic"];
const GUARDS: [&str; 2] = ["wideguard", "quickguard"];
const SHIELDS: [&str; 4] = ["protect", "kingsshield", "spikyshield", "banefulbunker"];

fn field<'a>(v: &'a Json, name: &str) -> Result<&'a Json, String> {
    v.get(name).ok_or_else(|| format!("bad state: no '{name}'"))
}
fn number(v: &Json, name: &str) -> Result<i64, String> {
    v.as_i64().ok_or_else(|| format!("bad state: {name} is not a whole number"))
}
fn int(v: &Json, name: &str) -> Result<i64, String> {
    number(field(v, name)?, name)
}
fn word(v: &Json, name: &str) -> Result<Id, String> {
    v.as_str().map(intern).ok_or_else(|| format!("bad state: {name} is not text"))
}
fn list<'a>(v: &'a Json, name: &str) -> Result<&'a [Json], String> {
    v.as_arr().ok_or_else(|| format!("bad state: {name} is not a list"))
}
fn pairs<'a>(v: &'a Json, name: &str) -> Result<&'a [(String, Json)], String> {
    v.as_obj().ok_or_else(|| format!("bad state: {name} is not an object"))
}
fn index(v: &Json, name: &str, len: usize) -> Result<usize, String> {
    usize::try_from(number(v, name)?).ok().filter(|i| *i < len).ok_or_else(|| format!("bad state: {name} is out of range"))
}
fn known(what: &str, v: &Json, modeled: &[&str]) -> Result<Id, String> {
    let name = word(v, what)?;
    if modeled.contains(&name) {
        Ok(name)
    } else {
        Err(format!("{what} not modeled: {name}"))
    }
}

/// [side, slot], or none.
fn spot(v: &Json, name: &str) -> Result<Option<(usize, usize)>, String> {
    if *v == Json::Null {
        return Ok(None);
    }
    match list(v, name)? {
        [side, slot] => Ok(Some((index(side, name, 2)?, index(slot, name, 2)?))),
        _ => Err(format!("bad state: {name} is not [side, slot]")),
    }
}

fn type_index(v: &Json) -> Result<usize, String> {
    let name = word(v, "a type")?;
    data().type_index(name).ok_or_else(|| format!("type not modeled: {name}"))
}

fn move_id(v: &Json) -> Result<Id, String> {
    let name = word(v, "a move")?;
    rules::move_data(name)?;
    Ok(name)
}

fn volatile(name: &str, v: &Json) -> Result<(Id, Volatile), String> {
    let value = match name {
        "protect" => Volatile::Name(known("protect", v, &SHIELDS)?),
        "choicelock" => Volatile::Name(move_id(v)?),
        "protect_chain" | "confusion" | "taunt" | "yawn" | "followme" | "ragepowder" | "helpinghand" | "throatchop" | "healblock"
        | "slowstart" | "switch_chain" | "illusion" | "commanding" | "commanded" | "mustrecharge" | "perishsong"
        | "uproar" | "focusenergy" | "dragoncheer" | "used" | "stockpile" | "magnetrise" => Volatile::Int(number(v, name)?),
        "glaiverush" | "saltcure" | "endure" | "flinch" | "unburden" | "flashfire" | "bonded" | "imprison"
        | "curse" | "noretreat" | "minimize" | "ateberry" | "torment" | "aquaring" | "ingrain" | "gravity" | "magicroom"
        | "wonderroom" | "charge" | "destinybond" | "smackdown" | "electrify" | "gastroacid" => Volatile::True,
        "encore" | "disable" => Volatile::Timed { mv: move_id(field(v, "move")?)?, turns: int(v, "turns")? },
        "leechseed" => {
            let (side, slot) = spot(field(v, "by")?, name)?.ok_or("bad state: leechseed has no seeder")?;
            Volatile::Seed { side, slot }
        }
        "own_stats" => {
            let mut own = [0; 5];
            for (i, short) in STAGE_NAMES.iter().take(5).enumerate() {
                own[i] = int(v, short)?;
            }
            Volatile::Stats(own)
        }
        "trapped" | "octolock" | "syrupbomb" | "lockon" | "attract" => Volatile::Trap {
            by: word(field(v, "by")?, name)?,
            turns: match field(v, "turns")? {
                Json::Null => None,
                n => Some(number(n, name)?),
            },
            dmg: field(v, "dmg")?.as_bool().unwrap_or(false),
            band: v.some("band").and_then(Json::as_bool).unwrap_or(false),
        },
        "substitute" => Volatile::Substitute { hp: int(v, "hp")? },
        "own_ability" | "addedtype" | "lastitem" | "transformed" => Volatile::Name(word(v, name)?),
        "protean" | "roost" | "retyped" => Volatile::Types(list(v, name)?.iter().map(type_index).collect::<Result<_, _>>()?),
        "rampage" => Volatile::Rampage { mv: move_id(field(v, "move")?)?, turns: int(v, "turns")?, held: int(v, "held")? },
        "lastaim" => Volatile::Spot(spot(v, name)?.ok_or("bad state: lastaim is nowhere")?),
        "own_moves" => {
            let moves: Vec<Id> = list(field(v, "moves")?, name)?.iter().map(move_id).collect::<Result<_, _>>()?;
            let left = field(v, "pp")?;
            let pp = moves.iter().map(|m| left.some(m).and_then(Json::as_i64).unwrap_or(0)).collect();
            Volatile::Moves { moves, pp }
        }
        "charging" => Volatile::Charge { mv: move_id(field(v, "move")?)?, target: spot(field(v, "target")?, name)? },
        _ => return Err(format!("volatile not modeled: {name}")),
    };
    Ok((intern(name), value))
}

fn mon(v: &Json) -> Result<Mon, String> {
    let name = word(field(v, "species")?, "species")?;
    if !data().species.contains_key(name) {
        return Err(format!("species not modeled: {name}"));
    }
    let moves: Vec<Id> = list(field(v, "moves")?, "moves")?.iter().map(move_id).collect::<Result<_, _>>()?;
    let long = field(v, "stats")?;
    let mut stats = [0; 6];
    stats[0] = int(long, "hp")?;
    for (i, short) in STAGE_NAMES.iter().take(5).enumerate() {
        stats[i + 1] = int(long, short)?;
    }
    let mut stages = [0; 7];
    for (stat, n) in pairs(field(v, "stages")?, "stages")? {
        stages[stage_index(stat).ok_or_else(|| format!("stat not modeled: {stat}"))?] = number(n, "a stage")?;
    }
    let mut sp = [0; 6];
    for (stat, n) in pairs(field(v, "sp")?, "sp")? {
        let i = LONG_STATS.iter().position(|s| s == stat).ok_or_else(|| format!("stat not modeled: {stat}"))?;
        sp[i] = number(n, "sp")?;
    }
    let pp_by_move = field(v, "pp")?;
    let pp = moves.iter().map(|m| pp_by_move.some(m).and_then(Json::as_i64).unwrap_or(0)).collect();
    let status = match field(v, "status")? {
        Json::Null => None,
        s => Some(known("status", s, &STATUSES)?),
    };
    let optional = |key: &str| -> Result<Option<Id>, String> {
        match field(v, key)? {
            Json::Null => Ok(None),
            s => word(s, key).map(Some),
        }
    };
    Ok(Mon {
        species: name,
        id: intern(&format!("p{}:{}", int(v, "side")? + 1, name)),
        types: list(field(v, "types")?, "types")?.iter().map(type_index).collect::<Result<_, _>>()?,
        ability: word(field(v, "ability")?, "ability")?,
        item: optional("item")?,
        moves,
        stats,
        hp: int(v, "hp")?,
        max_hp: int(v, "max_hp")?,
        stages,
        status,
        volatiles: pairs(field(v, "volatiles")?, "volatiles")?
            .iter()
            .map(|(name, value)| volatile(name, value))
            .collect::<Result<_, _>>()?,
        status_turns: int(v, "status_turns")?,
        last_move: optional("last_move")?,
        turns_out: int(v, "turns_out")?,
        pp,
        mega: field(v, "mega")?.as_bool().unwrap_or(false),
        move_failed: false,
        failed_last_turn: v.some("failed_last_turn").and_then(Json::as_bool).unwrap_or(false),
        times_attacked: v.some("times_attacked").and_then(Json::as_i64).unwrap_or(0),
        form: match v.some("form") {
            None | Some(Json::Null) => None,
            Some(f) => Some(known("form", f, &["busted", "blade", "shield", "fullbelly", "hangry"])?),
        },
        facts: Facts::default(),
        nature: word(field(v, "nature")?, "nature")?,
        sp,
    })
}

fn side(v: &Json) -> Result<Side, String> {
    let team: Vec<Mon> = list(field(v, "team")?, "team")?.iter().map(mon).collect::<Result<_, _>>()?;
    let active = list(field(v, "active")?, "active")?
        .iter()
        .map(|a| match a {
            Json::Null => Ok(None),
            i => index(i, "active", team.len()).map(Some),
        })
        .collect::<Result<_, String>>()?;
    let mut conditions = Vec::new();
    for (name, value) in pairs(field(v, "conditions")?, "conditions")? {
        if !rules::SIDE_CONDITIONS.contains(&name.as_str()) && !GUARDS.contains(&name.as_str()) && !rules::HAZARDS.contains(&name.as_str()) && !rules::WISHES.contains(&name.as_str()) && !crate::turns::FUTURES.contains(&name.as_str()) && name != "healingwish" {
            return Err(format!("side condition not modeled: {name}"));
        }
        conditions.push((intern(name), number(value, name)?));
    }
    let mut order = BROUGHT;
    if let Some(told) = v.some("order") {
        for (place, i) in order.iter_mut().zip(list(told, "order")?) {
            *place = index(i, "order", team.len())? as u8;
        }
    }
    Ok(Side { team, active, conditions, mega_used: field(v, "mega_used")?.as_bool().unwrap_or(false), order })
}

fn arena(v: &Json) -> Result<Arena, String> {
    let mut out = Arena::default();
    for (name, value) in pairs(v, "arena")? {
        match name.as_str() {
            "weather" => out.weather = Some((known("weather", value, &WEATHERS)?, int(v, "weather_turns")?)),
            "terrain" => out.terrain = Some((known("terrain", value, &TERRAINS)?, int(v, "terrain_turns")?)),
            "weather_turns" | "terrain_turns" => {}
            "trick_room" => out.trick_room = number(value, name)?,
            "last_used" => out.last_used = Some(move_id(value)?),
            "moved" => {
                out.moved = list(value, name)?.iter().map(|m| word(m, name)).collect::<Result<_, _>>()?;
            }
            _ => match rooms::ROOMS.iter().position(|r| r == name) {
                Some(room) => out.rooms[room] = number(value, name)?,
                None => return Err(format!("field setting not modeled: {name}")),
            },
        }
    }
    Ok(out)
}

/// The snapshot's event log and seed are not read: the random stream continues from its saved state.
pub fn battle(v: &Json) -> Result<Battle, String> {
    let format = field(v, "format")?.as_str().ok_or("bad state: format is not text")?;
    let rng = match list(field(v, "rng_state")?, "rng_state")? {
        [_, words, _] => {
            let words: Vec<u64> = list(words, "rng_state")?
                .iter()
                .map(|w| w.as_i64().and_then(|n| u64::try_from(n).ok()).ok_or("bad state: rng_state"))
                .collect::<Result<_, _>>()?;
            Random::from_state(&words).ok_or("bad state: rng_state is not 624 words and a position")?
        }
        _ => return Err("bad state: rng_state is not Python's getstate()".into()),
    };
    let sides = match list(field(v, "sides")?, "sides")? {
        [a, b] => [side(a)?, side(b)?],
        _ => return Err("bad state: there are two sides".into()),
    };
    let winner = match field(v, "winner")? {
        Json::Null => None,
        n => Some(number(n, "winner")?),
    };
    let battle = Battle {
        sides,
        rng,
        doubles: format == "doubles",
        arena: arena(field(v, "arena")?)?,
        turn: int(v, "turn")?,
        log: Vec::new(),
        winner,
        record: true,
        fails: 0,
        last_fell: None,
    };
    game::validate_teams(&battle)?;
    Ok(battle)
}
