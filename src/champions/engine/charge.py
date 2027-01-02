"""Two-turn moves that charge in place: the charge turn.

A move with a `charge` entry (effects_table.py) is used on one turn and hits on the next. Between the two, the
Pokemon holds its charge in `volatiles["charging"]` as {move, target}. It isn't a volatile status in the game's
sense: it lives there so that switching, fainting, cloning, snapshots and the search's state key handle it with no
code of their own. `decisions.locked_move` reads it, and legal choices and validation offer nothing else.
"""
from __future__ import annotations

from . import arena
from .decisions import CHARGING, hidden
from .stages import change_stat

# The game's line on the charge turn (Showdown's move texts). The log and the explorer both show it.
PREPARE_LINES = {
    "electroshot": "absorbed electricity!",
    "meteorbeam": "is overflowing with space power!",
    "solarbeam": "absorbed light!",
    "solarblade": "absorbed light!",
    "skyattack": "became cloaked in a harsh light!",
    "phantomforce": "vanished instantly!",
    "dig": "burrowed its way under the ground!",
    "dive": "hid underwater!",
    "fly": "flew up high!",
    "bounce": "sprang up!",
}


def prepare_text(move_id):
    if move_id in PREPARE_LINES:
        return PREPARE_LINES[move_id]
    from .pretty import move_name
    return f"is charging {move_name(move_id)}"


def charge_turn(ctx):
    """The first turn of a charge move: announce it, take its boost and wait, unless this weather skips the wait
    (read now, when the move is used). Returns True if the move waits."""
    battle, user, entry = ctx.battle, ctx.user, ctx.effects["charge"]
    battle.log_event("prepare", mon=user.ref, move=ctx.move_id)
    for stat, n in entry.get("boost", {}).items():
        change_stat(battle, user, stat, n, source=user, cause="self")
    if entry.get("skip") and arena.weather_for(battle, user) == entry["skip"]:
        return False
    user.add_volatile(CHARGING, {"move": ctx.move_id, "target": list(ctx.chosen) if ctx.chosen else None})
    return True


def bring_down(battle, mon):
    """Smack Down and Gravity: a Pokémon in the sky for Fly or Bounce falls, and if it was about to strike it doesn't (053)."""
    if hidden(mon) != "sky":
        return False
    mon.remove_volatile(CHARGING)
    battle.arena.get("choices", {}).pop((mon.side, mon.idx), None)
    return True
