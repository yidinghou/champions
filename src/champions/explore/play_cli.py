"""`champions play`: a game against the engine's search, at /; a closed-sheet game at /closed-sheet."""
import argparse
import sys
import webbrowser

from .. import rustbin
from . import cases, entered, play
from .server import Server, serve


def opens_at(case, closed_sheet=False, walk=False, size=play.BRING):
    """The page to open. A case's pre-played turns are only played vs Engine, so it opens there, whichever sheet the
    browser had last (042); so does two a side (048)."""
    at = "closed-sheet" if closed_sheet else "open?sheet=engine" if (case or {}).get("preplay") or size != play.BRING else ""
    return at + ("&" if "?" in at else "?") + "walk=1" if walk else at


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
    ap.add_argument("--bring", type=int, choices=play.BRINGS, default=play.BRING, help="how many a side brings: 2 is two "
                    "against two with nobody in the back, a smaller search to follow (vs Engine only; a case says its own)")
    ap.add_argument("--port", type=int, default=play.PORT)
    ap.add_argument("--no-open", action="store_true", help="don't open the browser")
    ap.add_argument("--closed-sheet", action="store_true", help="open at /closed-sheet: a game where you know only the "
                    "opponent's species, and their sets are guessed (the page is at /closed-sheet either way)")
    ap.add_argument("--walk", action="store_true", help="the case plays itself: its steps are typed for you, with a pause "
                    "at each check (a case with a 'walk')")
    args = ap.parse_args(argv)
    if bool(args.team) == bool(args.case):
        ap.error("give a team file, or --case NAME")
    if args.floor < 0 or args.cap_mb < 1 or args.preview < 0:
        ap.error("--floor and --preview can't be negative, and --cap-mb must be at least 1")
    try:
        if args.walk and not (args.case and play.load_case(args.case).get("walk")):
            ap.error("--walk needs a --case that has a walk")
        session = play.make_play(args.team, args.case, args.vs, args.seed, floor=args.floor, cap_mb=args.cap_mb,
                                 preview=args.preview, size=args.bring)
        if session.size != play.BRING and args.closed_sheet:
            ap.error("two a side is only played vs Engine, not on a closed sheet")
        session.entered_dir = entered.FOLDER
        app = Server(session)
        rustbin.build()                         # the engine thinks in Rust: don't open a page where it can only fail
        server = serve(app, args.port)
    except (play.PlayError, cases.CaseError, rustbin.RustUnavailable) as e:
        sys.exit(str(e))
    except OSError as e:
        sys.exit(f"cannot serve on port {args.port}: {e.strerror or e}")
    if session.case:
        print(cases.describe(session.case), file=sys.stderr)
    url = f"http://127.0.0.1:{server.server_address[1]}/{opens_at(session.case, args.closed_sheet, args.walk, session.size)}"
    print(f"play at {url}  (Ctrl-C to stop)", file=sys.stderr)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
