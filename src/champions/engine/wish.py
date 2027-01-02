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


# ---- Wish (053): at the end of the next turn, whoever stands at the place it was made from gets half its maker's max HP.
# State: `conditions["wish0"]` or `["wish1"]`, by the place: ten times the HP it gives, plus the ends of turn still to come.

def make(battle, mon):
    """`mon` makes a wish at its place. Returns False if one is already waiting there."""
    side = battle.sides[mon.side]
    name = f"wish{side.active.index(mon.idx)}"
    if name in side.conditions:
        return False
    side.conditions[name] = max(1, mon.max_hp // 2) * 10 + 2
    battle.log_event("field", effect="side", which=name, side=mon.side, start=True, mon=mon.ref, cause="wish")
    return True


def come_true(battle):
    """End of the turn, after the weather."""
    for i, side in enumerate(battle.sides):
        for slot in range(len(side.active)):
            name = f"wish{slot}"
            held = side.conditions.get(name)
            if held is None:
                continue
            if held % 10 > 1:
                side.conditions[name] = held - 1
                continue
            side.conditions.pop(name)
            mon = side.mon_at(slot)
            battle.log_event("field", effect="side", which=name, side=i, end=True, cause="wish", **({"mon": mon.ref} if mon else {}))
            if mon is not None and not mon.fainted:
                mon.heal(held // 10, cause="wish")
