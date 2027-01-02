"""What lies over the whole field besides weather, terrain and Trick Room (053): Gravity, Magic Room, Wonder Room, Fairy Lock.

State: `battle.arena[name]` = turns left, the one it was set on counted. The first three also leave a mark of the same name in
the volatiles of every Pokémon on the field, kept in step here, so that a rule about one Pokémon (is it grounded, has it the
use of its item, what is its Defense) needs only that Pokémon. Showdown's rules; Gravity and Fairy Lock can't be set again
while up, the two rooms end if they are.
"""
from __future__ import annotations

ROOMS = {"gravity": 5, "magicroom": 5, "wonderroom": 5, "fairylock": 2}      # turns; also the order they count down in
ROOM_NAMES = {"gravity": "Gravity", "magicroom": "Magic Room", "wonderroom": "Wonder Room", "fairylock": "Fairy Lock"}
MARKS = ("gravity", "magicroom", "wonderroom")


def start(battle, name, user, move_id):
    """Put `name` up. Returns False if it is up already and stays so."""
    if name in battle.arena:
        if name in ("gravity", "fairylock"):
            return False
        end(battle, name, "reused", user)
        return True
    from . import charge
    battle.arena[name] = ROOMS[name]
    battle.log_event("field", effect="room", which=name, start=True, turns=ROOMS[name], mon=user.ref, cause=move_id)
    if name in MARKS:
        for side in battle.sides:
            for _, mon in side.alive_active():
                mon.volatiles[name] = True
                if name == "gravity":
                    mon.remove_volatile("magnetrise")
                    charge.bring_down(battle, mon)
    return True


def end(battle, name, cause, user=None):
    battle.arena.pop(name)
    for side in battle.sides:
        for mon in side.team:
            mon.volatiles.pop(name, None) if name in MARKS else None
    battle.log_event("field", effect="room", which=name, end=True, cause=cause, **({"mon": user.ref} if user else {}))


def arrive(battle, mon):
    """`mon` has come in: what is up is over it too."""
    for name in MARKS:
        if name in battle.arena:
            mon.volatiles[name] = True


def tick(battle):
    """End of turn: count each down and end it at zero."""
    for name in ROOMS:
        left = battle.arena.get(name)
        if left is None:
            continue
        if left > 1:
            battle.arena[name] = left - 1
        else:
            end(battle, name, "expired")
