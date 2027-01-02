//! Moves that hold their user, wait, use another move or watch the turn (053, step 3): engine/locked.py, future.py, calls.py,
//! handlers/turns.py and `charge.bring_down`.

use crate::calc::Used;
use crate::data::{data, Id};
use crate::effects::{self, fails};
use crate::few::Few;
use crate::moves::{self, Ctx, CRIT_UP};
use crate::rules::*;
use crate::state::{Battle, Volatile, Who, V};

/// Future Sight, one for each place: ten times who used it (six times its side plus its team index), plus the ends of turn left.
pub const FUTURES: [&str; 2] = ["future0", "future1"];
const PARTY: usize = 6;
const TRANSFORM_PP: i64 = 5;

// ---- Outrage and its like, Uproar ----

/// The lock lets go: confusion, unless it was cut short.
fn let_go(b: &mut Battle, who: Who) {
    let Some(Volatile::Rampage { mv, turns, .. }) = b.mon(who).vol("rampage").cloned() else { return };
    b.remove_volatile(who, "rampage");
    if turns <= 1 {
        apply_volatile(b, who, "confusion", who, mv, false);
    }
}

/// After the move, whether it landed or not.
pub fn after(b: &mut Battle, ctx: &Ctx) {
    let user = ctx.user;
    if b.mon(user).fainted() || !ctx.used || !b.on_field(user) {
        return;
    }
    if ctx.fx.uproar && ctx.landed && !b.mon(user).has_vol("uproar") {
        b.add_volatile(user, "uproar", Volatile::Int(3));
    }
    if !ctx.fx.rampage {
        return;
    }
    match b.mon_mut(user).vol_mut("rampage") {
        Some(Volatile::Rampage { turns, held, .. }) => {
            if ctx.landed && *turns >= 2 {
                *held = 2;
            }
            if *held <= 1 {
                let_go(b, user);
            }
        }
        _ if ctx.landed => {
            let turns = b.randint(2, 3, "rampage");
            b.add_volatile(user, "rampage", Volatile::Rampage { mv: ctx.mv.id, turns, held: 2 });
        }
        _ => {}
    }
}

/// End of turn. Sleep ends a rampage with no confusion, Throat Chop an uproar.
pub fn tick(b: &mut Battle, who: Who) {
    let asleep = b.mon(who).status == Some("slp");
    if let Some(Volatile::Rampage { turns, held, .. }) = b.mon_mut(who).vol_mut("rampage") {
        *held -= 1;
        if *held <= 0 {
            let_go(b, who);
        } else if asleep {
            b.remove_volatile(who, "rampage");
        } else {
            *turns -= 1;
        }
    }
    if let Some(left) = b.mon(who).vol("uproar").map(|v| v.int() - 1) {
        b.mon_mut(who).set_vol("uproar", Volatile::Int(left));
        if left <= 0 || b.mon(who).has_vol("throatchop") {
            b.remove_volatile(who, "uproar");
        }
    }
}

/// Uproar wakes everyone on the field as it goes off.
pub fn rouse(b: &mut Battle, ctx: &mut Ctx) {
    if ctx.fx.uproar && !ctx.targets.is_empty() {
        for who in b.all_active() {
            if b.mon(who).status == Some("slp") {
                b.cure_status(who);
            }
        }
    }
}

// ---- Future Sight ----

/// What Future Sight does on the turn it is used is only this.
pub fn lay(b: &mut Battle, ctx: &mut Ctx) {
    if !ctx.fx.future_sight {
        return;
    }
    let (user, target) = (ctx.user, ctx.targets[0]);
    if let Some(name) = b.slot_of(target).map(|slot| FUTURES[slot]) {
        if b.sides[target.0].condition(name) != 0 {
            fail(b, user, Some(ctx.mv.id), "already_futuresight");
        } else {
            b.sides[target.0].set_condition(name, ((user.0 * PARTY + user.1) * 10 + 3) as i64);
            let by = V::S(b.mon(user).id);
            side_event(b, name, target.0, vec![("start", V::B(true)), ("mon", by), ("cause", V::S("futuresight"))]);
        }
    }
    ctx.stop();
}

/// End of the turn, after the weather.
pub fn strike(b: &mut Battle) {
    for side in 0..2 {
        for (slot, name) in FUTURES.into_iter().enumerate() {
            let held = b.sides[side].condition(name);
            if held == 0 {
                continue;
            }
            if held % 10 > 1 {
                b.sides[side].set_condition(name, held - 1);
                continue;
            }
            b.sides[side].pop_condition(name);
            let (by, here) = ((held / 10) as usize, b.at(side, slot));
            let user = (by / PARTY, by % PARTY);
            let mut data = vec![("end", V::B(true)), ("cause", V::S("futuresight"))];
            data.extend(here.map(|who| ("mon", V::S(b.mon(who).id))));
            side_event(b, name, side, data);
            if let Some(target) = here.filter(|w| *w != user && !b.mon(*w).fainted()) {
                moves::land_late(b, user, target, "futuresight");
            }
        }
    }
}

// ---- Sleep Talk, Copycat and Instruct ----

/// `ctx.user` uses this move: remember what Copycat and Instruct will ask, if anyone here knows them.
pub fn note(b: &mut Battle, ctx: &Ctx, called: bool) {
    let known = |id: &str| b.sides.iter().any(|s| s.team.iter().any(|m| m.moves.iter().any(|x| *x == id)));
    let (copies, repeats) = (known("copycat"), !called && known("instruct"));
    if copies {
        b.arena.last_used = Some(ctx.mv.id);
    }
    if repeats {
        match ctx.chosen {
            Some(spot) => b.mon_mut(ctx.user).set_vol("lastaim", Volatile::Spot(spot)),
            None => drop(b.mon_mut(ctx.user).pop_vol("lastaim")),
        }
    }
}

fn flagged(id: Id, flags: &[&str]) -> bool {
    checked(id).flags.iter().any(|f| flags.contains(f))
}

/// The move Sleep Talk or Copycat uses, or None.
pub fn picked(b: &mut Battle, ctx: &Ctx) -> Option<Id> {
    if ctx.fx.calls == Some("sleeptalk") {
        let open: Few<Id> = b.mon(ctx.user).moves.iter().copied().filter(|m| !flagged(m, &["nosleeptalk", "charge"])).collect();
        return if open.is_empty() { None } else { Some(open[b.choose(open.len(), "sleeptalk")]) };
    }
    ctx.before.filter(|last| !flagged(last, &["failcopycat"]))
}

/// Why Instruct can't have `t` use its last move again, or None.
fn cannot_repeat(b: &Battle, t: Who) -> Option<Id> {
    let m = b.mon(t);
    let Some(last) = m.last_move else { return Some("no_last_move") };
    if flagged(last, &["failinstruct", "charge", "recharge"]) || m.facts.focus.is_some() {
        return Some("cannot_repeat");
    }
    out_of_pp(m, last).then_some("no_pp")
}

/// The Pokémon Instruct pointed at uses its last move at once; what it chose still comes in its own time. True if it acted.
pub fn again(b: &mut Battle) -> bool {
    let Some(who) = b.arena.instructed.take() else { return false };
    if !b.has_living(0) || !b.has_living(1) || b.mon(who).fainted() || !b.on_field(who) || cannot_act(b.mon(who)) {
        return false;
    }
    let Some(last) = b.mon(who).last_move else { return false };
    let aim = match b.mon(who).vol("lastaim") {
        Some(Volatile::Spot(spot)) => Some(*spot),
        _ => None,
    };
    let id = forced_move(b.mon(who), last);
    moves::run_move(b, who, id, aim, None, true);
    true
}

/// Smack Down and Gravity: a Pokémon in the sky for Fly or Bounce falls, and if it was about to strike it doesn't.
pub fn bring_down(b: &mut Battle, who: Who) -> bool {
    if hidden(b.mon(who)) != Some("sky") {
        return false;
    }
    b.remove_volatile(who, "charging");
    b.arena.choices.retain(|(w, _)| *w != who);
    true
}

// ---- what they do as they land ----

/// `user` becomes `t` until it leaves: types, stats, stages, ability and moves. HP and item stay its own.
/// how: the move or the ability that did it. False: it can't.
fn become_it(b: &mut Battle, user: Who, t: Who, how: (Id, V)) -> bool {
    if [user, t].iter().any(|w| b.mon(*w).has_vol("transformed") || b.mon(*w).has_vol("illusion")) {
        return false;
    }
    let to = b.mon(t).clone();
    let m = b.mon_mut(user);
    m.set_vol("transformed", Volatile::Name(crate::forms::look(&to)));
    if !m.has_vol("own_moves") {
        let own = Volatile::Moves { moves: m.moves.clone(), pp: m.pp.clone() };
        m.set_vol("own_moves", own);
    }
    m.pp = to.moves.iter().map(|id| data().move_pp.get(id).copied().unwrap_or(0).min(TRANSFORM_PP)).collect();
    m.moves.clone_from(&to.moves);
    for name in ["choicelock", "used"].into_iter().chain(CRIT_UP) {
        m.pop_vol(name);
    }
    b.log_mon("transform", user, [("target", V::S(to.id))]);
    for stat in 0..5 {
        b.mon_mut(user).restat(stat, to.stats[stat + 1]);
    }
    b.retype(user, match to.vol("roost") {
        Some(Volatile::Types(own)) if !own.is_empty() => own.clone(),
        _ => to.types.clone(),
    });
    let m = b.mon_mut(user);
    m.stages = to.stages;
    m.times_attacked = to.times_attacked;
    for name in ["addedtype"].into_iter().chain(CRIT_UP) {
        if let Some(v) = to.vol(name) {
            m.set_vol(name, v.clone());
        }
    }
    if to.ability != b.mon(user).ability {
        b.mon_mut(user).borrow_ability(to.ability);
        b.log_mon("ability", user, [("ability", V::S(to.ability)), how, ("copied_from", V::S(to.id))]);
        effects::on_switch_in(b, user);
    }
    true
}

fn transform(b: &mut Battle, ctx: &mut Ctx) {
    if !become_it(b, ctx.user, ctx.current, ("move", V::S(ctx.mv.id))) {
        fails(b, ctx, "cannot_transform");
    }
}

/// Coming in, Ditto becomes the foe across from it: the one in the same slot. Only coming in does it, not Skill Swap.
pub fn imposter(b: &mut Battle, who: Who) {
    let Some(slot) = b.sides[who.0].active.iter().position(|i| *i == Some(who.1)) else { return };
    let Some(idx) = b.sides[1 - who.0].active.get(slot).copied().flatten() else { return };
    let t = (1 - who.0, idx);
    if !b.mon(t).fainted() && !b.mon(t).has_vol("substitute") {
        become_it(b, who, t, ("cause", V::S("imposter")));
    }
}

/// Returns false if `key` isn't one of these.
pub fn on_hit(b: &mut Battle, ctx: &mut Ctx, key: Id) -> bool {
    match key {
        "instruct" => match cannot_repeat(b, ctx.current) {
            Some(reason) => fails(b, ctx, reason),
            None => {
                b.arena.instructed = Some(ctx.current);
                b.log_mon("order", ctx.current, [("move", V::S(ctx.mv.id))]);
            }
        },
        "transform" => transform(b, ctx),
        _ => return false,
    }
    true
}

/// Struggle: a quarter of its user's max HP, which nothing prevents.
pub fn struggled(b: &mut Battle, ctx: &Ctx) {
    if ctx.landed && !b.mon(ctx.user).fainted() {
        let cost = ((b.mon(ctx.user).max_hp + 2) / 4).max(1);
        b.take(ctx.user, cost, Some("struggle"));
    }
}

/// Earthquake at a Pokémon underground, Surf at one underwater: twice the damage.
pub fn hits_hidden(mv: &Used, target: &crate::state::Mon) -> bool {
    matches!(mv.reaches, Some("under" | "water")) && hidden(target) == mv.reaches
}
