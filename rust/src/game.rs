//! Building a game and the turn loop: engine/teams.py, engine/game.py and engine/turn.py.

use crate::data::{data, intern, key, Id, LONG_STATS, SPE};
use crate::effects;
use crate::few::Few;
use crate::json::Json;
use crate::moves;
use crate::prior;
use crate::rng::Random;
use crate::rooms;
use crate::rules::{self, checked, locked_move};
use crate::forms;
use crate::turns;
use crate::state::{Arena, Battle, Facts, Mon, Side, Volatile, Who, BROUGHT, V};

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Choice {
    Move { side: usize, slot: usize, mv: Id, target: Option<(usize, usize)>, mega: bool, pivot_to: Option<usize> },
    Switch { side: usize, slot: usize, to: usize },
}

impl Choice {
    pub fn spot(&self) -> (usize, usize) {
        match self {
            Choice::Move { side, slot, .. } | Choice::Switch { side, slot, .. } => (*side, *slot),
        }
    }
}

/// Baton Pass's and Shed Tail's payload for the replacement.
pub struct Passing {
    pub stages: Option<[i64; 7]>,
    pub volatiles: Vec<(Id, Volatile)>,
}

/// hp, atk, def, spa, spd, spe at level 50.
pub fn level50(base: &[i64; 6], nature: &str, sp: &[i64; 6]) -> Result<[i64; 6], String> {
    let lower = nature.to_lowercase();
    let pair = *data().natures.get(lower.as_str()).ok_or_else(|| format!("unknown nature: {lower}"))?;
    if sp.iter().sum::<i64>() > 66 || sp.iter().any(|v| *v > 32) {
        return Err("SP over limit (66 total, 32 per stat)".into());
    }
    let mut out = [0; 6];
    for i in 0..6 {
        let core = (2 * base[i] + 31) * 50 / 100;
        if i == 0 {
            out[i] = core + 60 + sp[i];
        } else {
            out[i] = core + 5 + sp[i];
            if let Some((up, down)) = pair {
                if i == up {
                    out[i] = out[i] * 110 / 100;
                } else if i == down {
                    out[i] = out[i] * 90 / 100;
                }
            }
        }
    }
    Ok(out)
}

fn parse_sp(v: Option<&Json>) -> Result<[i64; 6], String> {
    let mut out = [0; 6];
    match v {
        None => {}
        Some(Json::Str(s)) if s.is_empty() => {}
        Some(Json::Str(s)) => {
            for (i, part) in s.split('/').enumerate() {
                let n = part.trim().parse().map_err(|_| format!("bad stat points: {s}"))?;
                if i < 6 {
                    out[i] = n;
                }
            }
        }
        Some(Json::Obj(pairs)) => {
            for (name, n) in pairs {
                let i = LONG_STATS.iter().position(|s| s == name).ok_or_else(|| format!("unknown stat: {name}"))?;
                out[i] = n.as_i64().ok_or("stat points are numbers")?;
            }
        }
        Some(_) => return Err("stat points are text or an object".into()),
    }
    Ok(out)
}

pub fn build_mon(spec: &Json, side: usize) -> Result<Mon, String> {
    let (name, short_ability): (&str, Option<&str>) = match spec {
        Json::Str(s) => match s.split_once(':') {
            Some((a, b)) => (a, Some(b)),
            None => (s, None),
        },
        _ => {
            for (k, _) in spec.as_obj().ok_or("a team member is a name or an object")? {
                if !["species", "ability", "item", "nature", "sp", "moves", "hp", "status", "status_turns"].contains(&k.as_str()) {
                    return Err(format!("team setting not read by the Rust engine: {k}"));
                }
            }
            (spec.some("species").and_then(Json::as_str).ok_or("a team member needs a species")?, None)
        }
    };
    let species = data().species.get(name).ok_or_else(|| format!("unknown species: {name}"))?;
    let word = |k: &str| spec.some(k).and_then(Json::as_str).filter(|s| !s.is_empty());
    let nature = intern(word("nature").unwrap_or("hardy"));
    let sp = parse_sp(spec.some("sp"))?;
    let stats = level50(&species.stats, nature, &sp)?;
    let ability = match word("ability").or(short_ability.filter(|a| !a.is_empty())) {
        Some(a) => intern(&key(a)),
        None => species.abilities[0],
    };
    let mut moves = Vec::new();
    if let Some(list) = spec.some("moves") {
        for m in list.as_arr().ok_or("moves is a list")? {
            moves.push(intern(&key(m.as_str().ok_or("a move is a name")?)));
        }
    }
    let pp = moves.iter().map(|m| data().move_pp.get(m).copied().unwrap_or(0)).collect();
    let max_hp = stats[0];
    let hp = spec.some("hp").and_then(Json::as_i64).map_or(max_hp, |h| h.clamp(0, max_hp));
    let status = match spec.some("status") {
        None | Some(Json::Null) => None,
        Some(v) => {
            let text = v.as_str().ok_or("status is a name")?;
            Some(*["brn", "par", "psn", "tox", "slp", "frz"].iter().find(|s| **s == text).ok_or_else(|| format!("unknown status: {text}"))?)
        }
    };
    Ok(Mon {
        species: intern(name),
        id: intern(&format!("p{}:{}", side + 1, name)),
        types: species.types.clone(),
        ability,
        item: word("item").map(|i| intern(&key(i))),
        moves,
        stats,
        hp,
        max_hp,
        stages: [0; 7],
        status,
        volatiles: Vec::new(),
        status_turns: spec.some("status_turns").and_then(Json::as_i64).unwrap_or(0),
        last_move: None,
        turns_out: 0,
        pp,
        mega: false,
        move_failed: false,
        failed_last_turn: false,
        times_attacked: 0,
        form: None,
        facts: Facts::default(),
        nature,
        sp,
    })
}

fn check_ability(ability: &str) -> Result<(), String> {
    let d = data();
    if d.inert_abilities.contains(ability) {
        return Ok(());
    }
    if !d.modeled_abilities.contains(ability) {
        return Err(format!("ability not modeled: {ability}"));
    }
    if !effects::ABILITIES.contains(&ability) && !effects::MORE_ABILITIES.contains(&ability) {
        return Err(format!("ability not modeled by the Rust engine: {ability}"));
    }
    Ok(())
}

fn check_item(item: Option<Id>) -> Result<(), String> {
    let Some(item) = item else { return Ok(()) };
    let d = data();
    if d.inert_items.contains(item) || d.mega_stones.contains(item) {
        return Ok(());
    }
    if !d.modeled_items.contains(item) {
        return Err(format!("item not modeled: {item}"));
    }
    if !rules::models_item(item) {
        return Err(format!("item not modeled by the Rust engine: {item}"));
    }
    Ok(())
}

/// One Pokémon the engine can play: its ability, item, Mega form's ability and moves are all modeled.
pub fn validate_mon(m: &Mon) -> Result<(), String> {
    check_ability(m.ability)?;
    check_item(m.item)?;
    if let Some(form) = rules::mega_form(m) {
        check_ability(data().species[form].abilities[0])?;
    }
    for mv in &m.moves {
        rules::move_data(mv)?;
    }
    Ok(())
}

pub fn validate_teams(b: &Battle) -> Result<(), String> {
    for side in &b.sides {
        for m in &side.team {
            validate_mon(m)?;
        }
    }
    Ok(())
}

/// A battle from two lists of team specs. The first 2 (doubles) or 1 (singles) of each lead.
pub fn build_battle(teams: &Json, seed: u64, format: &str) -> Result<Battle, String> {
    let teams = match teams.as_arr() {
        Some(t) if t.len() == 2 => t,
        _ => return Err("teams is a list of two teams".into()),
    };
    let doubles = format == "doubles";
    let slots = if doubles { 2 } else { 1 };
    let side = |s: usize| -> Result<Side, String> {
        let specs = teams[s].as_arr().ok_or("a team is a list")?;
        let team: Vec<Mon> = specs.iter().map(|spec| build_mon(spec, s)).collect::<Result<_, _>>()?;
        let active = (0..slots).map(|i| (i < team.len()).then_some(i)).collect();
        Ok(Side { team, active, conditions: Vec::new(), mega_used: false, order: BROUGHT })
    };
    Ok(Battle {
        sides: [side(0)?, side(1)?],
        rng: Random::new(seed),
        doubles,
        arena: Arena::default(),
        turn: 0,
        log: Vec::new(),
        winner: None,
        record: true,
        fails: 0,
        last_fell: None,
    })
}

/// A doubles battle from two teams already built, in bring order: the first two of each lead.
pub fn battle_of(teams: [Vec<Mon>; 2], seed: u64) -> Battle {
    let [mine, theirs] = teams;
    let side = |team: Vec<Mon>| {
        let active = (0..2).map(|i| (i < team.len()).then_some(i)).collect();
        Side { team, active, conditions: Vec::new(), mega_used: false, order: BROUGHT }
    };
    Battle {
        sides: [side(mine), side(theirs)],
        rng: Random::new(seed),
        doubles: true,
        arena: Arena::default(),
        turn: 0,
        log: Vec::new(),
        winner: None,
        record: false,
        fails: 0,
        last_fell: None,
    }
}

/// Check the teams, then bring the leads in: all are on the field, then what their arrival sets off, fastest first.
pub fn start(b: &mut Battle, seed: i64) -> Result<(), String> {
    validate_teams(b)?;
    for who in b.all_active() {
        forms::take_illusion(b, who);
    }
    let format = if b.doubles { "doubles" } else { "singles" };
    b.log("start", [("format", V::S(format)), ("seed", V::I(seed))]);
    b.arena.moved.clear();
    for who in rules::by_speed(b) {
        send_in(b, who);
    }
    rules::update_all(b);
    forget_facts(b);
    Ok(())
}

/// The turn is over: what happened to each Pokemon during it no longer counts (053).
fn forget_facts(b: &mut Battle) {
    b.sides.iter_mut().flat_map(|s| &mut s.team).for_each(|m| m.facts = Facts::default());
}

fn send_in(b: &mut Battle, who: Who) {
    b.mon_mut(who).turns_out = 0;
    rooms::arrive(b, who);
    rules::wish_arrives(b, who); // before the hazards (051)
    rules::hazards_on_entry(b, who); // before its ability (038)
    if !b.mon(who).fainted() && b.mon(who).ability == "imposter" {
        crate::turns::imposter(b, who); // not when Skill Swap gives it (053)
    } else if !b.mon(who).fainted() {
        effects::on_switch_in(b, who);
    }
}

/// Perish Song (037): the count goes down at the end of each turn; at 0 the Pokémon faints.
fn perish_count(b: &mut Battle, who: Who) {
    let left = b.mon(who).vol("perishsong").map_or(0, Volatile::int) - 1;
    b.mon_mut(who).set_vol("perishsong", Volatile::Int(left));
    b.log_mon("perish", who, [("count", V::I(left))]);
    if left <= 0 {
        b.remove_volatile(who, "perishsong");
        let hp = b.mon(who).hp;
        b.take(who, hp, Some("perishsong"));
    }
}

/// Moody (037): +2 to a random stat below +6, then -1 to another random one above -6 (not accuracy or evasion).
fn moody(b: &mut Battle, who: Who) {
    use crate::data::{ATK, DEF, SPA, SPD};
    let stats = [ATK, DEF, SPA, SPD, SPE];
    let up: Vec<usize> = stats.into_iter().filter(|s| b.mon(who).stages[*s] < 6).collect();
    let raised = if up.is_empty() { None } else { Some(up[b.randint(0, up.len() as i64 - 1, "moody") as usize]) };
    let down: Vec<usize> = stats.into_iter().filter(|s| b.mon(who).stages[*s] > -6 && Some(*s) != raised).collect();
    let lowered = if down.is_empty() { None } else { Some(down[b.randint(0, down.len() as i64 - 1, "moody") as usize]) };
    for (stat, n) in [(raised, 2), (lowered, -1)] {
        if let Some(stat) = stat {
            rules::change_stat(b, who, stat, n, Some(who), rules::Cause::Own);
        }
    }
}

pub fn speed(b: &Battle, who: Who) -> i64 {
    let m = b.mon(who);
    let st = m.stages[SPE];
    let mult = if st >= 0 { (2 + st) as f64 / 2.0 } else { 2.0 / (2 - st) as f64 };
    let mut s = (m.stats[5] as f64 * mult) as i64;
    if m.status == Some("par") {
        s /= 2;
    }
    if b.sides[who.0].condition("tailwind") != 0 {
        s *= 2;
    }
    s *= rules::weather_speed(b, who);
    if m.has_vol("unburden") && m.item.is_none() && m.ability == "unburden" {
        s *= 2;
    }
    let s = match m.using() {
        Some("choicescarf") => s * 3 / 2,
        Some("ironball") => s / 2,
        _ => s,
    };
    if m.ability == "slowstart" && m.has_vol("slowstart") { s / 2 } else { s }
}

/// Swap the mon in a slot. `cause`: the move that made it happen (log only).
pub fn run_switch(b: &mut Battle, side: usize, slot: usize, to: usize, cause: Option<Id>, passing: Option<Passing>) {
    if let Some(old) = b.at(side, slot) {
        if b.mon(old).ability == "regenerator" && !b.mon(old).fainted() {
            let amount = b.mon(old).max_hp / 3;
            b.heal(old, amount, Some("regenerator"));
        }
        if b.mon(old).ability == "naturalcure" && b.mon(old).status.is_some() && !b.mon(old).fainted() {
            b.cure_status(old);
        }
        forms::leave(b.mon_mut(old));
        b.mon_mut(old).clear_on_switch();
    }
    come_in(b, side, slot, to, cause, passing);
}

/// Someone takes a slot nobody stands in: the second half of a switch.
pub fn come_in(b: &mut Battle, side: usize, slot: usize, to: usize, cause: Option<Id>, passing: Option<Passing>) {
    b.sides[side].active[slot] = Some(to);
    b.sides[side].came_in(slot, to);
    let new = (side, to);
    forms::take_illusion(b, new);
    b.log_mon("switch", new, [("slot", V::I(slot as i64)), ("cause", V::opt(cause))]);
    if let Some(passing) = passing {
        if let Some(stages) = passing.stages {
            b.mon_mut(new).stages = stages;
        }
        for (name, value) in passing.volatiles {
            b.add_volatile(new, name, value);
        }
        if b.mon(new).has_vol("gastroacid") {
            // the newcomer's ability is held down, if it can be (053)
            if effects::NOT_REPLACED.contains(&b.mon(new).ability) {
                b.remove_volatile(new, "gastroacid");
            } else {
                b.mon_mut(new).borrow_ability("noability");
            }
        }
    }
    send_in(b, new);
    rules::update_all(b);
}

/// May `who` choose this move of its own now?
fn can_use(b: &Battle, who: Who, mv: Id) -> bool {
    let mon = b.mon(who);
    rules::can_choose(mon, mv, checked(mv).is_status()) && rules::choice_allows(mon, mv) && !rules::imprisoned(b, who, mv)
}

/// Every Move and Switch the side could choose, per active slot.
pub fn legal_choices(b: &Battle, side: usize) -> Vec<Choice> {
    let mut out = Vec::with_capacity(32);
    let s = &b.sides[side];
    let bench = rules::switch_candidates(b, side);
    for (slot, who) in b.alive_active(side) {
        let mon = b.mon(who);
        if rules::cannot_act(mon) {
            continue; // inside its Dondozo (036), or recharging (037)
        }
        if let Some((mv, target)) = locked_move(mon) {
            out.push(Choice::Move { side, slot, mv, target, mega: false, pivot_to: None });
            continue;
        }
        let mut foes: Few<(usize, usize)> = b.alive_active(1 - side).into_iter().map(|(slot, _)| (1 - side, slot)).collect();
        if foes.is_empty() {
            foes.push((1 - side, 0));
        }
        let allies: Few<(usize, usize)> =
            b.alive_active(side).into_iter().filter(|(_, w)| *w != who).map(|(slot, _)| (side, slot)).collect();
        let open: Few<Id> = mon.moves.iter().copied().filter(|mv| can_use(b, who, mv)).collect();
        if open.is_empty() {
            out.push(Choice::Move { side, slot, mv: "struggle", target: None, mega: false, pivot_to: None }); // 053
        }
        for mv in open {
            let entry = checked(mv);
            // Heal Pulse: my ally (037)
            let us: Few<(usize, usize)>;
            let paying: Few<(usize, usize)> =
                allies.into_iter().filter(|(s, a)| b.at(*s, *a).is_some_and(|w| entry.effects.keys.contains(&"pollen_puff") || prior::ally_hit_pays(b, who, w, mv)))
                    .collect();
            let aims = if entry.target == "adjacentAllyOrSelf" {
                us = std::iter::once((side, slot)).chain(allies).collect(); // Acupressure (053)
                &us
            } else if !allies.is_empty() && entry.effects.keys.contains(&"aims_at_ally") {
                &allies
            } else if !paying.is_empty() {
                us = foes.into_iter().chain(paying).collect(); // Beat Up at a Weak Armor ally (087)
                &us
            } else {
                &foes
            };
            let unaimed = entry.target == "randomNormal"; // Outrage picks its own (053)
            for aim in aims.iter().take(if unaimed { 1 } else { aims.len() }) {
                // a pivot move names its replacement when there is a choice of them, Revival Blessing whom it brings back (051)
                let down: Few<usize> = if entry.effects.keys.contains(&"revive") {
                    (0..s.team.len()).filter(|i| s.team[*i].fainted()).collect()
                } else {
                    Few::new()
                };
                let from = if entry.effects.pivot.is_some() { &bench } else { &down };
                let named = from.len() > 1;
                for pivot_to in from.iter().map(|i| Some(*i)).filter(|_| named).chain((!named).then_some(None)) {
                    let target = (!unaimed).then_some(*aim);
                    out.push(Choice::Move { side, slot, mv, target, mega: false, pivot_to });
                    if rules::can_evolve(b, who) {
                        out.push(Choice::Move { side, slot, mv, target, mega: true, pivot_to });
                    }
                }
            }
        }
        if !rules::is_trapped(b, who) {
            for i in 0..s.team.len() {
                if !s.team[i].fainted() && !s.active.contains(&Some(i)) {
                    out.push(Choice::Switch { side, slot, to: i });
                }
            }
        }
    }
    out
}

#[derive(Clone, Copy)]
struct Action {
    /// 0 switch, 1 Mega Evolution, 2 move
    kind: u8,
    choice: Choice,
    /// -1 if After You made it the next to move, 1 if Quash made it the last (051)
    rank: i64,
    priority: i64,
    speed: i64,
}

pub fn move_priority(b: &Battle, who: Who, id: Id) -> i64 {
    let data = checked(id);
    data.priority + i64::from(b.mon(who).ability == "prankster" && data.is_status())
        + rules::priority_bonus(b, who, data.kind, &data.effects)
}

fn order_key(a: &Action, reverse: bool) -> (u8, i64, i64, i64) {
    (a.kind, a.rank, -a.priority, if reverse { a.speed } else { -a.speed })
}

fn order_actions(b: &mut Battle, chosen: &[(Choice, Who)]) -> Vec<Action> {
    let mut actions = Vec::with_capacity(8);
    for (c, who) in chosen {
        let sp = speed(b, *who);
        match c {
            Choice::Switch { .. } => actions.push(Action { kind: 0, choice: *c, rank: 0, priority: 0, speed: sp }),
            Choice::Move { mega, mv, .. } => {
                if *mega {
                    actions.push(Action { kind: 1, choice: *c, rank: 0, priority: 0, speed: sp });
                }
                actions.push(Action { kind: 2, choice: *c, rank: 0, priority: move_priority(b, *who, mv), speed: sp });
            }
        }
    }
    let reverse = b.arena.trick_room != 0;
    actions.sort_by_key(|a| order_key(a, reverse));
    let mut i = 0;
    while i < actions.len() {
        let mut j = i;
        while j < actions.len() && order_key(&actions[j], reverse) == order_key(&actions[i], reverse) {
            j += 1;
        }
        // draw one of those left, move it to the front of them, and go on to the next
        for next in i..j - 1 {
            let at = b.randint(0, (j - next) as i64 - 1, "speed_tie") as usize;
            actions[next..=next + at].rotate_right(1);
        }
        i = j;
    }
    actions
}

fn chosen_mon(chosen: &[(Choice, Who)], spot: (usize, usize)) -> Option<Who> {
    chosen.iter().rev().find(|(c, _)| c.spot() == spot).map(|(_, who)| *who)
}

/// Speed is re-read after every action. Stable: ties keep the order the seeded tie-break gave them.
fn resort(b: &Battle, queue: &mut [Action], chosen: &[(Choice, Who)]) {
    let reverse = b.arena.trick_room != 0;
    for a in queue.iter_mut() {
        let Some(who) = chosen_mon(chosen, a.choice.spot()) else { continue };
        a.speed = speed(b, who);
        a.rank = if b.arena.after_you == Some(who) { -1 } else { i64::from(b.arena.quashed.contains(&who)) };
        if let (2, Choice::Move { mv, .. }) = (a.kind, a.choice) {
            a.priority = move_priority(b, who, mv);
        }
    }
    queue.sort_by_key(|a| order_key(a, reverse));
}

fn run_action(b: &mut Battle, who: Who, choice: Choice) {
    match choice {
        Choice::Switch { side, slot, to } => run_switch(b, side, slot, to, None, None),
        Choice::Move { mv, target, pivot_to, .. } => {
            let used = if locked_move(b.mon(who)).is_some() { mv } else { rules::forced_move(b.mon(who), mv) };
            let called = moves::run_move(b, who, used, target, pivot_to, false);
            if checked(called.unwrap_or(mv)).effects.protect.is_none() {
                b.mon_mut(who).pop_vol("protect_chain");
            }
            if !checked(mv).effects.keys.contains(&"ally_switch") {
                b.mon_mut(who).pop_vol("switch_chain");
            }
            if b.on_field(who) {
                b.mon_mut(who).turns_out += 1;
            }
            let id = b.mon(who).id;
            b.arena.moved.push(id);
        }
    }
}

fn check_winner(b: &mut Battle) -> bool {
    let alive = [b.has_living(0), b.has_living(1)];
    if alive[0] && alive[1] {
        return false;
    }
    let winner = if alive[0] { 0 } else if alive[1] { 1 } else { b.last_fell.map_or(-1, |s| s as i64) }; // both out: whoever fainted last wins (051)
    b.winner = Some(winner);
    b.log("win", [("side", V::I(winner))]);
    true
}

/// KO'd actives are replaced by the first living bench mon.
fn request_replacements(b: &mut Battle) {
    for side in 0..2 {
        for slot in 0..b.sides[side].active.len() {
            let Some(who) = b.at(side, slot) else { continue };
            if b.mon(who).fainted() {
                loop {
                    match rules::switch_candidates(b, side).first() {
                        Some(to) => {
                            let to = *to;
                            run_switch(b, side, slot, to, None, None);
                            if !b.mon((side, to)).fainted() {
                                break; // else it fainted to a hazard: the next one comes (038)
                            }
                        }
                        None => {
                            b.sides[side].active[slot] = None;
                            break;
                        }
                    }
                }
            }
        }
    }
}

fn run_residuals(b: &mut Battle) {
    rules::weather_residual(b);
    turns::strike(b);
    rules::wishes_come_true(b);
    rules::terrain_heal(b);
    for who in rules::by_speed(b).into_iter().filter(|w| b.mon(*w).using().is_some()).collect::<Few<_>>() {
        effects::on_residual(b, who);
    }
    let mons = rules::by_speed(b);
    for who in mons {
        rules::soak_up(b, who);
    }
    for who in mons {
        if b.mon(who).fainted() {
            continue;
        }
        let dmg = rules::residual_damage(b.mon_mut(who));
        if b.mon(who).ability == "poisonheal" && matches!(b.mon(who).status, Some("psn" | "tox")) {
            let amount = (b.mon(who).max_hp / 8).max(1);
            b.heal(who, amount, Some("poisonheal"));
        } else if dmg != 0 {
            let cause = b.mon(who).status;
            b.take(who, dmg, cause);
        }
        if !b.mon(who).fainted() {
            rules::tick_yawn(b, who);
        }
        rules::volatile_residual(b, who);
        if b.mon(who).has_vol("perishsong") && !b.mon(who).fainted() {
            perish_count(b, who);
        }
        if b.mon(who).ability == "healer" && !b.mon(who).fainted() {
            for (_, ally) in b.alive_active(who.0) {
                if ally != who && b.mon(ally).status.is_some() && b.chance(50.0, "healer") {
                    b.cure_status(ally);
                }
            }
        }
        let m = b.mon(who);
        if m.ability == "speedboost" && m.turns_out > 0 && !m.fainted() {
            b.boost(who, SPE, 1, vec![("cause", V::S("speedboost"))]);
        }
        if b.mon(who).ability == "moody" && !b.mon(who).fainted() {
            moody(b, who);
        }
        if b.mon(who).vol("mustrecharge").is_some_and(|v| v.int() < b.turn) {
            b.remove_volatile(who, "mustrecharge"); // its recharge turn is over (037)
        }
        let orb = match b.mon(who).using() {
            Some("toxicorb") => Some("tox"),
            Some("flameorb") => Some("brn"),
            _ => None,
        };
        if let Some(status) = orb.filter(|_| !b.mon(who).fainted()) {
            rules::try_set_status(b, who, status, Some(who), None, false); // after its own status damage
        }
        if let Some(left) = b.mon(who).vol("slowstart").map(Volatile::int) {
            if b.mon(who).turns_out > 0 && !b.mon(who).fainted() {
                b.mon_mut(who).set_vol("slowstart", Volatile::Int(left - 1));
                if left - 1 <= 0 {
                    b.remove_volatile(who, "slowstart");
                }
            }
        }
        forms::hunger_switch(b, who);
        b.mon_mut(who).pop_vol("helpinghand");
        if let Some(Volatile::Types(types)) = b.mon_mut(who).pop_vol("roost") {
            b.mon_mut(who).types = types; // Roost's type loss lasts the turn
        }
        for name in ["flinch", "protect", "endure", "followme", "ragepowder", "electrify", "helpinghand"] {
            b.mon_mut(who).pop_vol(name);
        }
    }
    for side in 0..2 {
        for guard in ["wideguard", "quickguard"] {
            rules::side_guard_ends(b, side, guard, "turn");
        }
    }
    rules::tick_conditions(b);
    if b.arena.trick_room != 0 {
        b.arena.trick_room -= 1;
        if b.arena.trick_room == 0 {
            b.log("field", [("effect", V::S("trick_room")), ("end", V::B(true)), ("cause", V::S("expired"))]);
        }
    }
    rooms::tick(b);
    rules::terrain_tick(b);
}

/// Refuse bad choices before anything changes.
pub fn validate(b: &Battle, choices: &[Choice]) -> Result<(), String> {
    let mut seen: Vec<(usize, usize)> = Vec::new();
    let mut evolving = [false, false];
    let open = |side: usize, to: usize| {
        let s = &b.sides[side];
        to < s.team.len() && !s.team[to].fainted() && !s.active.contains(&Some(to))
    };
    for c in choices {
        let (side, slot) = c.spot();
        let Some(who) = b.at(side, slot).filter(|w| !b.mon(*w).fainted()) else {
            return Err(format!("no active mon at side {side} slot {slot}"));
        };
        if seen.contains(&(side, slot)) {
            return Err(format!("two choices for side {side} slot {slot}"));
        }
        seen.push((side, slot));
        let mon = b.mon(who);
        if rules::inside(mon) {
            return Err(format!("{} is inside Dondozo and can't act", mon.species));
        }
        if mon.has_vol("mustrecharge") {
            return Err(format!("{} must recharge and can't act", mon.species));
        }
        if let Some((held, at)) = locked_move(mon) {
            let releases = matches!(c, Choice::Move { mv, target, mega: false, pivot_to: None, .. }
                                    if *mv == held && *target == at);
            if !releases {
                return Err(format!("{} is in the middle of {held} and must use it", mon.species));
            }
            continue; // maybe a move that Copycat used: it needn't know it (053)
        }
        match c {
            Choice::Switch { to, .. } => {
                if !open(side, *to) {
                    return Err(format!("illegal switch to {to}"));
                }
                if rules::is_trapped(b, who) {
                    return Err(format!("{} is trapped and cannot switch", mon.species));
                }
            }
            Choice::Move { mv, pivot_to, mega, .. } => {
                if *mv == "struggle" {
                    if mon.moves.iter().any(|m| can_use(b, who, m)) {
                        return Err(format!("{} can still use a move: no Struggle", mon.species));
                    }
                    continue;
                }
                if !mon.moves.contains(mv) {
                    return Err(format!("{} does not know {mv}", mon.species));
                }
                let back = rules::move_data(mv)?.effects.keys.contains(&"revive");
                let fits = |to: usize| {
                    let team = &b.sides[side].team;
                    if back { to < team.len() && team[to].fainted() } else { open(side, to) }
                };
                if pivot_to.is_some_and(|to| !fits(to)) {
                    return Err("illegal pivot target".into());
                }
                if !rules::choice_allows(mon, mv) {
                    return Err(format!("{} is locked into a move by its Choice item", mon.species));
                }
                if *mega {
                    if rules::mega_form(mon).is_none() {
                        return Err(format!("{} cannot Mega Evolve", mon.species));
                    }
                    if mon.mega || b.sides[side].mega_used || evolving[side] {
                        return Err(format!("side {side} has already used Mega Evolution"));
                    }
                    evolving[side] = true;
                }
            }
        }
    }
    Ok(())
}

/// Before the first move: whoever chose Focus Punch or Beak Blast shows it (053).
fn get_ready(b: &mut Battle, queue: &[Action], chosen: &[(Choice, Who)]) {
    for a in queue {
        let (Choice::Move { mv, .. }, Some(who)) = (a.choice, chosen_mon(chosen, a.choice.spot())) else { continue };
        let kind = checked(mv).effects.focus;
        if kind.is_some() && !b.mon(who).fainted() && b.on_field(who) {
            b.mon_mut(who).facts.focus = kind;
            b.log_mon("focus", who, [("move", V::S(mv))]);
        }
    }
}

/// Play one turn. The choices must be legal (`legal_choices` gives such ones; `validate` checks others).
pub fn play_turn(b: &mut Battle, choices: &[Choice]) -> Result<(), String> {
    let chosen: Vec<(Choice, Who)> = choices
        .iter()
        .map(|c| {
            let (side, slot) = c.spot();
            b.at(side, slot).map(|who| (*c, who)).ok_or_else(|| format!("no active mon at side {side} slot {slot}"))
        })
        .collect::<Result<_, _>>()?;
    b.turn += 1;
    b.arena.moved.clear();
    b.arena.swapped = [false, false];
    b.arena.after_you = None;
    b.arena.quashed.clear();
    b.arena.round = None;
    b.arena.instructed = None;
    b.arena.choices = chosen
        .iter()
        .filter_map(|(c, who)| match c {
            Choice::Move { mv, .. } => Some((*who, *mv)),
            Choice::Switch { .. } => None,
        })
        .collect();
    let turn = b.turn;
    b.log("turn", [("number", V::I(turn))]);
    let mut queue = order_actions(b, &chosen);
    let mut readied = false;
    while !queue.is_empty() {
        resort(b, &mut queue, &chosen);
        // gone into its Dondozo: its actions are cancelled (036)
        queue.retain(|a| chosen_mon(&chosen, a.choice.spot()).is_none_or(|w| !rules::inside(b.mon(w))));
        if queue.is_empty() {
            break;
        }
        if queue[0].kind == 2 && !readied {
            readied = true;
            get_ready(b, &queue, &chosen);
        }
        let action = queue.remove(0);
        b.arena.pending = Some(queue.iter().filter(|a| a.kind != 1).count() as i64);
        b.arena.queue = queue.iter().filter(|a| a.kind == 2).filter_map(|a| chosen_mon(&chosen, a.choice.spot())).collect(); // Round
        let (side, slot) = action.choice.spot();
        let now = if b.arena.swapped[side] { 1 - slot } else { slot }; // Ally Switch moved it (042)
        let Some(who) = b.at(side, now) else { continue };
        if b.mon(who).fainted() || chosen_mon(&chosen, (side, slot)) != Some(who) {
            continue;
        }
        if action.kind == 1 {
            rules::evolve(b, who);
            rules::update_all(b);
            continue;
        }
        if action.kind == 2 && !b.arena.choices.iter().any(|(w, _)| *w == who) {
            continue; // it fainted, and Revival Blessing brought it back: no move this turn (051)
        }
        if b.arena.after_you == Some(who) {
            b.arena.after_you = None; // its turn has come (051)
        }
        run_action(b, who, action.choice);
        rules::update_all(b);
        if turns::again(b) {
            rules::update_all(b); // Instruct (053)
        }
        if check_winner(b) {
            b.arena.pending = None;
            b.arena.choices.clear();
            return Ok(());
        }
    }
    b.arena.pending = None;
    b.arena.choices.clear();
    let hp_before: Vec<(Who, i64)> = b.all_active().into_iter().map(|w| (w, b.mon(w).hp)).collect();
    run_residuals(b);
    // Emergency Exit after end-of-turn damage (037)
    for side in 0..2 {
        for (_, who) in b.alive_active(side) {
            let before = hp_before.iter().find(|(w, _)| *w == who).map_or(0, |(_, hp)| *hp);
            if crate::moves::exits(b, who, before) {
                crate::moves::emergency_exit(b, who);
            }
        }
    }
    for side in &mut b.sides {
        for m in &mut side.team {
            m.failed_last_turn = std::mem::take(&mut m.move_failed); // this turn's failures are the turn before's now (034)
        }
    }
    rules::update_all(b);
    request_replacements(b);
    check_winner(b);
    forget_facts(b);
    Ok(())
}
