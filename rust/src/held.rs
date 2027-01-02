//! Moves about held items (engine/handlers/held.py, 053): thieves, Fling, Recycle and the ones that make berries be eaten.

use crate::data::{data, Id, DEF};
use crate::effects::{bite, fails, MENTAL_HERB_CURES};
use crate::moves::Ctx;
use crate::rules::*;
use crate::state::{Battle, Mon, Volatile, Who, V};

pub fn has_berry(m: &Mon) -> bool {
    m.item.is_some_and(|i| i.ends_with("berry"))
}

/// Fling's power now: 0 with nothing to throw, in Magic Room, or with its own Mega Stone in hand.
pub fn fling_power(m: &Mon) -> i64 {
    m.using().filter(|_| can_lose(m)).map_or(0, |item| data().fling.get(item).copied().unwrap_or(30))
}

/// It eats the berry it holds, whether it needs it or not (Teatime, Stuff Cheeks).
fn eat_up(b: &mut Battle, who: Who) {
    if let Some(item) = b.mon(who).item {
        consume(b, who, "eat", None);
        bite(b, who, item);
    }
}

/// Thief, Covet: an item for a user that holds none, even from a target the hit knocked out. Not through a Substitute.
pub fn steals(b: &mut Battle, ctx: &Ctx) {
    let user = ctx.user;
    for t in ctx.targets {
        if b.mon(user).fainted() || b.mon(user).item.is_some() || ctx.dealt(b.mon(t).id) == 0 {
            return;
        }
        let item = b.mon(t).item;
        if can_lose(b.mon(t)) && item.is_some_and(|i| can_get(b.mon(user), i)) {
            let (me, from) = (b.mon(user).id, b.mon(t).id);
            take_item(b, t, "thief", me);
            b.mon_mut(user).item = item;
            b.log_mon("item", user, [("item", V::opt(item)), ("cause", V::S("thief_got")), ("by", V::S(from))]);
        }
    }
}

/// Fling's item has left its user's hand, whatever became of the move.
pub fn throw(b: &mut Battle, ctx: &mut Ctx) -> Option<Id> {
    let item = ctx.flung.take()?;
    let m = b.mon_mut(ctx.user);
    m.item = None;
    m.pop_vol("choicelock");
    b.log_mon("item", ctx.user, [("item", V::S(item)), ("cause", V::S("flung"))]);
    left_empty(b.mon_mut(ctx.user));
    remember(b.mon_mut(ctx.user), item);
    Some(item)
}

/// Whoever it hits eats a berry, and has what some other items do done to it.
fn flings(b: &mut Battle, ctx: &mut Ctx) {
    let Some(item) = throw(b, ctx) else { return };
    let (user, t, id) = (ctx.user, ctx.current, ctx.mv.id);
    if b.mon(t).fainted() {
        return;
    }
    let status = match item {
        "flameorb" => Some("brn"),
        "lightball" => Some("par"),
        "poisonbarb" => Some("psn"),
        "toxicorb" => Some("tox"),
        _ => None,
    };
    if item.ends_with("berry") {
        bite(b, t, item);
    } else if let Some(status) = status {
        try_set_status(b, t, status, Some(user), Some(id), false);
    } else if item == "kingsrock" {
        if !b.arena.moved.contains(&b.mon(t).id) && b.mon(t).ability != "innerfocus" {
            b.add_volatile(t, "flinch", Volatile::True);
        }
    } else if item == "mentalherb" {
        for name in MENTAL_HERB_CURES {
            b.remove_volatile(t, name);
        }
    } else if item == "whiteherb" {
        b.mon_mut(t).stages.iter_mut().for_each(|s| *s = (*s).max(0));
    }
}

/// Everyone on the field that holds a berry eats it, Unnerve or not.
fn teatime(b: &mut Battle, ctx: &mut Ctx) {
    let (user, id) = (ctx.user, ctx.mv.id);
    let mut eating = Vec::new();
    for who in b.all_active() {
        if !has_berry(b.mon(who)) {
            continue;
        }
        if let Some(why) = out_of_reach(user, Some(id), b, who, None) {
            b.log_mon("missed", who, [("move", V::S(id)), ("reason", V::S(why))]);
        } else if good_as_gold(b.mon(user), b.mon(who)) {
            let ability = b.mon(who).ability;
            immune(b, who, Some(id), Some(ability));
        } else {
            eating.push(who);
        }
    }
    if eating.is_empty() {
        fails(b, ctx, "no_berry");
    }
    for who in eating {
        eat_up(b, who);
    }
}

/// Returns false if `key` isn't one of these.
pub fn on_hit(b: &mut Battle, ctx: &mut Ctx, key: Id) -> bool {
    let (user, t, id) = (ctx.user, ctx.current, ctx.mv.id);
    match key {
        "flings" => flings(b, ctx),
        "recycle" => {
            // the last item it used is in its hands again; not one that was knocked off or stolen
            let last = match b.mon(user).vol("lastitem") {
                Some(Volatile::Name(item)) if b.mon(user).item.is_none() => *item,
                _ => {
                    fails(b, ctx, "nothing_to_recycle");
                    return true;
                }
            };
            b.mon_mut(user).pop_vol("lastitem");
            b.mon_mut(user).item = Some(last);
            b.log_mon("item", user, [("item", V::S(last)), ("cause", V::S("recycled"))]);
        }
        "corrosive_gas" => {
            if can_lose(b.mon(t)) {
                let by = b.mon(user).id;
                take_item(b, t, "corroded", by);
            } else {
                fail(b, t, Some(id), "no_item_to_lose");
            }
        }
        "teatime" => teatime(b, ctx),
        "stuff_cheeks" => {
            // it keeps the berry if Defense can't change
            if change_stat(b, user, DEF, 2, Some(user), Cause::Own) == 0 {
                fails(b, ctx, "stats_maxed");
            } else {
                eat_up(b, user);
            }
        }
        _ => return false,
    }
    true
}
