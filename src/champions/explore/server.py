"""The explorer's one server: the page, its files, species icons and the JSON endpoints. It is stateless."""
from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..engine import labels
from . import api, board, catalog, edit

STATIC = Path(__file__).resolve().parent / "static"
FILES = {"styles.css": "text/css", "chips.js": "text/javascript", "matrix.js": "text/javascript",
         "board.js": "text/javascript", "preview.js": "text/javascript", "state.js": "text/javascript",
         "pose.js": "text/javascript", "weather.js": "text/javascript", "field.js": "text/javascript",
         "steplist.js": "text/javascript", "player.js": "text/javascript", "path.js": "text/javascript",
         "usage.js": "text/javascript", "draft.js": "text/javascript", "rows.js": "text/javascript",
         "editor.js": "text/javascript", "play.js": "text/javascript", "play.css": "text/css"}
MAX_BODY = 20_000_000               # a state carries the whole event log
ICON = re.compile(r"^/icon/([a-z0-9-]+)\.png$")


class Explorer:
    """What the server needs to answer: the start state, the default budget, the workers and the sprite cache."""

    def __init__(self, opening, budget=3.0, workers=1, play=None):
        self.budget, self.workers, self.play = budget, workers, play
        self.sprites = board.Sprites()
        self.start = api.start_node(opening)
        self.sprites.add_boards(self.start["board"])
        self.type_icons = board.type_icons()

    def page(self):
        data = {"budget": self.budget, "max_turns": api.game.MAX_TURNS, "sprites": dict(self.sprites.cache), "typeicons": self.type_icons,
                "stats": labels.STAT_SHORT, "start": self.start, "catalog": catalog.catalog()}
        text = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
        return (STATIC / "index.html").read_text().replace("__DATA__", text)

    def _play_data(self):
        """What a play page starts from: GET /api/play, and what the page embeds."""
        if self.play is None:
            return None
        data = self.play.start_data()
        for team in (data["team"], data["vs"]):
            for one in team["sets"]:
                self.sprites.add(one.get("species", ""))
        self._sprites_of(data.get("game"))
        data.update({"sprites": dict(self.sprites.cache), "typeicons": self.type_icons, "stats": labels.STAT_SHORT,
                     "max_turns": api.game.MAX_TURNS})
        return data

    def _sprites_of(self, game):
        for node in (game or {}).get("nodes", []):
            self.sprites.add_boards(node.get("board"), node.get("before"), (node.get("replaced") or {}).get("before"))

    def play_data(self):
        """The reply to GET /api/play, or None when this server isn't playing."""
        data = self._play_data()
        return None if data is None else {**data, "catalog": None}

    def play_page(self):
        """The play page with its start-up data embedded, or None when this server isn't playing."""
        data = self._play_data()
        if data is None:
            return None
        data["catalog"] = catalog.catalog()
        text = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
        return (STATIC / "play.html").read_text().replace("__DATA__", text)

    def post(self, path, request):
        mark = self.sprites.mark()
        if path.startswith("/api/play/"):
            reply = self.play.post(path, request) if self.play else None
        elif path == "/api/analyze":
            reply = api.analyze(request, self.workers)
        elif path == "/api/step":
            reply = api.step(request)
        elif path == "/api/edit":
            reply = edit.edit(request)
        else:
            reply = None
        if reply is None:
            return None
        self.sprites.add_boards(reply.get("board"), reply.get("before"), reply.get("after"))
        self._sprites_of(reply.get("game"))
        reply["sprites"] = self.sprites.since(mark)
        return reply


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
                if path == "/":
                    self._send(200, app.page().encode(), "text/html; charset=utf-8")
                elif path == "/api/play":
                    data = app.play_data()
                    if data is None:
                        self._error(404, "not playing: start with champions play")
                    else:
                        self._json(200, data)
                elif path == "/play":
                    page = app.play_page()
                    if page is None:
                        self._error(404, "not playing: start with champions play")
                    else:
                        self._send(200, page.encode(), "text/html; charset=utf-8")
                elif path.startswith("/static/") and path[len("/static/"):] in FILES:
                    name = path[len("/static/"):]
                    self._send(200, (STATIC / name).read_bytes(), FILES[name] + "; charset=utf-8")
                elif icon and (board.ICONS / f"{icon.group(1)}.png").is_file():
                    self._send(200, (board.ICONS / f"{icon.group(1)}.png").read_bytes(), "image/png", "max-age=86400")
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
