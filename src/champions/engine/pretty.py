"""Human-readable rendering of one turn: grouped by action, with an HP table before and after."""
from __future__ import annotations

from functools import lru_cache

from .teams import moves_data

BAR_WIDTH = 20

_CODES = {"bold": "1", "dim": "2", "red": "31", "green": "32", "yellow": "33", "blue": "34",
          "magenta": "35", "cyan": "36", "orange": "38;5;208",
          "purple": "38;5;99", "crimson": "38;5;161", "sky": "38;5;75"}
_color = False
SIDE_COLORS = ["purple", "crimson"]   # team colors (as in the game's team select); orange is damage, green heal
KIND_COLORS = {"damage": "orange", "recoil": "orange", "faint": "bold orange", "crit": "bold yellow",
               "heal": "green", "field": "bold cyan", "status": "sky", "volatile": "sky", "switch": "cyan",
               "mega": "bold sky", "win": "bold green", "fail": "yellow", "immune": "dim",
               "item": "yellow", "protected": "cyan", "missed": "dim", "blocked": "cyan"}


def set_color(on):
    global _color
    _color = bool(on)


def paint(text, style):
    """Wrap text in ANSI codes for a space-separated style like 'bold red'. No-op when color is off."""
    if not _color or not style:
        return text
    return "\033[" + ";".join(_CODES[w] for w in style.split()) + "m" + text + "\033[0m"


def side_style(ref):
    side = ref.partition(":")[0]
    return "bold " + SIDE_COLORS[0 if side == "p1" else 1]
STATUS_WORDS = {"brn": "burned", "psn": "poisoned", "tox": "badly poisoned", "par": "paralyzed",
                "slp": "asleep", "frz": "frozen"}
VOLATILE_WORDS = {"confusion": "confused", "flinch": "flinching", "taunt": "taunted", "encore": "encored", "disable": "disabled",
                  "leechseed": "seeded", "trapped": "trapped", "yawn": "drowsy", "substitute": "behind a substitute", "followme": "the center of attention", "ragepowder": "the center of attention", "choicelock": "locked into a move",
                  "helpinghand": "helped", "throatchop": "unable to use sound moves", "healblock": "unable to heal",
                  "slowstart": "slow to start", "flashfire": "fired up", "bonded": "bonded",
                  "commanding": "inside its Dondozo (Commander)", "commanded": "commanded by its Tatsugiri",
                  "mustrecharge": "recharging", "imprison": "imprisoning the moves it knows",
                  "perishsong": "hearing Perish Song (it faints in 3 turns)",
                  "glaiverush": "open to double damage", "saltcure": "salt-cured",
                  "curse": "cursed", "focusenergy": "getting pumped", "dragoncheer": "cheered on by its partner", "octolock": "held by Octolock",
                  "syrupbomb": "covered in syrup", "noretreat": "unable to leave", "minimize": "minimized",
                  "aquaring": "surrounded by a veil of water", "ingrain": "rooted to the ground", "magnetrise": "levitating on electromagnetism",
                  "charge": "charging power", "lockon": "taking aim", "smackdown": "knocked to the ground", "torment": "tormented",
                  "attract": "in love", "destinybond": "ready to take its attacker down with it", "electrify": "electrified: its move will be Electric",
                  "rampage": "in a rampage", "uproar": "making an uproar"}
HIDDEN_VOLATILES = {"protect_chain", "switch_chain", "charging", "illusion", "own_ability", "own_stats", "used", "ateberry", "lastitem", "addedtype", "gastroacid", "transformed", "own_moves", "lastaim", "gravity", "magicroom", "wonderroom"}      # engine bookkeeping, not something a player sees
from .arena import TERRAIN_WORDS, WEATHER_WORDS  # noqa: E402
from .items import item_name  # noqa: E402
from .rooms import ROOM_NAMES  # noqa: E402
from .screens import SIDE_WORDS  # noqa: E402

STAT_NAMES = {"atk": "Attack", "def": "Defense", "spa": "Sp. Atk", "spd": "Sp. Def",
              "spe": "Speed", "acc": "Accuracy", "eva": "Evasion"}


@lru_cache(maxsize=1)
def _move_names():
    try:
        return {k: v["name"] for k, v in moves_data().items()}
    except (OSError, KeyError, ValueError):
        return {}


def move_name(move_id):
    return _move_names().get(move_id) or move_id.replace("_", " ").title()


FORM_WORDS = {"mimikyu-disguised": "mimikyu", "aegislash-shield": "aegislash", "morpeko-full-belly": "morpeko"}      # the form it always comes in goes unsaid


def species_name(species):
    return FORM_WORDS.get(species, species).replace("-", " ").title()


def mon_name(ref):
    """'p1:incineroar' -> 'Incineroar (P1)'."""
    side, _, species = ref.partition(":")
    return f"{species_name(species)} ({side.upper()})"


def hp_bar(hp, max_hp, width=BAR_WIDTH):
    filled = 0 if hp <= 0 else max(1, round(width * hp / max_hp))
    frac = hp / max_hp if max_hp else 0
    style = "green" if frac > 0.5 else "yellow" if frac > 0.2 else "orange"
    return "[" + paint("#" * filled, style) + paint("." * (width - filled), "dim") + "]"


def hp_table(b):
    lines = []
    for si, side in enumerate(b.sides):
        for slot, i in enumerate(side.active):
            m = None if i is None else side.team[i]
            if m is None:
                continue
            name = mon_name(m.ref)
            extra = []
            if m.status:
                extra.append(m.status)
            extra += [f"{STAT_NAMES.get(k, k)} {v:+d}" for k, v in m.stages.items() if v]
            extra += [k for k in m.volatiles if k not in HIDDEN_VOLATILES]
            tail = f"  ({', '.join(extra)})" if extra else ""
            lines.append(f"  {paint(f'{name:<22}', side_style(m.ref))}{m.hp:>4}/{m.max_hp:<4} "
                         f"{hp_bar(m.hp, m.max_hp)}{paint(tail, 'yellow')}")
    return lines


def _describe(e):
    """One line for an event, or None to hide it."""
    d, k = e.data, e.kind
    if k == "volatile" and "charging" in (d.get("add"), d.get("remove")):
        return None                                  # the `prepare` line says it
    if k == "prepare":
        from .charge import prepare_text
        return f"{mon_name(d['mon'])} {prepare_text(d['move'])}"
    if k in ("damage", "heal") and d.get("cause") == "told":
        return f"{mon_name(d['mon'])}'s HP is {d['hp']} (as seen)"
    if k == "item" and d.get("cause") == "told":
        return f"{mon_name(d['mon'])}'s {item_name(d['item'])} is gone (as seen)"
    if k == "item" and d.get("cause") == "told_got":
        return f"{mon_name(d['mon'])} holds {item_name(d['item'])} (as seen)"
    if k == "unknown":
        return f"{mon_name(d['mon'])} " + ("used a move that failed" if d.get("failed") else "did something the engine doesn't have")
    if k == "damage" and d.get("cause") in ("stealthrock", "spikes"):                # hazards (038)
        return f"{mon_name(d['mon'])} is hurt by {SIDE_WORDS[d['cause']]} ({d['amount']}, {d['hp']})"
    if k == "damage":
        return f"{mon_name(d['mon'])} takes {d['amount']} damage ({d['hp']})"
    if k == "form" and d["ability"] == "disguise":                                   # forms (042)
        return f"{mon_name(d['mon'])}'s Disguise took the hit and was busted!"
    if k == "form" and d["ability"] == "hungerswitch":
        return f"{mon_name(d['mon'])} is {'Hangry' if d['form'].endswith('hangry') else 'Full Belly'} now"
    if k == "retype":                                                                # 051
        return f"{mon_name(d['mon'])}'s type is {d['types'].title().replace('/', ' and ')} now" if d["types"] \
            else f"{mon_name(d['mon'])} has no type now"
    if k == "speedswap":
        return f"{mon_name(d['mon'])} swapped Speed with {mon_name(d['target'])}: it has {d['got']} now, {mon_name(d['target'])} has {d['gave']}"
    if k == "restat":                                                                # 053
        new = [f"{STAT_NAMES[stat]} is {value}" for stat, value in (s.split(":") for s in d["stats"].split(","))]
        return f"{mon_name(d['mon'])}'s {' and its '.join(new)} now ({move_name(d['move'])})"
    if k == "allout":
        return f"{mon_name(d['mon'])} is going all out: twice the power!"
    if k == "ability" and d.get("ability") == "cloudnine":
        return f"{mon_name(d['mon'])}'s Cloud Nine: the weather has no effect"
    if k == "revive":
        return f"{mon_name(d['mon'])} was brought back by {mon_name(d['by'])} ({d['hp']})"
    if k == "pp":                                                                    # 053
        return f"{mon_name(d['mon'])}'s {move_name(d['of'])} lost {d['lost']} PP ({d['left']} left)"
    if k == "bond":
        return f"{mon_name(d['by'])} took {mon_name(d['mon'])} down with it (Destiny Bond)"
    if k == "focus":
        return f"{mon_name(d['mon'])} " + ("is tightening its focus (Focus Punch)" if d["move"] == "focuspunch" else "is heating up its beak (Beak Blast)")
    if k == "transform":
        return f"{mon_name(d['mon'])} transformed into {mon_name(d['target'])}"
    if k == "court":
        return f"{mon_name(d['mon'])} swapped what lies on the two sides (Court Change)"
    if k == "field" and d["effect"] == "room":
        name = ROOM_NAMES[d["which"]]
        if d.get("end"):
            return f"{name} ended"
        return "No one can leave until the end of the next turn (Fairy Lock)" if d["which"] == "fairylock" else f"{name} is up ({d['turns']} turns)"
    if k == "volatile" and d.get("add") == "stockpile":
        return f"{mon_name(d['mon'])} stockpiled {d['layers']}"
    if k == "volatile" and d.get("remove") == "stockpile":
        return f"{mon_name(d['mon'])}'s stockpile is gone"
    if k == "ability" and d.get("given"):
        from .labels import ability_name
        return f"{mon_name(d['mon'])} has no ability now" if d["ability"] == "noability" else f"{mon_name(d['mon'])}'s ability is {ability_name(d['ability'])} now"
    if k == "order":
        return f"{mon_name(d['mon'])} moves {'last' if d['move'] == 'quash' else 'next'} ({move_name(d['move'])})"
    if k == "form":
        return f"{mon_name(d['mon'])} changed to {'Blade' if d['form'].endswith('blade') else 'Shield'} Forme!"
    if k == "swap":
        return f"{mon_name(d['mon'])} and {mon_name(d['target'])} switched places!"
    if k == "illusion":
        return f"{mon_name(d['mon'])}'s illusion wore off: it had looked like {mon_name(d['looked'])}"
    if k == "recoil":
        return f"{mon_name(d['mon'])} is hurt by recoil ({d['amount']})"
    if k == "heal":
        return f"{mon_name(d['mon'])} recovers {d['amount']} ({d['hp']})"
    if k == "faint":
        return f"{mon_name(d['mon'])} fainted!"
    if k == "volatile":
        if "remove" in d:
            return f"{mon_name(d['mon'])} is no longer {VOLATILE_WORDS.get(d['remove'], d['remove'])}"
        if d["add"] == "protect":
            return f"{mon_name(d['mon'])} braced behind Protect"
        return f"{mon_name(d['mon'])} is {VOLATILE_WORDS.get(d['add'], 'now ' + d['add'])}"
    if k == "boost":
        stat = STAT_NAMES.get(d["stat"], d["stat"])
        if d["change"] == 0:
            return f"{mon_name(d['mon'])}'s {stat} won't go any further (stage {d['stage']:+d})"
        word = "rose" if d["change"] > 0 else "fell"
        return f"{mon_name(d['mon'])}'s {stat} {word} by {abs(d['change'])} (stage {d['stage']:+d})"
    if k == "field" and d["effect"] == "trick_room":
        if d.get("start"):
            return f"{mon_name(d['mon']) if d.get('mon') else 'Someone'} twisted the dimensions! (Trick Room, {d['turns']} turns)"
        return "The twisted dimensions returned to normal!"
    if k == "field" and d["effect"] == "weather":
        if d.get("start"):
            return f"The weather turned to {WEATHER_WORDS[d['which']]}! ({d['turns']} turns)"
        return f"The {WEATHER_WORDS[d['which']].removeprefix('a ')} ended"
    if k == "field" and d["effect"] == "terrain":
        if d.get("start"):
            return f"{TERRAIN_WORDS[d['which']]} covers the battlefield! ({d['turns']} turns)"
        return f"{TERRAIN_WORDS[d['which']]} faded"
    if k == "item":
        who, name = mon_name(d["mon"]), item_name(d["item"])
        return {"eat": f"{who} ate its {name}", "weaken": f"{name} weakened the damage to {who}",
                "survive": f"{who} hung on using its {name}", "popped": f"{who}'s {name} popped",
                "eject": f"{who} was switched out by its {name}", "red_card": f"{who} held up its {name}",
                "knockoff": f"{who}'s {name} was knocked off!", "trick": f"{who} obtained its {name}",
                "trick_gave": f"{who} gave up its {name}", "bitten": f"{who}'s {name} was eaten by {mon_name(d['by']) if d.get('by') else 'its attacker'}!", "magician": f"{who}'s {name} was stolen!",
                "thief": f"{who}'s {name} was stolen!", "thief_got": f"{who} stole {mon_name(d['by']) if d.get('by') else 'its'} {name}",
                "flung": f"{who} flung its {name}", "recycled": f"{who} found its {name} again", "corroded": f"{who}'s {name} melted away",
                "magician_got": f"{who} stole {mon_name(d['by']) if d.get('by') else 'its'} {name} (Magician)"
                }.get(d.get("cause"), f"{who} used its {name}")
    if k == "field" and d["effect"] == "side":
        who, name = f"P{d['side'] + 1}'s side", SIDE_WORDS[d["which"]]
        if d["which"] == "healingwish":                                          # 051
            return f"{mon_name(d['mon'])}'s {name} waits for who comes in next" if d.get("start") \
                else f"The {name} came true for {mon_name(d['mon'])}"
        if d["which"] in ("future0", "future1"):
            return f"{mon_name(d['mon'])} foresaw an attack" if d.get("start") else "The foreseen attack came" + (f" for {mon_name(d['mon'])}" if d.get("mon") else "")
        if d["which"] in ("wish0", "wish1"):                                     # 053
            return f"{mon_name(d['mon'])} made a wish" if d.get("start") else "The wish came true"
        if d.get("layers") and d.get("start"):                                   # a hazard (038)
            return f"{name} lies on {who}" + (f" ({d['layers']} layers)" if d["layers"] > 1 else "") \
                + (" (Toxic Debris)" if d.get("cause") == "toxicdebris" else "")
        if d.get("end") and d.get("cause") == "absorbed":
            return f"{mon_name(d['mon'])} absorbed the {name} on {who}"
        if d.get("end") and d.get("cause") in ("mortalspin", "rapidspin", "defog", "tidyup"):
            return f"{name} was cleared from {who} ({move_name(d['cause'])})"
        if d.get("start"):
            return f"{name} is up on {who} ({d['turns']} turns)"
        return f"{name} wore off on {who}" if d.get("cause") == "expired" else f"{name} was shattered on {who}"
    if k == "substitute":
        who = mon_name(d["mon"])
        return f"The substitute took {d['amount']} damage for {who}" + (" and faded!" if d["broke"] else f" ({d['left']} left)")
    if k == "ability" and d.get("copied_from"):
        from .labels import ability_name
        return f"{mon_name(d['mon'])} {'copied' if d.get('move') or d.get('cause') else 'traced'} {mon_name(d['copied_from'])}'s {ability_name(d['ability'])}"
    if k == "ability" and d.get("ability") == "emergencyexit":
        return f"{mon_name(d['mon'])}'s Emergency Exit: it retreats!"
    if k == "ability" and d.get("ability") == "synchronize":
        return f"{mon_name(d['mon'])}'s Synchronize passes its status back"
    if k == "perish":
        return f"{mon_name(d['mon'])}'s perish count fell to {d['count']}"
    if k == "skillswap":
        return f"{mon_name(d['mon'])} swapped abilities with {mon_name(d['target'])}: it has {d['got']} now, " \
               f"{mon_name(d['target'])} has {d['gave']}"
    if k == "immune" and d.get("ability") in ("telepathy", "leafguard", "magmaarmor", "limber", "goodasgold", "overcoat", "soundproof", "oblivious", "insomnia", "sturdy"):
        from .labels import ability_name
        return f"{mon_name(d['mon'])}'s {ability_name(d['ability'])} keeps {move_name(d['move'])} off it"
    if k == "ability" and "types" not in d:
        return f"{mon_name(d['mon'])} held on with {d['ability'].title()}!"
    if k == "ability":
        return f"{mon_name(d['mon'])}'s {d['ability']} changed its type to {d['types']}"
    if k == "bounce":
        return f"{mon_name(d['mon'])}'s Magic Bounce sent {move_name(d['move'])} back"
    if k == "crit":
        return "A critical hit!"
    if k == "fail" and d.get("reason") == "already_status":
        return f"{mon_name(d['mon'])} already has a status, so {move_name(d['move'])} fails"
    if k == "fail":
        from .labels import ability_or_words                     # an ability by its name: Damp (051)
        return f"{mon_name(d['mon'])} can't use {move_name(d['move'])}: {ability_or_words(d['reason'])}"
    if k == "immune" and d.get("ability"):
        return f"{mon_name(d['mon'])}'s {d['ability']} absorbed {move_name(d['move'])}"
    if k == "immune":
        return f"It doesn't affect {mon_name(d['mon'])}"
    if k == "redirect":
        return f"{move_name(d['move'])} was drawn to {mon_name(d['mon'])} ({d['cause']})"
    if k == "protected" and d.get("by") in ("wideguard", "quickguard"):
        return f"{mon_name(d['mon'])} was protected by {'Wide' if d['by'] == 'wideguard' else 'Quick'} Guard"
    if k == "protected" and d.get("by") in ("kingsshield", "spikyshield", "banefulbunker"):
        return f"{mon_name(d['mon'])} protected itself ({d['by']})"
    if k == "protected":
        return f"{mon_name(d['mon'])} protected itself"
    if k == "missed" and d.get("reason") == "commanding":
        return f"{mon_name(d['mon'])} is inside Dondozo: {move_name(d['move'])} misses it"
    if k == "missed" and d.get("reason") == "vanished":
        return f"{mon_name(d['mon'])} vanished: {move_name(d['move'])} misses it"
    if k == "missed":
        return f"{mon_name(d['mon'])} avoided the attack"
    if k == "blocked" and d.get("reason") == "psychic_terrain":
        return f"Psychic Terrain protects {mon_name(d['mon'])} from {move_name(d['move'])}"
    if k == "blocked" and d.get("reason") in ("armortail", "queenlymajesty"):
        ability = "Armor Tail" if d["reason"] == "armortail" else "Queenly Majesty"
        return f"{ability} protects {mon_name(d['mon'])} from {move_name(d['move'])}"
    if k == "blocked" and d.get("reason"):
        return f"{move_name(d['move'])} at {mon_name(d['mon'])} was blocked ({d['reason']})"
    if k == "blocked":
        return f"{mon_name(d['mon'])}'s {d.get('ability', 'ability')} blocked the {d.get('stat')} drop"
    if k == "status":
        if "cure" in d:
            return f"{mon_name(d['mon'])} is no longer {STATUS_WORDS.get(d['cure'], d['cure'])}"
        return f"{mon_name(d['mon'])} is {STATUS_WORDS.get(d['add'], d['add'])}"
    if k == "switch" and d.get("cause") == "emergencyexit":
        return f"{mon_name(d['mon'])} was sent out (Emergency Exit)"
    if k == "switch" and d.get("cause"):
        return f"{mon_name(d['mon'])} was sent out ({move_name(d['cause'])})"
    if k == "switch":
        return f"{mon_name(d['mon'])} was sent out"
    if k == "mega":
        return f"{mon_name(d['mon'])} Mega Evolved into {d['form'].replace('-', ' ').title()}! ({d['ability']}, {d['types']})"
    if k == "win":
        return "Draw" if d["side"] == -1 else f"P{d['side'] + 1} wins!"
    if k in ("hit", "rng", "start", "turn", "move"):
        return None
    return f"{k} {d}"


def _hit_counts(events):
    """{index: (mon, n)}: after the event at index, a multi-hit move's line '... was hit n times' (034). For each target
    it follows the last hit's damage (or its Substitute's), as Showdown's does. Only moves with a hit count get one."""
    from .teams import moves_data
    data, after, last = moves_data(), {}, {}

    def close():
        for mon, (n, at) in last.items():
            after[at] = after.get(at, []) + [(mon, n)]
        last.clear()

    for i, e in enumerate(events):
        d = e.data
        if e.kind == "move":
            close()
        elif e.kind == "hit" and (data.get(d.get("move")) or {}).get("multihit"):
            last[d["mon"]] = (d["n"], i)
        elif e.kind in ("damage", "substitute") and d.get("mon") in last and "cause" not in d:
            n, at = last[d["mon"]]
            if events[at].turn == e.turn and all(x.kind not in ("hit", "move") for x in events[at + 1:i]):
                last[d["mon"]] = (n, i)              # the hit's own damage: the line goes after it
    close()
    return after


def render_turn(events, show_rng=False):
    """Lines for one turn's events. A 'move' event starts a new action block."""
    out = []
    counts = _hit_counts(events)
    for i, e in enumerate(events):
        for mon, n in counts.get(i - 1, ()):
            out.append("  " + paint(f"{mon_name(mon)} was hit {n} time{'s' if n != 1 else ''}", "dim"))
        d = e.data
        if e.kind == "move":
            out.append(f"{paint(mon_name(d['mon']), side_style(d['mon']))} used "
                       f"{paint(move_name(d['move']), 'bold')}!")
        elif e.kind == "rng":
            if show_rng:
                out.append(paint(f"      (roll {d['label']} = {d['value']})", "dim"))
        elif e.kind == "hit" and d.get("spread"):
            out.append(paint(f"  hits {mon_name(d['mon'])} (spread)", "dim"))
        else:
            line = _describe(e)
            if line:
                style = KIND_COLORS.get(e.kind)
                if e.kind == "boost":
                    style = "green" if d["change"] > 0 else "yellow" if d["change"] < 0 else "dim"
                name = mon_name(d["mon"]) if d.get("mon") else None
                if name and line.startswith(name):     # team-colored name, event-colored rest
                    line = paint(name, side_style(d["mon"])) + paint(line[len(name):], style)
                else:
                    line = paint(line, style)
                out.append("  " + line)
    for mon, n in counts.get(len(events) - 1, ()):
        out.append("  " + paint(f"{mon_name(mon)} was hit {n} time{'s' if n != 1 else ''}", "dim"))
    return out


def render(replay_data, turn, play, show_rng=False):
    """Play the replay up to the end of `turn` and print that turn only.

    `play` is replay.play_replay. State before the turn comes from playing one turn fewer.
    """
    n = len(replay_data["turns"])
    if not 1 <= turn <= n:
        raise ValueError(f"turn must be between 1 and {n}")
    before = play({**replay_data, "turns": replay_data["turns"][:turn - 1]})
    after = play({**replay_data, "turns": replay_data["turns"][:turn]})
    evs = [e for e in after.log if e.turn == turn]
    lines = [paint(f"=== Turn {turn} ===", "bold cyan"), ""]
    entry = render_turn([e for e in after.log if e.turn == 0], show_rng) if turn == 1 else []
    if entry:                                  # battle-start effects, e.g. Intimidate
        lines += [paint("Switch-in:", "bold"), *entry, ""]
    lines += [paint("Start of turn:", "bold"), *hp_table(before), ""]
    lines += render_turn(evs, show_rng)
    lines += ["", paint("End of turn:", "bold"), *hp_table(after)]
    if after.winner is not None:
        lines.append(paint("Winner: " + ("draw" if after.winner == -1 else f"P{after.winner + 1}"),
                           "bold green"))
    return "\n".join(lines)
