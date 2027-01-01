"""Healing Wish (051): the user faints, and the next Pokémon to stand in its place that is hurt or has a status is healed
in full, before hazards touch it. One at full health leaves it waiting for the next.

State: `battle.sides[i].conditions["healingwish"]` = the places it waits at, 1 for the left, 2 for the right, 3 for both.
It doesn't count down. Showdown's rules (data/moves.ts healingwish).
"""
NAME = "healingwish"


def leave(battle, mon):
    """`mon` leaves a wish at its place."""
    side = battle.sides[mon.side]
    side.conditions[NAME] = side.conditions.get(NAME, 0) | 1 << side.active.index(mon.idx)
    battle.log_event("field", effect="side", which=NAME, side=mon.side, start=True, mon=mon.ref, cause=NAME)


def arrive(battle, mon):
    """`mon` now stands at its place, by coming in or by Ally Switch."""
    side = battle.sides[mon.side]
    here = 1 << side.active.index(mon.idx)
    waiting = side.conditions.get(NAME, 0)
    if not waiting & here or mon.fainted or (mon.hp == mon.max_hp and not mon.status):
        return
    mon.heal(mon.max_hp, cause=NAME)
    mon.cure_status()
    if waiting - here:
        side.conditions[NAME] = waiting - here
    else:
        side.conditions.pop(NAME)
    battle.log_event("field", effect="side", which=NAME, side=mon.side, end=True, mon=mon.ref, cause=NAME)
