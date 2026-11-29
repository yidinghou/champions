"""What the explorer's endpoints do. Nothing here keeps game state: every request carries the state it is about."""
from __future__ import annotations

import threading

from ..engine import game, pretty
from ..engine.actions import from_dict
from ..engine.replay import restore, snapshot
from ..engine.rng import Rng
from ..solver.mcts import solve_mcts
from ..solver.rollout import ROOT
from . import board

LISTED = 6                  # options per side: the grid's rows and columns
SEARCH_SEED = 1
MAX_BUDGET = 120
LOG_LINES = 80

# One search or turn at a time. Spec 003's turn recorder wraps engine functions that the Python search also calls,
# so the two must never overlap.
ENGINE_LOCK = threading.Lock()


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
            "winner": battle.winner, "turn": battle.turn, "steps": [],
            "log": log_lines(battle.log) if log is None else log}


def _load(request):
    try:
        battle = restore(request["state"])
        game.validate_teams(battle)
    except (KeyError, TypeError, IndexError, AttributeError, ValueError) as e:
        raise ApiError(f"bad state ({type(e).__name__}: {e})") from None
    if over(battle):
        raise ApiError("the game is over")
    return battle


def _options(battle, combos, mix, scores):
    """The LISTED options with the biggest shares, biggest first, and their indexes in the search's table."""
    order = sorted(range(len(combos)), key=lambda k: -mix[k])[:LISTED]
    return order, [{"combo": [board.slot_view(battle, c) for c in combos[k]],
                    "choices": [c.to_dict() for c in combos[k]], "p": mix[k], "score": scores[k]} for k in order]


def analyze(request, workers=1, search=solve_mcts):
    budget = request.get("budget", 3)
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not 0 < budget <= MAX_BUDGET:
        raise ApiError(f"budget must be between 0 and {MAX_BUDGET} seconds")
    battle = _load(request)
    with ENGINE_LOCK:
        r = search(battle, budget=budget, seed=SEARCH_SEED, root=ROOT, workers=workers)
    if not r.row_actions or not r.col_actions or not r.row_actions[0] + r.col_actions[0]:
        raise ApiError("no choices to analyze")
    x, y, matrix, counts = r.row_mix, r.col_mix, r.matrix, r.stats.counts
    row_scores = [sum(q * v for q, v in zip(y, matrix[i])) for i in range(len(x))]
    col_scores = [-sum(x[i] * matrix[i][j] for i in range(len(x))) for j in range(len(y))]
    rows, options = _options(battle, r.row_actions, x, row_scores)
    cols, col_options = _options(battle, r.col_actions, y, col_scores)
    return {"value": r.value, "iterations": r.stats.iterations, "options": options,
            "table": {"cols": col_options, "cells": [[matrix[i][j] for j in cols] for i in rows],
                      "tries": [[counts[i][j] for j in cols] for i in rows]}}


def _choices(request, name):
    value = request.get(name)
    try:
        if not isinstance(value, list):
            raise TypeError(f"{name} must be a list")
        return [from_dict(d) for d in value]
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise ApiError(f"bad choices ({type(e).__name__}: {e})") from None


def play(battle, choices, seed=None):
    """Play one turn on `battle` (in place) and return the step reply. The one place that reply is built.
    seed: the turn's luck; None keeps the battle's own."""
    before, start = board.board(battle), len(battle.log)
    if seed is not None:
        battle.rng = Rng(seed)
        battle.rng.sink = battle.log_event
    with ENGINE_LOCK:
        try:
            game.play_turn(battle, choices)
        except ValueError as e:
            raise ApiError(str(e)) from None
        except (KeyError, TypeError, IndexError, AttributeError) as e:
            raise ApiError(f"bad choices ({type(e).__name__}: {e})") from None
    lines = log_lines(battle.log[start:])
    after = board.board(battle)
    return {"state": snapshot(battle), "before": before, "arena_before": None, "after": after,
            "field": board.field(battle), "steps": [], "log": lines, "winner": battle.winner, "turn": battle.turn,
            "seed": seed}


def step(request):
    seed = request.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ApiError("bad choices (seed must be an integer)")
    choices = _choices(request, "row") + _choices(request, "col")
    return play(_load(request), choices, seed)
