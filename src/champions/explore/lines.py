"""Going back in a game vs Engine (050): a past turn opens again, or it is rerolled, and the line I
leave is set aside, not lost."""
from __future__ import annotations

import random

from ..solver import slot
from . import api

MOST_SEED = 2 ** 31 - 1


class Line:
    """One way the game went: everything of `Game` that differs between lines. Turns two lines share are the same objects;
    only a line's last turn is ever changed (who came in), and going back always leaves the last turn behind."""
    KEPT = ("nodes", "snaps", "analysis", "locked", "saved", "filed", "went_back")

    def __init__(self, game):
        self.turns = list(game.record["turns"])
        for name in self.KEPT:
            value = getattr(game, name)
            setattr(self, name, list(value) if isinstance(value, list) else value)

    def onto(self, game):
        game.record["turns"] = self.turns
        for name in self.KEPT:
            setattr(game, name, getattr(self, name))


def shared(a, b):
    """How many turns two lines have in common from the start: the same choices on the same dice."""
    said = lambda turn: (turn["row"], turn["col"], turn.get("replace"), turn["seed"])
    n = 0
    while n < min(len(a), len(b)) and said(a[n]) == said(b[n]):
        n += 1
    return n


class LinesMixin:
    def _engine_game(self):
        if self.game is None:
            raise api.ApiError("no game is open: start one")
        if self.game.real:
            raise api.ApiError("a watched game goes back with its own Redo")
        return self.game

    def _set_aside(self):
        """Keep the line as it stands, unless one already set aside goes the same way and further. Its search ends."""
        g = self.game
        turns = g.record["turns"]
        if not any(shared(turns, line.turns) == len(turns) for line in g.lines):
            g.lines.append(Line(g))
        self._end_search()

    def _end_search(self):
        if self.game.entry:
            self.game.entry["search"].kill()
        self.game.entry = self.game.waiting = None

    def _leave(self, request, reroll=False):
        """Set the line aside, and stand where turn `turn` began. A reroll of the last turn leaves nothing worth keeping,
        unless the game ended there."""
        g, turn = self._engine_game(), request.get("turn")
        turns = g.record["turns"]
        if isinstance(turn, bool) or not isinstance(turn, int) or not 1 <= turn <= len(turns):
            raise api.ApiError("that turn hasn't been played")
        if turns[turn - 1].get("preplayed"):
            raise api.ApiError("the case plays that turn")
        if reroll and turn == len(turns) and g.nodes[-1]["winner"] is None:
            self._end_search()
        else:
            self._set_aside()
        g.record["turns"] = turns[:turn - 1]
        g.nodes, g.snaps = g.nodes[:turn], g.snaps[:turn]
        g.analysis = [a for a in g.analysis if a["turn"] < turn]
        g.saved = g.filed = None                    # a finished game's file stays: this is another game from here
        g.locked = g.locked[:turn - 1]
        g.went_back = g.went_back + [turn]

    def go_back(self, request):
        """Open turn `turn` again as it stood before anyone chose."""
        self._leave(request)
        self._open()
        return {"game": self.view(0)}

    def reroll(self, request):
        """Turn `turn` again with what I chose and the same search: the engine draws its choice from its mix once more, and
        the dice are new (075). Either may well come out the same."""
        g, turn = self._engine_game(), request.get("turn")
        known = isinstance(turn, int) and not isinstance(turn, bool) and 1 <= turn <= len(g.locked)
        locked = g.locked[turn - 1] if known else None
        self._leave(request, reroll=True)
        again = f"{g.seed} {turn} {sum(o['drawn'] for o in locked['mix'])}"
        k, _ = slot.plays([c.p for c in locked["result"].cols], f"reroll {again}")
        self._settle(locked, k, random.Random(f"dice {again}").randint(1, MOST_SEED))
        return {"game": self.view(0)}

    def take_line(self, request):
        """Return to a line set aside, by its place in the list; the one I am on is set aside in its turn."""
        g, k = self._engine_game(), request.get("line")
        if isinstance(k, bool) or not isinstance(k, int) or not 0 <= k < len(g.lines):
            raise api.ApiError("no such line")
        line = g.lines[k]
        self._set_aside()
        g.lines.remove(line)
        line.onto(g)
        self._open()
        return {"game": self.view(0)}

    def lines_view(self):
        """Each line set aside: the turn it parts from mine at, its last turn, and who won it (null: still open)."""
        g = self.game
        return [{"from": shared(g.record["turns"], line.turns) + 1, "last": len(line.turns),
                 "over": line.nodes[-1]["winner"] is not None or line.nodes[-1]["turn"] >= api.game.MAX_TURNS,
                 "winner": line.nodes[-1]["winner"]} for line in g.lines]
