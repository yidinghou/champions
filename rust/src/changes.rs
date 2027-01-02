//! Moves that change an ability or a type (engine/handlers/changes.py, 053).

use crate::data::{data, intern, Id};
use crate::effects::{fails, on_switch_in, NOT_GIVEN, NOT_REPLACED};
use crate::forms;
use crate::moves::Ctx;
use crate::rules::{checked, yet_to_move};
use crate::state::{Battle, Volatile, Who, V};

/// `who` has `ability` until it leaves the field, and it starts.
fn give_ability(b: &mut Battle, who: Who, ability: Id, id: Id, how: (Id, V)) {
    if b.mon(who).ability == "illusion" {
        forms::show_itself(b, who);
    }
    b.mon_mut(who).borrow_ability(ability);
    b.log_mon("ability", who, [("ability", V::S(ability)), ("move", V::S(id)), how]);
    on_switch_in(b, who);
}

fn type_word(kind: usize) -> Id {
    intern(&data().type_name(kind).to_lowercase())
}

fn already(kind: usize) -> Id {
    intern(&format!("already_{}", type_word(kind)))
}

/// Returns false if `key` isn't one of these.
pub fn on_hit(b: &mut Battle, ctx: &mut Ctx, key: Id) -> bool {
    let (user, t, id) = (ctx.user, ctx.current, ctx.mv.id);
    let (mine, theirs) = (b.mon(user).ability, b.mon(t).ability);
    match key {
        "sets_ability" => {
            let Some(new) = ctx.fx.sets_ability else { return true };
            if theirs == new || theirs == "truant" || NOT_REPLACED.contains(&theirs) {
                fails(b, ctx, "ability_stays");
            } else {
                give_ability(b, t, new, id, ("given", V::B(true)));
                if new == "insomnia" && b.mon(t).status == Some("slp") {
                    b.cure_status(t);
                }
            }
        }
        "entrainment" => {
            if theirs == mine || theirs == "truant" || NOT_REPLACED.contains(&theirs) || NOT_GIVEN.contains(&mine) {
                fails(b, ctx, "ability_stays");
            } else {
                give_ability(b, t, mine, id, ("given", V::B(true)));
            }
        }
        "role_play" => {
            if theirs == mine || NOT_GIVEN.contains(&theirs) || NOT_REPLACED.contains(&mine) {
                fails(b, ctx, "cannot_copy");
            } else {
                let from = V::S(b.mon(t).id);
                give_ability(b, user, theirs, id, ("copied_from", from));
            }
        }
        "gastro_acid" => {
            if NOT_REPLACED.contains(&theirs) {
                fails(b, ctx, "ability_stays");
            } else {
                give_ability(b, t, "noability", id, ("given", V::B(true)));
                b.mon_mut(t).set_vol("gastroacid", Volatile::True);
            }
        }
        "conversion" => {
            let Some(new) = checked(b.mon(user).moves[0]).kind else { return true };
            if b.mon(user).types.contains(&new) {
                fails(b, ctx, already(new));
            } else {
                b.retype(user, vec![new]);
            }
        }
        "conversion2" => {
            let hit = b.mon(t).last_move.and_then(|last| checked(last).kind);
            let d = data();
            let mut open: Vec<usize> = (0..d.types.len())
                .filter(|new| hit.is_some_and(|hit| d.chart(hit, *new) < 1.0) && !b.mon(user).types.contains(new))
                .collect();
            open.sort_by_key(|new| d.type_name(*new));
            if open.is_empty() {
                fails(b, ctx, "no_type_to_take");
            } else {
                let new = open[b.choose(open.len(), "conversion2")];
                b.retype(user, vec![new]);
            }
        }
        "reflect_type" => {
            let types = b.mon(t).types.clone();
            if types.is_empty() {
                fails(b, ctx, "no_type_to_take");
            } else {
                b.retype(user, types);
                if let Some(added) = b.mon(t).vol("addedtype").cloned() {
                    b.mon_mut(user).set_vol("addedtype", added);
                }
            }
        }
        "adds_type" => {
            let Some(new) = ctx.fx.new_type else { return true };
            if b.mon(t).types.contains(&new) {
                fails(b, ctx, already(new));
            } else {
                // one type on top of its own: the last one given
                let old = match b.mon(t).vol("addedtype") {
                    Some(Volatile::Name(old)) => data().type_index(old),
                    _ => None,
                };
                let types = b.mon(t).types.iter().copied().filter(|k| Some(*k) != old).chain([new]).collect();
                b.retype(t, types);
                b.mon_mut(t).set_vol("addedtype", Volatile::Name(type_word(new)));
            }
        }
        "electrify" => {
            if yet_to_move(b, t) {
                b.add_volatile(t, "electrify", Volatile::True);
            } else {
                fails(b, ctx, "target_already_moved");
            }
        }
        _ => return false,
    }
    true
}
