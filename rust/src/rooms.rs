//! Gravity, Magic Room, Wonder Room and Fairy Lock (engine/rooms.py, 053). The first three also mark every Pokémon on the
//! field, so that a rule about one Pokémon needs only that Pokémon.

use crate::data::Id;
use crate::state::{Battle, Volatile, Who, V};

/// In the order they count down.
pub const ROOMS: [&str; 4] = ["gravity", "magicroom", "wonderroom", "fairylock"];
const TURNS: [i64; 4] = [5, 5, 5, 2];
pub const MARKS: [&str; 3] = ["gravity", "magicroom", "wonderroom"];
pub const FAIRY_LOCK: usize = 3;

/// Put one up. Returns false if it is up already and stays so.
pub fn start(b: &mut Battle, room: usize, user: Who, id: Id) -> bool {
    let name = ROOMS[room];
    if b.arena.rooms[room] != 0 {
        if name == "gravity" || name == "fairylock" {
            return false;
        }
        end(b, room, "reused", Some(user));
        return true;
    }
    b.arena.rooms[room] = TURNS[room];
    let mon = V::S(b.mon(user).id);
    b.log("field", [("effect", V::S("room")), ("which", V::S(name)), ("start", V::B(true)), ("turns", V::I(TURNS[room])),
                        ("mon", mon), ("cause", V::S(id))]);
    if MARKS.contains(&name) {
        for who in b.all_active() {
            b.mon_mut(who).set_vol(name, Volatile::True);
            if name == "gravity" {
                b.remove_volatile(who, "magnetrise");
                crate::turns::bring_down(b, who);
            }
        }
    }
    true
}

fn end(b: &mut Battle, room: usize, cause: Id, user: Option<Who>) {
    let name = ROOMS[room];
    b.arena.rooms[room] = 0;
    if MARKS.contains(&name) {
        b.sides.iter_mut().flat_map(|s| &mut s.team).for_each(|m| drop(m.pop_vol(name)));
    }
    let mut data = vec![("effect", V::S("room")), ("which", V::S(name)), ("end", V::B(true)), ("cause", V::S(cause))];
    if let Some(user) = user {
        data.push(("mon", V::S(b.mon(user).id)));
    }
    b.log("field", data);
}

/// `who` has come in: what is up is over it too.
pub fn arrive(b: &mut Battle, who: Who) {
    for (room, name) in MARKS.into_iter().enumerate() {
        if b.arena.rooms[room] != 0 {
            b.mon_mut(who).set_vol(name, Volatile::True);
        }
    }
}

/// End of turn: count each down and end it at zero.
pub fn tick(b: &mut Battle) {
    for room in 0..ROOMS.len() {
        match b.arena.rooms[room] {
            0 => {}
            1 => end(b, room, "expired", None),
            _ => b.arena.rooms[room] -= 1,
        }
    }
}
