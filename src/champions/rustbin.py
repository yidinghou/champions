"""The Rust engine, `champions-rs`: export the Python engine's tables for it, build it and run it.

The Python engine is the reference. Rust holds no game data of its own: this module exports it, beside the binary, every
time the binary is built or used, so a change to a Python table reaches Rust with no step of its own.

    python3 -m champions.rustbin            export the data and build
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from . import stats
from .calc import field, items as calc_items, typechart
from .engine import genders, items, mega, teams
from .engine.effects_table import INERT_ABILITIES, MODELED_ABILITIES, MOVES

ROOT = Path(__file__).resolve().parents[2]
CRATE = ROOT / "rust"
BINARY = CRATE / "target" / "release" / "champions-rs"
DATA_NAME = "engine_data.json"              # beside the binary, which finds it relative to its own location
STDERR_QUOTED = 600                         # how much of a failed run's error output an error repeats


class RustUnavailable(RuntimeError):
    """The binary can't be built or trusted; the message says what is missing."""


def engine_data():
    """Everything Rust needs from the Python tables."""
    species = json.loads((teams.DATA / "champions.json").read_text())["pokemon"]
    moves = {}
    for move_id, effects in MOVES.items():
        entry = teams.moves_data()[move_id]
        moves[move_id] = {k: entry[k] for k in ("name", "type", "category", "base_power", "accuracy", "pp", "priority",
                                                "target", "flags", "multihit")}
        moves[move_id]["grassy_halved"] = entry["name"] in field.GRASSY_HALVED    # a rule Python keys by name
        moves[move_id]["effects"] = effects
    stones = sorted(items._mega_stones())
    megas = {}
    for stone in stones:
        forms = {p["name"]: mega.form_for(SimpleNamespace(item=stone, species=p["name"]))
                 for p in species if not p["is_mega"]}
        megas[stone] = {name: form for name, form in forms.items() if form}
    return {"moves": moves, "move_pp": {k: v["pp"] for k, v in teams.moves_data().items()},
            "species": [{"name": p["name"], "species": p["species"], "types": p["types"], "stats": p["stats"],
                         "abilities": p["abilities"], "is_mega": p["is_mega"], "weight": p["weight"], "gender": genders.gender(p["name"])} for p in species],
            "type_chart": typechart.chart(), "mega_stones": stones, "megas": megas,
            "modeled_abilities": sorted(MODELED_ABILITIES), "inert_abilities": sorted(INERT_ABILITIES),
            "modeled_items": sorted(items.MODELED_ITEMS), "inert_items": sorted(items.INERT_ITEMS),
            "natures": {**{n: list(v) for n, v in sorted(stats._UP_DOWN.items())}, **{n: None for n in sorted(stats.NEUTRAL)}},
            "fling": {item: power for item in sorted(items.MODELED_ITEMS | items.INERT_ITEMS | set(stones))
                      if (power := items.flings_for(item)) != 30},
            "light_ball_species": calc_items.LIGHT_BALL_SPECIES}


def export(folder):
    """Write the data file into `folder`, only if it changed."""
    path = Path(folder) / DATA_NAME
    text = json.dumps(engine_data(), separators=(",", ":"))      # keeps each effects entry's key order
    if not path.exists() or path.read_text() != text:
        path.write_text(text)
    return path


def find_cargo():
    """cargo on the PATH, or where rustup puts it (a shell that hasn't read rustup's setup doesn't have it)."""
    found = shutil.which("cargo")
    if found:
        return found
    home = Path.home() / ".cargo" / "bin" / "cargo"
    return str(home) if home.is_file() else None


def _stale():
    sources = [CRATE / "Cargo.toml", *(CRATE / "src").rglob("*.rs")]
    return BINARY.stat().st_mtime < max(p.stat().st_mtime for p in sources if p.exists())


def unavailable():
    """Why Rust can't be used here, or None. It builds nothing."""
    if find_cargo():
        return None
    if not BINARY.is_file():
        return "champions-rs isn't built and cargo isn't installed"
    return "champions-rs needs building and cargo isn't installed" if _stale() else None


def build(quiet=True):
    """The one build step: build with cargo when there is one, and export the data beside the binary. Without cargo an
    existing binary is used only if it is no older than the Rust sources. Returns the binary's path."""
    cargo = find_cargo()
    if cargo:
        command = [cargo, "build", "--release", *(["--quiet"] if quiet else [])]
        done = subprocess.run(command, cwd=CRATE, capture_output=quiet, text=True)
        if done.returncode:
            raise RustUnavailable(f"building champions-rs failed:\n{done.stderr or ''}")
    else:
        reason = unavailable()
        if reason:
            raise RustUnavailable(reason)
    export(BINARY.parent)
    return BINARY


def run(command, items_in, *flags, binary=BINARY):
    """Run one command on a list of input items. Returns (the output lines as objects, the timing line)."""
    done = subprocess.run([str(binary), command, "-", *flags], input=json.dumps(items_in), capture_output=True, text=True)
    if done.returncode:
        end = done.stderr.strip()[-STDERR_QUOTED:] or "(nothing on standard error)"
        raise RustUnavailable(f"champions-rs failed (exit {done.returncode}): {end}")
    return [json.loads(line) for line in done.stdout.splitlines()], done.stderr.strip()


class Session:
    """A search running in its own process, ended by `stop`. The item must set `until_stopped`: the process then starts
    at once, and ends when told to, when a worker's tree reaches the item's `max_nodes`, or when its budget runs out."""

    def __init__(self, command, item, binary=BINARY):
        try:
            self.proc = subprocess.Popen([str(binary), command, "-"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, text=True)
        except OSError as e:
            raise RustUnavailable(f"champions-rs can't be run ({e.strerror or e}): build it with "
                                  "python3 -m champions.rustbin") from None
        self.started = time.monotonic()
        self.final = None                         # the final reply, if a peek met it first
        self._write(json.dumps([item]) + "\n")

    def _write(self, text):
        try:
            self.proc.stdin.write(text)
            self.proc.stdin.flush()
        except (BrokenPipeError, ValueError):       # it has already ended by itself
            pass

    def peek(self):
        """The search as it stands, left running. Returns (the result line, seconds so far). If the search has already
        ended (the cap, the budget) the line is its final reply, whose "stopped_by" says so."""
        if self.final is None:
            self._write("peek\n")
            line = self.proc.stdout.readline()
            if not line:
                raise RustUnavailable("champions-rs ended without answering a peek")
            data = json.loads(line)
            if data.get("stopped_by") != "peek":
                self.final = data
            else:
                return data, time.monotonic() - self.started
        return self.final, time.monotonic() - self.started

    def stop(self):
        """End the search. Returns (its output line, seconds it ran, this process's peak memory in bytes)."""
        self._write("stop\n")
        try:
            self.proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass
        out, err = self.proc.stdout.read(), self.proc.stderr.read()
        seconds = time.monotonic() - self.started
        self.proc.stdout.close()
        self.proc.stderr.close()
        _, status, usage = os.wait4(self.proc.pid, 0)       # this child's own peak; Popen's wait would drop it
        self.proc.returncode = os.waitstatus_to_exitcode(status)
        if self.proc.returncode:
            end = err.strip()[-STDERR_QUOTED:] or "(nothing on standard error)"
            raise RustUnavailable(f"champions-rs failed (exit {self.proc.returncode}): {end}")
        peak = usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024)      # bytes on macOS, KB on Linux
        lines = [l for l in out.splitlines() if l.strip()]
        return (json.loads(lines[-1]) if lines else self.final), seconds, peak

    def kill(self):
        """Drop the search without its result."""
        if self.proc.returncode is None:
            self.proc.kill()
            self.proc.communicate()
        for pipe in (self.proc.stdout, self.proc.stderr):
            pipe.close()


def main():
    try:
        print(build(quiet=False))
    except RustUnavailable as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
