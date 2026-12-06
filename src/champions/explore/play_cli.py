"""`champions play`: a game against the engine's search, on the explorer's server at /play."""
import argparse
import sys
import webbrowser

from .. import rustbin
from ..engine.recorder import record_start
from . import cases, play
from .server import Explorer, serve


def main(argv=None):
    ap = argparse.ArgumentParser(description="Play a game against the engine's search. You are Player 1.")
    ap.add_argument("team", nargs="?", metavar="TEAM.json", help="your team: 4 to 6 sets (a file that doesn't exist yet "
                    "starts as a drawn team)")
    ap.add_argument("--case", metavar="NAME", help="a play case in cases/, or a path ending in .json")
    ap.add_argument("--vs", metavar="NAME|FILE", help="the engine's team: a team in teams/meta by name, or a file "
                    "(default: the seed draws one)")
    ap.add_argument("--seed", type=int, default=1, help="the game's seed (a case uses its own)")
    ap.add_argument("--floor", type=float, default=play.FLOOR, help="the fewest seconds the engine thinks")
    ap.add_argument("--cap-mb", type=int, default=play.CAP_MB, help="the engine's tree, in MB, at most")
    ap.add_argument("--preview", type=float, default=play.PREVIEW, metavar="SECONDS",
                    help="how long the engine searches for its bring at team preview, hidden from you until Start; "
                    "0 brings the team file's four, shown (a case fixes its own count)")
    ap.add_argument("--port", type=int, default=play.PORT)
    ap.add_argument("--no-open", action="store_true", help="don't open the browser")
    args = ap.parse_args(argv)
    if bool(args.team) == bool(args.case):
        ap.error("give a team file, or --case NAME")
    if args.floor < 0 or args.cap_mb < 1 or args.preview < 0:
        ap.error("--floor and --preview can't be negative, and --cap-mb must be at least 1")
    try:
        session = play.make_play(args.team, args.case, args.vs, args.seed, floor=args.floor, cap_mb=args.cap_mb,
                                 preview=args.preview)
        mine = session.team["team"]
        teams = [[mine[i] for i in play.brought(session.team)] if mine else None,
                 [session.vs["team"][i] for i in play.brought(session.vs)]]
        opening = cases.build(teams if mine else cases.DEFAULT_TEAMS, session.seed, "the teams", record_start)
        app = Explorer(opening, play=session)
        rustbin.build()                         # the engine thinks in Rust: don't open a page where it can only fail
        server = serve(app, args.port)
    except (play.PlayError, cases.CaseError, rustbin.RustUnavailable) as e:
        sys.exit(str(e))
    except OSError as e:
        sys.exit(f"cannot serve on port {args.port}: {e.strerror or e}")
    if session.case:
        print(cases.describe(session.case), file=sys.stderr)
    url = f"http://127.0.0.1:{server.server_address[1]}/play"
    print(f"play at {url}  (Ctrl-C to stop)", file=sys.stderr)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
