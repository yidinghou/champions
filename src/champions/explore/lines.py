"""Going back in a game vs Engine (050): a past turn opens again, or the engine draws its choice for it again, and the line I
leave is set aside, not lost."""
from __future__ import annotations

from ..solver import slot
from . import api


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
    """How many turns two lines have in common from the start: the same choices, which the same luck makes the same turns."""
    said = lambda turn: (turn["row"], turn["col"], turn.get("replace"))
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
        if g.entry:
            g.entry["search"].kill()
        g.entry = g.waiting = None

    def _leave(self, request):
        """Set the line aside, and stand where turn `turn` began."""
        g, turn = self._engine_game(), request.get("turn")
        turns = g.record["turns"]
        if isinstance(turn, bool) or not isinstance(turn, int) or not 1 <= turn <= len(turns):
            raise api.ApiError("that turn hasn't been played")
        if turns[turn - 1].get("preplayed"):
            raise api.ApiError("the case plays that turn")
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
        """Turn `turn` again with what I chose, the same search and the same dice, the engine drawing its choice from its mix
        once more. It may well draw the same."""
        g, turn = self._engine_game(), request.get("turn")
        known = isinstance(turn, int) and not isinstance(turn, bool) and 1 <= turn <= len(g.locked)
        locked = g.locked[turn - 1] if known else None
        if locked and len(locked["among"]) == 1:
            raise api.ApiError("MCTS always plays this here: no other choice has half its share")
        self._leave(request)
        draws = sum(o["drawn"] for o in locked["mix"])
        k, _ = slot.plays([c.p for c in locked["result"].cols], f"reroll {g.seed} {turn} {draws}")
        self._settle(locked, k)
        turns = g.record["turns"]
        for line in g.lines:
            if len(line.turns) == len(turns) == shared(turns, line.turns):      # a line I have: that one, not its double
                if g.entry:
                    g.entry["search"].kill()
                g.entry = g.waiting = None
                g.lines.remove(line)
                line.onto(g)
                self._open()
                break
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
