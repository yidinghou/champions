"""`champions explore`: open the explorer on the built-in teams, a team file or a seeded case."""
import argparse
import sys
import webbrowser

from .. import rustbin
from ..engine.recorder import record_start
from . import cases
from .server import Explorer, serve


def main(argv=None):
    ap = argparse.ArgumentParser(description="Study a position by hand: Analyze it, play any pairing, branch.")
    ap.add_argument("--case", metavar="NAME", help="a seeded case in cases/, or a path ending in .json")
    ap.add_argument("--teams", metavar="FILE", help="JSON [[side 0 specs], [side 1 specs]]")
    ap.add_argument("--seed", type=int, default=1, help="the battle's seed (a case uses its own)")
    ap.add_argument("--budget", type=float, default=3.0, help="starting seconds per Analyze")
    ap.add_argument("--workers", type=int, default=1, help="the search's workers")
    ap.add_argument("--port", type=int, default=8002)
    ap.add_argument("--no-open", action="store_true", help="don't open the browser")
    args = ap.parse_args(argv)
    case = None
    try:
        if args.case:
            case, opening = cases.load_case(args.case, record_start)
        elif args.teams:
            opening = cases.load_teams(args.teams, args.seed, record_start)
        else:
            opening = cases.build(cases.DEFAULT_TEAMS, args.seed, "the built-in teams", record_start)
        app = Explorer(opening, args.budget, args.workers)
        rustbin.build()                         # Analyze runs in Rust: don't open a page where it can only fail
        server = serve(app, args.port)
    except (cases.CaseError, rustbin.RustUnavailable) as e:
        sys.exit(str(e))
    except OSError as e:
        sys.exit(f"cannot serve on port {args.port}: {e.strerror or e}")
    if case:
        print(cases.describe(case), file=sys.stderr)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"explorer at {url}  (Ctrl-C to stop)", file=sys.stderr)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
