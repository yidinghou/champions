"""What the explorer's endpoints do. Nothing here keeps game state: every request carries the state it is about."""
from __future__ import annotations

import threading

from .. import rustbin
from ..engine import game, pretty
from ..engine.actions import from_dict
from ..engine.errors import Unsupported
from ..engine.recorder import frame_state, record_replace, record_turn
from ..engine.replay import restore, snapshot
from ..engine.steps import arena_view, board_view, turn_steps
from ..solver.native import solve_mcts
from ..solver.rollout import ROOT
from . import board

LISTED = 6                  # options per side: the grid's rows and columns
SEARCH_SEED = 1
MAX_BUDGET = 120
LOG_LINES = 80

# One recorded turn at a time: the turn recorder replaces engine functions while it records, so two recordings must
# never overlap. Searches don't take it: each is its own Rust process.
RECORDER_LOCK = threading.Lock()


class ApiError(Exception):
    """A request the explorer refuses. The server sends it as a 400 with the message."""


def over(battle):
    return battle.winner is not None or battle.turn >= game.MAX_TURNS


def log_lines(events):
    """The battle-log lines of some events, without the random rolls."""
    pretty.set_color(False)
    return [line.strip() for line in pretty.render_turn(list(events))][:LOG_LINES]


def node(battle, before=None, log=None):
    """A state as the page holds it."""
    return {"state": snapshot(battle), "board": board.board(battle), "field": board.field(battle), "before": before,
            "winner": battle.winner, "turn": battle.turn, "steps": [], "arena_before": None,
            "log": log_lines(battle.log) if log is None else log}


def start_node(opening):
    """The state a battle starts at, with how it was reached: the opening (`recorder.record_start`), from an empty
    field."""
    return {**node(opening.battle, before=board_view(opening.before)),
            "arena_before": arena_view(opening.before["arena"]),
            "steps": turn_steps(opening.before, opening.frames, opening.groups)}


def load(request):
    try:
        battle = restore(request["state"])
        game.validate_teams(battle)
    except (KeyError, TypeError, IndexError, AttributeError, ValueError) as e:
        raise ApiError(f"bad state ({type(e).__name__}: {e})") from None
    if over(battle):
        raise ApiError("the game is over")
    return battle


def replace_view(battle, side):
    """What `side` must choose before the game goes on: {slots: its empty slots, options: each {pick (Switch choices),
    view (one slot view per switch)}}, or None when there is nothing to choose."""
    options = game.waiting_options(battle, side)
    if options is None:
        return None
    return {"slots": [c.slot for c in options[0]],
            "options": [{"pick": [c.to_dict() for c in pick], "view": [board.slot_view(battle, c) for c in pick]}
                        for pick in options]}


def _reply(before, boards, after, frames, groups, start, seed, hold=None):
    reply = {"state": snapshot(after), "before": boards, "arena_before": arena_view(before["arena"]),
             "after": board.board(after), "field": board.field(after), "steps": turn_steps(before, frames, groups),
             "log": log_lines(after.log[start:]), "winner": after.winner, "turn": after.turn, "seed": seed}
    if hold is not None:
        reply["replace"] = replace_view(after, hold)
    if getattr(after, "told_sends", None) is not None:         # a real game: who of theirs had to be sent in
        reply["sends"] = after.sends
    if getattr(after, "cards", None) is not None:               # a real game: what each action left, for its card
        upto = lambda group: len(turn_steps(before, [f for f in frames if f["group"] <= group], groups))
        reply["cards"] = [{**c, "lines": log_lines(after.log[slice(*c["events"])]), "upto": upto(c["group"])} for c in after.cards]
    return reply


def play(battle, choices, seed=None, hold=None, rng=None, order=None, sends=None, fixes=None):
    """Play one turn from `battle` and return the step reply. The one place that reply is built. `battle` is left as
    it was. seed: the turn's luck; None uses the battle's own. hold: a side that chooses its own replacements; the reply
    then has `replace` (what it must choose, or None)."""
    before, start = frame_state(battle), len(battle.log)
    boards = board.board(battle)
    with RECORDER_LOCK:
        try:
            after, frames, groups = record_turn(battle, choices, seed, hold, rng, order, sends, fixes)
        except ValueError as e:
            raise ApiError(str(e)) from None
        except (KeyError, TypeError, IndexError, AttributeError) as e:
            raise ApiError(f"bad choices ({type(e).__name__}: {e})") from None
    return _reply(before, boards, after, frames, groups, start, seed, hold)


def replace(battle, side, pick, seed=None):
    """Send in `side`'s chosen replacements after a turn played with that side held, and the other side's in order.
    Replies in the step shape. A pick that isn't one of `replace_view`'s options is refused."""
    options = game.waiting_options(battle, side)
    if options is None:
        raise ApiError("nobody is waiting to come in")
    try:
        wanted = [from_dict(d) for d in pick]
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise ApiError(f"bad pick ({type(e).__name__}: {e})") from None
    if wanted not in options:
        raise ApiError("not a legal replacement")
    before, start = frame_state(battle), len(battle.log)
    boards = board.board(battle)
    with RECORDER_LOCK:
        after, frames, groups = record_replace(battle, side, wanted, seed)
    return _reply(before, boards, after, frames, groups, start, seed)
