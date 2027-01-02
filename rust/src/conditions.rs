//! Healing, moves that hold one Pokémon in a condition, and moves about the whole field (engine/handlers/conditions.py, 053).

use crate::calc::{held_down, modify};
use crate::data::{data, intern, Id, ATK, DEF, EVA, SPD, SPE};
use crate::effects::fails;
use crate::moves::Ctx;
use crate::rooms::{self, ROOMS};
use crate::rules::*;
use crate::state::{Battle, Mon, Volatile, Who, V};

/// What Stockpile raises; the volatile counts them in this order.
const STORED: [usize; 2] = [DEF, SPD];

/// Stockpile's layers, 0 to 3. The volatile holds them in two bits, then how many of them raised Defense, then Sp. Def.
pub fn stockpiled(m: &Mon) -> i64 {
    m.vol("stockpile").map_or(0, Volatile::int) & 3
}

fn stockpile(b: &mut Battle, ctx: &mut Ctx) {
    let user = ctx.user;
    let layers = stockpiled(b.mon(user));
    if layers >= 3 {
        return fails(b, ctx, "already_three_layers");
    }
    let mut held = b.mon(user).vol("stockpile").map_or(0, Volatile::int) + 1;
    b.log_mon("volatile", user, [("add", V::S("stockpile")), ("layers", V::I(layers + 1))]);
    b.mon_mut(user).set_vol("stockpile", Volatile::Int(held));
    for (i, stat) in STORED.into_iter().enumerate() {
        if change_stat(b, user, stat, 1, Some(user), Cause::Own) != 0 {
            held += 1 << (2 + 2 * i);
        }
    }
    b.mon_mut(user).set_vol("stockpile", Volatile::Int(held));
}

/// The layers are gone, and the stages that came with them.
pub fn release(b: &mut Battle, user: Who) {
    let held = b.mon(user).vol("stockpile").map_or(0, Volatile::int);
    b.remove_volatile(user, "stockpile");
    for (i, stat) in STORED.into_iter().enumerate() {
        let n = held >> (2 + 2 * i) & 3;
        if n != 0 {
            change_stat(b, user, stat, -n, Some(user), Cause::Own);
        }
    }
}

/// Sparkling Aria: whoever it hurt is burned no more.
pub fn cures_burn(b: &mut Battle, ctx: &Ctx) {
    for t in ctx.targets {
        let m = b.mon(t);
        if t != ctx.user && !b.mon(ctx.user).fainted() && ctx.dealt(m.id) != 0 && !m.fainted() && m.status == Some("brn") {
            b.cure_status(t);
        }
    }
}

/// Could these two be of opposite genders, as far as their species say?
fn may_attract(one: Id, other: Id) -> bool {
    let gender = |name: Id| data().species.get(name).and_then(|s| s.gender);
    let (a, z) = (gender(one), gender(other));
    a != Some("N") && z != Some("N") && (a.is_none() || a != z)
}

/// The target's evasion falls; its side loses its screens, both sides their hazards, the field its terrain.
fn defog(b: &mut Battle, ctx: &mut Ctx) {
    let (user, t, id) = (ctx.user, ctx.current, ctx.mv.id);
    let mut done = false;
    if !b.mon(t).has_vol("substitute") || b.mon(user).ability == "infiltrator" {
        done = change_stat(b, t, EVA, -1, Some(user), Cause::Foe) != 0;
    }
    for name in SCREENS.into_iter().chain(["safeguard"]) {
        done |= remove_condition(b, t.0, name, id);
    }
    for side in [t.0, 1 - t.0] {
        done |= clear_hazards(b, side, id, user);
    }
    if terrain(b).is_some() {
        end_terrain(b, id);
        done = true;
    }
    if !done {
        fails(b, ctx, "no_effect");
    }
}

/// Every Substitute and every hazard goes; the user gains a stage of Attack and Speed.
fn tidy_up(b: &mut Battle, ctx: &mut Ctx) {
    let (user, id) = (ctx.user, ctx.mv.id);
    let mut done = false;
    for who in b.all_active() {
        if b.mon(who).has_vol("substitute") {
            b.remove_volatile(who, "substitute");
            done = true;
        }
    }
    for side in [user.0, 1 - user.0] {
        done |= clear_hazards(b, side, id, user);
    }
    for stat in [ATK, SPE] {
        done |= change_stat(b, user, stat, 1, Some(user), Cause::Own) != 0;
    }
    if !done {
        fails(b, ctx, "no_effect");
    }
}

/// The two sides trade their screens, Tailwind and hazards.
fn court_change(b: &mut Battle, ctx: &mut Ctx) {
    let mut done = false;
    for name in SIDE_CONDITIONS.into_iter().chain(HAZARDS) {
        let [ours, theirs] = [0, 1].map(|side| b.sides[side].pop_condition(name).unwrap_or(0));
        for (side, now) in [(0, theirs), (1, ours)] {
            if now != 0 {
                b.sides[side].set_condition(name, now);
                done = true;
            }
        }
    }
    if done {
        b.log_mon("court", ctx.user, [("move", V::S(ctx.mv.id))]);
    } else {
        fails(b, ctx, "no_effect");
    }
}

/// Returns false if `key` isn't one of these.
pub fn on_hit(b: &mut Battle, ctx: &mut Ctx, key: Id) -> bool {
    let (user, t, id) = (ctx.user, ctx.current, ctx.mv.id);
    let bound_by = |b: &Battle, who: Who, turns| Volatile::Trap { by: b.mon(who).id, turns, dmg: false, band: false };
    let unhealed = |b: &Battle, who: Who| if b.mon(who).hp >= b.mon(who).max_hp { "full_hp" } else { "no_heal" };
    match key {
        "wish" => {
            if !make_wish(b, user) {
                fails(b, ctx, "already_wish");
            }
        }
        "pollen_puff" => {
            // at an ally it gives half its max HP, through a Substitute, and does no damage (`hit_run`)
            if t.0 == user.0 && b.heal(t, b.mon(t).max_hp / 2, Some(id)) == 0 {
                let why = unhealed(b, t);
                fails(b, ctx, why);
            }
        }
        "stockpile" => stockpile(b, ctx),
        "swallow" => {
            let amount = modify(b.mon(user).max_hp, 512 << stockpiled(b.mon(user))); // 1/4, 1/2, all of it
            if b.heal(user, amount, Some(id)) == 0 {
                let why = unhealed(b, user);
                fails(b, ctx, why);
            }
            release(b, user);
        }
        "charge_up" => b.add_volatile(user, "charge", Volatile::True),
        "lock_on" => {
            let aim = bound_by(b, t, Some(2));
            b.add_volatile(user, "lockon", aim);
        }
        "smack_down" => {
            let m = b.mon(t);
            if m.fainted() || m.has_vol("smackdown") {
                return true;
            }
            let up = (m.has_type("flying") || m.ability == "levitate" || m.ability == "eelevate") && !held_down(m);
            let up = up || m.has_vol("magnetrise");
            if crate::turns::bring_down(b, t) || up {
                b.remove_volatile(t, "magnetrise");
                b.add_volatile(t, "smackdown", Volatile::True);
            }
        }
        "spite" => {
            if spite(b, t, id, ctx.fx.spite) == 0 {
                fails(b, ctx, "no_pp_to_lose");
            }
        }
        "attract" => {
            if b.mon(t).ability == "oblivious" {
                immune(b, t, Some(id), Some("oblivious"));
            } else if b.mon(t).has_vol("attract") {
                fails(b, ctx, "already_attract");
            } else if !may_attract(b.mon(user).species, b.mon(t).species) {
                fails(b, ctx, "genders");
            } else {
                let love = bound_by(b, user, None);
                b.add_volatile(t, "attract", love);
            }
        }
        "jaw_lock" => {
            // neither can leave while the other stays; nothing if either is a Ghost type or held already
            let loose = |who: Who| !b.mon(who).fainted() && !b.mon(who).has_type("ghost") && !b.mon(who).has_vol("trapped");
            if loose(user) && loose(t) {
                for (who, by) in [(user, t), (t, user)] {
                    let hold = bound_by(b, by, None);
                    b.add_volatile(who, "trapped", hold);
                }
            }
        }
        "destiny_bond" => b.add_volatile(user, "destinybond", Volatile::True),
        "room" => {
            if let Some(room) = ctx.fx.room {
                if !rooms::start(b, room, user, id) {
                    fails(b, ctx, intern(&format!("already_{}", ROOMS[room])));
                }
            }
        }
        "defog" => defog(b, ctx),
        "tidy_up" => tidy_up(b, ctx),
        "court_change" => court_change(b, ctx),
        _ => return false,
    }
    true
}
