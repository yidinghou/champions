"""The play server: the page at /, its files, species icons and the JSON endpoints. The game is the play session's."""
from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..engine import labels
from . import api, board, catalog

STATIC = Path(__file__).resolve().parent / "static"
FILES = {"styles.css": "text/css", "play.css": "text/css", "chips.js": "text/javascript", "board.js": "text/javascript", "draft.js": "text/javascript",
         "usage.js": "text/javascript", "pose.js": "text/javascript", "fxplan.js": "text/javascript",
         "fx.js": "text/javascript", "fx.css": "text/css", "weather.js": "text/javascript",
         "field.js": "text/javascript", "playon.js": "text/javascript", "steplist.js": "text/javascript", "player.js": "text/javascript",
         "new.js": "text/javascript", "new.css": "text/css", "card.js": "text/javascript", "pick.js": "text/javascript",
         "closed.js": "text/javascript", "keylog.js": "text/javascript", "reader.js": "text/javascript", "order.js": "text/javascript", "choosing.js": "text/javascript",
         "watch.js": "text/javascript", "walk.js": "text/javascript", "watch.css": "text/css"}
BLANK = "data:image/gif;base64,R0lGODlhAQABAAAAACw="
MAX_BODY = 20_000_000               # a request can carry a rating's markdown
ICON = re.compile(r"^/icon/([a-z0-9-]+)\.png$")
ITEM_ICON = re.compile(r"^/itemicon/([a-z0-9]+)\.png$")
FEEDBACK = Path(__file__).resolve().parents[3] / ".tmp" / "ui-feedback.md"
KEYS = Path(__file__).resolve().parents[3] / "runs" / "keys"
ENTRY_NOTES = Path(__file__).resolve().parents[3] / "runs" / "feedback"
LOG_ID = re.compile(r"^[A-Za-z0-9-]{1,80}$")
MAX_EVENTS = 2000


class Server:
    """What the server needs to answer: the play session and the sprite cache. The game is the session's."""

    def __init__(self, play):
        self.play = play
        self.sprites = board.Sprites()
        self.sprites.cache["?"] = BLANK                 # a Pokémon of theirs not seen yet
        self.type_icons = board.type_icons()

    def _play_data(self):
        """What the play page starts from: GET /api/play, and what the page embeds."""
        data = self.play.start_data()
        for team in (data["team"], data["vs"]):
            for one in team["sets"]:
                self.sprites.add(one.get("species", ""))
        self._sprites_of(data.get("game"))
        data.update({"sprites": dict(self.sprites.cache), "typeicons": self.type_icons, "iconv": board.icons_version(), "stats": labels.STAT_SHORT,
                     "max_turns": api.game.MAX_TURNS})
        return data

    def _sprites_of(self, game):
        for node in (game or {}).get("nodes", []):
            self.sprites.add_boards(node.get("board"), node.get("before"), (node.get("replaced") or {}).get("before"))

    def play_data(self):
        """The reply to GET /api/play."""
        return {**self._play_data(), "catalog": None}

    def page(self, closed_sheet=False):
        """The play page with its start-up data embedded. At /closed-sheet it opens as a closed-sheet game (027), but two a
        side is only played vs Engine, at any address (048)."""
        data = self._play_data()
        data["catalog"] = catalog.catalog()
        if closed_sheet and self.play.size == 4:
            from . import closed
            data["closed_page"] = {"species": closed.species_list()}
        text = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
        return (STATIC / "new.html").read_text().replace("__DATA__", text)

    def post(self, path, request):
        if path == "/api/feedback":
            return self.add_feedback(request)
        if path == "/api/keys":
            return self.add_keys(request)
        if path == "/api/entry-notes":
            return self.add_entry_note(request)
        if path == "/api/typed":
            return self.add_typed(request)
        if not path.startswith("/api/play/"):
            return None
        mark = self.sprites.mark()
        reply = self.play.post(path, request)
        if reply is None:
            return None
        self._sprites_of(reply.get("game"))
        for team in (reply.get("team"), reply.get("vs")) if path == "/api/play/team" else ():
            for one in team["sets"]:
                self.sprites.add(one.get("species", ""))
        reply["sprites"] = self.sprites.since(mark)
        return reply

    def add_keys(self, request, directory=None):
        """The key and click log (040): the page's events appended to runs/keys/<log>.jsonl, one object a line."""
        log, events = request.get("log"), request.get("events")
        if not isinstance(log, str) or not LOG_ID.match(log):
            raise api.ApiError("send log: letters, digits and dashes")
        if not isinstance(events, list) or len(events) > MAX_EVENTS or not all(isinstance(e, dict) for e in events):
            raise api.ApiError(f"send events: a list of at most {MAX_EVENTS} objects")
        keep = {"t", "screen", "sheet", "kind", "turn", "want", "box", "sel", "key", "mods", "act", "label", "i", "typed",
                "msg", "after", "how", "text", "menu", "read", "keys", "tabs", "dels", "clicks", "secs", "skipped", "unmodeled"}
        lines = []
        for e in events:
            one = {}
            for k, v in e.items():                              # plain values; a list (the menu) of at most 16 short strings
                if k not in keep:
                    continue
                if k == "menu":
                    if isinstance(v, list):
                        one[k] = [x[:80] for x in v[:16] if isinstance(x, str)]
                elif isinstance(v, str):
                    one[k] = v[:300]
                elif isinstance(v, (int, float, bool)) or v is None:
                    one[k] = v
            lines.append(json.dumps(one) + "\n")
        out = Path(directory) if directory else KEYS
        out.mkdir(parents=True, exist_ok=True)
        with open(out / f"{log}.jsonl", "a") as f:
            f.writelines(lines)
        return {"saved": len(lines)}

    def add_typed(self, request, directory=None):
        """A logged line's words (040): what each word typed was meant as, and how it was settled (Tab, a click, or
        left open with Space), and what a word ⌫'d and retyped was before. Appended to runs/feedback/typed.jsonl."""
        line = request.get("line")
        if not isinstance(line, dict) or not isinstance(line.get("words"), list):
            raise api.ApiError("send a line: {text, turn, words: [{typed, meant, how}]}")
        words = []
        for w in line["words"][:40]:
            if isinstance(w, dict) and isinstance(w.get("typed"), str):
                words.append({k: str(w[k])[:80] for k in ("typed", "meant", "how", "was") if w.get(k) is not None})
        one = {"t": line.get("t") if isinstance(line.get("t"), (int, float)) else None,
               "turn": line.get("turn") if isinstance(line.get("turn"), int) else None,
               "text": str(line.get("text", ""))[:300], "words": words}
        out = Path(directory) if directory else ENTRY_NOTES
        out.mkdir(parents=True, exist_ok=True)
        with open(out / "typed.jsonl", "a") as f:
            f.write(json.dumps(one) + "\n")
        return {"saved": True}

    def add_entry_note(self, request, directory=None):
        """A note on the turn entry (040): what a typed line should have done, kept apart from the page's 👍👎. One JSON
        object a line in runs/feedback/entry.jsonl, and entry.md to read: the line, what it was read as, the note."""
        note = request.get("note")
        if not isinstance(note, dict) or not isinstance(note.get("want"), str) or not note["want"].strip():
            raise api.ApiError("send a note: {want, typed, read, ...}")
        keep = {"t": (int, float), "turn": (int,), "typed": (str,), "last": (bool,), "read": (str,), "refused": (str,),
                "skipped": (str,), "keys": (int,), "tabs": (int,), "dels": (int,), "clicks": (int,), "want": (str,)}
        one = {k: (v[:600] if isinstance(v, str) else v) for k, v in note.items()
               if k in keep and isinstance(v, keep[k]) and not (isinstance(v, bool) and bool not in keep[k])}
        out = Path(directory) if directory else ENTRY_NOTES
        out.mkdir(parents=True, exist_ok=True)
        with open(out / "entry.jsonl", "a") as f:
            f.write(json.dumps(one) + "\n")
        notes = [json.loads(x) for x in (out / "entry.jsonl").read_text().splitlines() if x.strip()]
        lines = ["# Turn entry notes", ""]
        for n in notes:
            head = f"turn {n.get('turn', '?')} · typed `{n.get('typed', '')}`" + (" (the last line logged)" if n.get("last") else "")
            lines.append(f"- {head} → {n['want']}")
            if n.get("read"):
                lines.append(f"  - read as: {n['read']}")
            for k in ("refused", "skipped"):
                if n.get(k):
                    lines.append(f"  - {k}: {n[k]}")
            if "keys" in n:
                lines.append(f"  - {n['keys']} keys · {n.get('tabs', 0)} Tab · {n.get('dels', 0)} ⌫ · {n.get('clicks', 0)} clicks")
        (out / "entry.md").write_text("\n".join(lines) + "\n")
        return {"saved": True, "count": len(notes)}

    def feedback(self):
        return {"state": read_points()}

    def add_feedback(self, request):
        """One point is added to what the file holds, never the page's whole list: two tabs, or two points on one
        part, must not wipe each other out. `clear` empties it; `drop` takes one point out by its index."""
        points = read_points()
        if request.get("clear"):
            points = []
        elif isinstance(request.get("drop"), int):
            if 0 <= request["drop"] < len(points):
                points.pop(request["drop"])
        else:
            point = request.get("point")
            if not isinstance(point, dict) or not isinstance(point.get("part"), str):
                raise api.ApiError("send a point: {part, up, why}")
            points.append({"part": point["part"], "up": bool(point.get("up")), "why": str(point.get("why") or "")[:300]})
        FEEDBACK.parent.mkdir(parents=True, exist_ok=True)
        FEEDBACK.with_suffix(".json").write_text(json.dumps(points))
        FEEDBACK.write_text("# Play page ratings\n\n" + "".join(
            f"- {'👍' if p['up'] else '👎'} **{p['part']}**{': ' + p['why'] if p['why'] else ''}\n" for p in points))
        return {"saved": True, "state": points}


def read_points():
    """The saved feedback points, as a list of {part, up, why}. An older file kept one per part, as a map."""
    try:
        state = json.loads(FEEDBACK.with_suffix(".json").read_text())
    except (OSError, ValueError):
        return []
    if isinstance(state, dict):
        return [{"part": k, "up": bool(v.get("up")), "why": v.get("why") or ""} for k, v in state.items()]
    return [p for p in state if isinstance(p, dict) and "part" in p] if isinstance(state, list) else []


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype, cache="no-store"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code, obj):
            self._send(code, json.dumps(obj, separators=(",", ":")).encode(), "application/json")

        def _error(self, code, message):
            self._json(code, {"error": message})

        def _crash(self, e):
            self._error(500, f"{type(e).__name__}: {e}")

        def do_GET(self):
            path = self.path.split("?")[0]
            try:
                icon = ICON.match(path)
                if path == "/play":
                    self.send_response(302)
                    self.send_header("Location", "/")
                    self.end_headers()
                elif path in ("/", "/closed-sheet", "/open"):      # the closed sheet is the default (040); /open: Open sheet, vs Engine
                    self._send(200, app.page(closed_sheet=path != "/open").encode(), "text/html; charset=utf-8")
                elif path == "/api/play":
                    self._json(200, app.play_data())
                elif path == "/api/feedback":
                    self._json(200, app.feedback())
                elif path.startswith("/static/") and path[len("/static/"):] in FILES:
                    name = path[len("/static/"):]
                    self._send(200, (STATIC / name).read_bytes(), FILES[name] + "; charset=utf-8")
                elif (item := ITEM_ICON.match(path)) and (board.ITEM_ICONS / f"{item.group(1)}.png").is_file():
                    self._send(200, (board.ITEM_ICONS / f"{item.group(1)}.png").read_bytes(), "image/png", "no-cache")
                elif icon and (board.ICONS / f"{icon.group(1)}.png").is_file():
                    self._send(200, (board.ICONS / f"{icon.group(1)}.png").read_bytes(), "image/png", "no-cache")
                else:
                    self._error(404, "not found")
            except Exception as e:                      # never drop the connection (constitution 7)
                self._crash(e)

        def do_POST(self):
            try:
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    return self._error(400, "bad Content-Length")
                if not 0 <= length <= MAX_BODY:
                    self.close_connection = True        # the body is left unread
                    return self._error(400, "body too large")
                try:
                    request = json.loads(self.rfile.read(length) or b"null")
                except (ValueError, RecursionError):
                    return self._error(400, "body is not JSON")
                if not isinstance(request, dict):
                    return self._error(400, "body must be a JSON object")
                reply = app.post(self.path, request)
                if reply is None:
                    return self._error(404, "not found")
                self._json(200, reply)
            except api.ApiError as e:
                self._error(400, str(e))
            except Exception as e:
                self._crash(e)

    return Handler


def serve(app, port=8002):
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
