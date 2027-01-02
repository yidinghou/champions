#!/usr/bin/env python3
"""Does the Rust engine play as the Python one does? The Python engine is the reference.

    rust/compare.py parity [--meta N] [--random N] [--seed S] [--show K] [--dump FILE] [--file FILE]
    rust/compare.py restore-parity [--meta N] [--random N] [--seed S] [--show K]
    rust/compare.py bench  [--games N] [--repeat R]

`restore-parity` cuts games partway, hands Rust the snapshot there and lets both play on. `parity` plays the same
games in both engines and compares every event (each random draw is one) and the state digest after the start and after
each turn. It exits non-zero on any mismatch. `--dump` saves the failing games; `--file`
plays a saved file again. `bench` times both engines on meta-team games.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from champions import rustbin, stats                                                     # noqa: E402
from champions.engine import game, items, mega, teams                                    # noqa: E402
from champions.engine.effects_table import INERT_ABILITIES, MODELED_ABILITIES, MOVES     # noqa: E402
from champions.engine.replay import digest, log_to_list, snapshot                        # noqa: E402
from champions.solver.rollout import random_choices                                       # noqa: E402

MAX_TURNS = 60
AFTER_CUT = 30                  # restore parity: how much further both engines play
META_DIR = ROOT / "teams" / "meta"


def meta_teams():
    """Each tournament team as the four it brings, leads first."""
    out = []
    for path in sorted(META_DIR.glob("*.json")):
        entry = json.loads(path.read_text())
        by_species = {spec["species"]: spec for spec in entry["team"]}
        out.append([by_species[name] for name in entry["bring"]])
    return out


def random_spec(rnd, species, stones, abilities, held):
    name = rnd.choice(species)
    spread = [0] * 6
    for _ in range(rnd.randint(0, stats.MAX_SP_TOTAL)):
        i = rnd.randrange(6)
        spread[i] = min(stats.MAX_SP_PER_STAT, spread[i] + 1)
    if rnd.random() < 0.25:                      # about one in four holds its own Mega Stone
        name = rnd.choice(sorted(stones))
        item = rnd.choice(stones[name])
    else:
        item = rnd.choice(held)
    return {"species": name, "ability": rnd.choice(abilities), "item": item,
            "nature": rnd.choice(sorted(set(stats._UP_DOWN) | stats.NEUTRAL)), "sp": "/".join(map(str, spread)),
            "moves": rnd.sample(sorted(set(MOVES) - {"struggle"}), 4)}


def random_pool():
    """Species, who has which Mega Stone, every ability the engine takes and every item it takes."""
    species = sorted(name for name, p in teams._species().items() if not p["is_mega"])
    stones = {}
    for stone in sorted(items._mega_stones()):
        for name in species:
            form = mega.form_for(type("Held", (), {"item": stone, "species": name}))
            if form and mega.form_ability(form) in MODELED_ABILITIES | INERT_ABILITIES:
                stones.setdefault(name, []).append(stone)
    return species, stones, sorted(MODELED_ABILITIES | INERT_ABILITIES), sorted(items.MODELED_ITEMS | items.INERT_ITEMS)


def meta_games(count, rnd):
    pool = meta_teams()
    return [{"label": f"meta {n}", "teams": rnd.sample(pool, 2), "seed": rnd.randrange(2 ** 31),
             "policy_seed": rnd.randrange(2 ** 31), "max_turns": MAX_TURNS, "format": "doubles"} for n in range(count)]


def random_games(count, rnd):
    pool = random_pool()
    out = []
    for n in range(count):
        singles = rnd.random() < 0.15
        sizes = (1, 3, 4) if singles else (2, 3, 4, 4, 6)
        both = []
        for _ in range(2):
            size = rnd.choice(sizes)
            both.append([random_spec(rnd, *pool) for _ in range(size)])
        out.append({"label": f"random {n}", "teams": both, "seed": rnd.randrange(2 ** 31),
                    "policy_seed": rnd.randrange(2 ** 31), "max_turns": MAX_TURNS,
                    "format": "singles" if singles else "doubles"})
    return out


def _spec(species, ability, *moves, **extra):
    return {"species": species, "ability": ability, "moves": list(moves), **extra}


RULE_SETS = [   # (what it exercises, Player 1's Pokémon, Player 2's): the rules of spec 012, in two-a-side games
    ("flare blitz, thaw by move", [_spec("incineroar", "intimidate", "flareblitz", "protect", status="frz"),
                                   _spec("arcanine-hisui", "rockhead", "flareblitz", "protect")],
     [_spec("garchomp", "roughskin", "flamethrower", "protect"), _spec("garchomp", "sandveil", "flamethrower", "protect")]),
    ("rough skin, multi-hit, recoil", [_spec("dragonite", "innerfocus", "dualwingbeat", "wavecrash", "bravebird"),
                                       _spec("incineroar", "intimidate", "iciclespear", "wildcharge")],
     [_spec("sharpedo", "roughskin", "poisonjab", "protect"), _spec("garchomp", "roughskin", "earthquake", "protect")]),
    ("thaw a target", [_spec("houndoom", "unnerve", "flamethrower", "firelash"), _spec("charizard", "blaze", "heatwave", "fireblast")],
     [_spec("garchomp", "sandveil", "dragonclaw", "protect", status="frz"), _spec("azumarill", "thickfat", "icebeam", "protect", status="frz")]),
    ("darkest lariat", [_spec("incineroar", "intimidate", "darkestlariat", "nightslash"), _spec("salazzle", "oblivious", "firelash", "protect")],
     [_spec("sharpedo", "roughskin", "poisonjab", "protect"), _spec("azumarill", "thickfat", "icebeam", "protect")]),
    ("sound and spread", [_spec("sylveon", "pixilate", "hypervoice", "quickattack"), _spec("charizard", "blaze", "heatwave", "protect")],
     [_spec("garchomp", "sandveil", "substitute", "flamethrower"), _spec("meganium", "overgrow", "gigadrain", "protect")]),
    ("magic guard", [_spec("clefable", "magicguard", "flareblitz", "protect"), _spec("incineroar", "intimidate", "flareblitz", "protect")],
     [_spec("garchomp", "roughskin", "flamethrower", "protect"), _spec("rotom", "levitate", "thunderbolt", "protect")]),
    ("knock off, low kick, unburden", [_spec("tyranitar", "sandstream", "knockoff", "lowkick"), _spec("excadrill", "sandrush", "ironhead", "protect")],
     [_spec("sneasler", "unburden", "closecombat", "protect", item="whiteherb"), _spec("salamence", "intimidate", "dracometeor", "protect", item="salamencite")]),
    ("expanding force, trick, scarf", [_spec("indeedee-male", "psychicsurge", "expandingforce", "trick", item="choicescarf"), _spec("corviknight", "mirrorarmor", "bulkup", "roost")],
     [_spec("excadrill", "sandrush", "ironhead", "protect", item="focussash"), _spec("sneasler", "unburden", "closecombat", "protect", item="whiteherb")]),
    ("mirror armor, coaching, power trip, dire claw", [_spec("corviknight", "mirrorarmor", "bulkup", "powertrip", "roost"), _spec("sneasler", "unburden", "direclaw", "coaching")],
     [_spec("salamence", "intimidate", "dracometeor", "protect"), _spec("tyranitar", "sandstream", "earthquake", "rockslide")]),
    ("mirror armor against drops, trick items", [_spec("corviknight", "mirrorarmor", "bulkup", "closecombat"), _spec("indeedee-male", "psychicsurge", "trick", "expandingforce", item="leftovers")],
     [_spec("incineroar", "intimidate", "snarl", "knockoff", item="sitrusberry"), _spec("rampardos", "moldbreaker", "snarl", "lowkick", item="choicescarf")]),
    ("drain, drops, priority", [_spec("rillaboom", "grassysurge", "hornleech", "superpower", "aquajet"), _spec("gengar", "cursedbody", "drainpunch", "bulletpunch")],
     [_spec("dragonite", "innerfocus", "dragonpulse", "protect"), _spec("gyarados", "intimidate", "waterfall", "protect")]),
    ("choice items, assault vest, weakness policy", [_spec("garchomp", "roughskin", "dragonclaw", "earthquake", item="choiceband"), _spec("gholdengo", "goodasgold", "makeitrain", "trick", item="choicespecs")],
     [_spec("rillaboom", "grassysurge", "woodhammer", "fakeout", "protect", item="assaultvest"), _spec("tyranitar", "sandstream", "rockslide", "knockoff", "protect", item="weaknesspolicy")]),
    ("orbs, adrenaline orb, mirror herb", [_spec("incineroar", "intimidate", "snarl", "uturn", "protect", item="mirrorherb"), _spec("milotic", "competitive", "surf", "protect", item="adrenalineorb")],
     [_spec("gliscor", "sandveil", "bulkup", "earthquake", "protect", item="toxicorb"), _spec("conkeldurr", "guts", "bulkup", "drainpunch", item="flameorb")]),
    ("mirror herb on both sides, intimidate", [_spec("salamence", "intimidate", "coaching", "dragonclaw", item="mirrorherb"), _spec("corviknight", "clearbody", "bulkup", "uturn", item="adrenalineorb")],
     [_spec("tatsugiri-curly", "specialorder", "dragonpulse", "protect", item="mirrorherb"), _spec("incineroar", "intimidate", "partingshot", "flareblitz", item="adrenalineorb")]),
    ("026: sucker punch, helping hand, haze, feint", [_spec("kingambit", "defiant", "suckerpunch", "swordsdance", "protect"), _spec("farigiraf", "armortail", "helpinghand", "nastyplot", "protect")],
     [_spec("milotic", "competitive", "haze", "scald", "recover", "muddywater"), _spec("zangoose", "toxicboost", "feint", "facade", "swordsdance", item="toxicorb")]),
    ("026: power rules and stat swaps", [_spec("regidrago", "dragonsmaw", "dragonenergy", "dragonclaw"), _spec("registeel", "clearbody", "bodypress", "heavyslam", "irondefense")],
     [_spec("regigigas", "slowstart", "crushgrip", "knockoff"), _spec("delphox", "blaze", "psyshock", "eruption", "calmmind")]),
    ("026: terrain priority, rising voltage, throat chop", [_spec("rillaboom", "grassysurge", "grassyglide", "highhorsepower", "protect"), _spec("incineroar", "intimidate", "throatchop", "flareblitz")],
     [_spec("primarina", "liquidvoice", "hypervoice", "moonblast", "calmmind"), _spec("regieleki", "transistor", "risingvoltage", "thundercage", "protect")]),
    ("026: freeze-dry, ancient power, heals", [_spec("ninetales-alola", "snowwarning", "freezedry", "blizzard"), _spec("camerupt", "solidrock", "ancientpower", "scorchingsands", "protect")],
     [_spec("sinistcha", "hospitality", "matchagotcha", "protect"), _spec("dragonite", "multiscale", "dragondance", "dragonclaw", "volttackle")]),
    ("026: unaware, justified, stamina, sturdy", [_spec("clefable", "unaware", "moonblast", "followme"), _spec("archaludon", "stamina", "bodypress", "dracometeor")],
     [_spec("lucario", "justified", "swordsdance", "closecombat"), _spec("terrakion", "justified", "sacredsword", "rockslide", "protect")]),
    ("026: sturdy, flame body, poison touch, friend guard", [_spec("aggron", "sturdy", "ironhead", "protect"), _spec("volcarona", "flamebody", "bugbuzz", "protect")],
     [_spec("grafaiai", "poisontouch", "knockoff", "uturn"), _spec("maushold-family-of-four", "friendguard", "feint", "protect")]),
    ("026: download, costar, weak armor, flower veil", [_spec("porygon-z", "download", "recover", "triattack"), _spec("flamigo", "costar", "closecombat", "bravebird")],
     [_spec("armarouge", "weakarmor", "psyshock", "calmmind"), _spec("floette-eternal", "flowerveil", "mistball", "lusterpurge", "calmmind")]),
    ("026: gale wings, natural cure, poison heal, immunity", [_spec("talonflame", "galewings", "acrobatics", "uturn"), _spec("starmie", "naturalcure", "liquidation", "protect")],
     [_spec("gliscor", "poisonheal", "swordsdance", "earthquake", item="toxicorb"), _spec("snorlax", "immunity", "bodyslam", "charm")]),
    ("026: battle bond, last respects, water shuriken", [_spec("greninja-battle-bond", "battlebond", "watershuriken", "darkpulse"), _spec("basculegion-male", "adaptability", "lastrespects", "protect")],
     [_spec("tsareena", "queenlymajesty", "playrough", "faketears"), _spec("swampert", "torrent", "muddywater", "orderup")]),
    ("water compaction, special order", [_spec("heatran", "watercompaction", "flamethrower", "protect"), _spec("tatsugiri-curly", "specialorder", "dragonpulse", "protect")],
     [_spec("azumarill", "thickfat", "aquajet", "waterfall"), _spec("garchomp", "sandveil", "dualwingbeat", "protect")]),
    ("flash fire, stalwart, taunt on encore", [_spec("heatran", "flashfire", "flamethrower", "protect"), _spec("archaludon", "stalwart", "dragonclaw", "substitute")],
     [_spec("charizard", "blaze", "flamethrower", "willowisp", "substitute"), _spec("whimsicott", "prankster", "encore", "taunt", "moonblast")]),
    ("034: stomping tantrum after a failure", [_spec("garchomp", "roughskin", "stompingtantrum", "protect"), _spec("incineroar", "intimidate", "fakeout", "stompingtantrum", "protect")],
     [_spec("charizard", "blaze", "heatwave", "protect"), _spec("rotom", "levitate", "thunderbolt", "protect", "thunderwave")]),
    ("034: triple axel, population bomb, skill link, technician", [_spec("weavile", "pressure", "tripleaxel", "iceshard"), _spec("maushold-family-of-four", "technician", "populationbomb", "tripleaxel", "protect")],
     [_spec("heracross", "skilllink", "tripleaxel", "protect"), _spec("kangaskhan", "scrappy", "populationbomb", "protect", item="brightpowder")]),
    ("034: sure crits, shell and battle armor", [_spec("meowscarada", "overgrow", "flowertrick", "protect", item="scopelens"), _spec("glaceon", "icebody", "frostbreath", "protect")],
     [_spec("torkoal", "shellarmor", "stormthrow", "protect"), _spec("falinks", "battlearmor", "stormthrow", "protect")]),
    ("034: setup moves, stored power, white herb", [_spec("torkoal", "drought", "shellsmash", "storedpower", "protect", item="whiteherb"), _spec("volcarona", "flamebody", "quiverdance", "fierydance", "protect")],
     [_spec("arbok", "intimidate", "coil", "poisonjab", "protect"), _spec("hatterene", "healer", "storedpower", "luminacrash", "calmmind")]),
    ("034: side-effect attacks, grass knot, water spout", [_spec("metagross", "clearbody", "meteormash", "grassknot", "protect"), _spec("skarmory", "sturdy", "steelwing", "breakingswipe", "protect")],
     [_spec("ampharos", "noability", "paraboliccharge", "chargebeam", "waterspout"), _spec("froslass", "cursedbody", "icefang", "infestation", "protect")]),
    ("036: commander, order up, red card, eject button", [_spec("tatsugiri-stretchy", "commander", "dracometeor", "muddywater", "protect", item="shedshell"), _spec("dondozo", "unaware", "orderup", "earthquake", "protect", item="ejectbutton"),
                                                          _spec("pelipper", "drizzle", "uturn", "hurricane", "helpinghand")],
     [_spec("incineroar", "intimidate", "fakeout", "flareblitz", "partingshot", item="redcard"), _spec("garchomp", "roughskin", "earthquake", "dragontail", "protect"),
      _spec("tyranitar", "sandstream", "rockslide", "roar", "toxic")]),
    ("037: super fang, scale shot, foul play, strength sap, life dew, heal pulse, ice spinner, telepathy",
     [_spec("snorlax", "thickfat", "superfang", "foulplay", "lifedew", "healpulse"), _spec("garchomp", "roughskin", "scaleshot", "earthquake", "icespinner", "protect"),
      _spec("venusaur", "overgrow", "strengthsap", "gigadrain", "healpulse", "protect", item="bigroot"), _spec("gardevoir", "telepathy", "dazzlinggleam", "healpulse", "protect")],
     [_spec("rillaboom", "grassysurge", "woodhammer", "fakeout", "protect"), _spec("milotic", "marvelscale", "scald", "lifedew", "protect", item="flameorb"),
      _spec("tyranitar", "sandstream", "rockslide", "foulplay", "protect")]),
    ("037: synchronize, leaf guard, magician, analytic, illuminate, magma armor",
     [_spec("umbreon", "synchronize", "foulplay", "toxic", "muddywater", item="leftovers"), _spec("leafeon", "leafguard", "leafblade", "yawn", "protect", item="lifeorb"),
      _spec("torkoal", "drought", "eruption", "willowisp", "protect", item="charcoal"), _spec("camerupt", "magmaarmor", "earthpower", "thunderwave", "protect", item="sitrusberry")],
     [_spec("delphox", "magician", "flamethrower", "psyshock", "protect"), _spec("starmie", "analytic", "hydropump", "muddywater", "icebeam"),
      _spec("watchog", "illuminate", "superfang", "muddywater", "thunderwave")]),
    ("037: hyper beam, rage fist, beat up, imprison, perish song, phantom force, dragon darts",
     [_spec("dragapult", "infiltrator", "dragondarts", "phantomforce", "uturn", "protect"), _spec("annihilape", "defiant", "ragefist", "closecombat", "protect", "bulkup"),
      _spec("snorlax", "thickfat", "hyperbeam", "perishsong", "imprison", "protect"), _spec("machamp", "noguard", "closecombat", "rockslide", "protect")],
     [_spec("kingambit", "defiant", "beatup", "suckerpunch", "protect", "swordsdance"), _spec("gengar", "cursedbody", "shadowball", "perishsong", "protect"),
      _spec("whimsicott", "prankster", "tailwind", "imprison", "protect", "helpinghand"), _spec("hydreigon", "levitate", "dracometeor", "hyperbeam", "uturn")]),
    ("037: emergency exit, moody, skill swap",
     [_spec("golisopod", "emergencyexit", "leechlife", "aquajet", "protect", item="sitrusberry"), _spec("glalie", "moody", "icywind", "protect", "earthquake"),
      _spec("hatterene", "magicbounce", "skillswap", "dazzlinggleam", "protect"), _spec("scovillain", "moody", "flamethrower", "protect")],
     [_spec("incineroar", "intimidate", "fakeout", "flareblitz", "uturn"), _spec("tyranitar", "sandstream", "rockslide", "skillswap", "protect"),
      _spec("golisopod", "emergencyexit", "leechlife", "aquajet", "protect", item="lifeorb"), _spec("whimsicott", "prankster", "tailwind", "skillswap", "protect")]),
    ("038: hazards, toxic debris, mortal spin",
     [_spec("glimmora", "toxicdebris", "mortalspin", "stealthrock", "toxicspikes", "powergem"), _spec("garchomp", "roughskin", "spikes", "earthquake", "stealthrock", "protect"),
      _spec("venusaur", "overgrow", "leechseed", "gigadrain", "sludgebomb", "protect"), _spec("corviknight", "pressure", "bravebird", "uturn", "roost", "protect")],
     [_spec("incineroar", "intimidate", "fakeout", "flareblitz", "uturn", "knockoff"), _spec("sneasler", "unburden", "closecombat", "direclaw", "fakeout", "protect", item="whiteherb"),
      _spec("toxapex", "regenerator", "infestation", "toxicspikes", "leechseed", "protect"), _spec("skarmory", "sturdy", "spikes", "bravebird", "roost", "uturn")]),
    ("038: magic bounce, magic guard, poison and steel",
     [_spec("hatterene", "magicbounce", "dazzlinggleam", "protect", "uturn"), _spec("clefable", "magicguard", "moonblast", "spikes", "protect", item="lifeorb"),
      _spec("toxapex", "regenerator", "infestation", "toxicspikes", "protect"), _spec("kingambit", "defiant", "ironhead", "suckerpunch", "protect")],
     [_spec("glimmora", "toxicdebris", "mortalspin", "stealthrock", "spikes", "toxicspikes"), _spec("garchomp", "roughskin", "stealthrock", "earthquake", "spikes", "protect"),
      _spec("talonflame", "galewings", "bravebird", "uturn", "protect"), _spec("excadrill", "sandrush", "earthquake", "ironhead", "rockslide", "protect")]),
    ("042: disguise, stance change, limber",
     [_spec("mimikyu-disguised", "disguise", "shadowsneak", "playrough", "swordsdance", "protect", item="weaknesspolicy"), _spec("aegislash-shield", "stancechange", "shadowball", "kingsshield", "ironhead", "swordsdance", item="leftovers"),
      _spec("lopunny", "limber", "fakeout", "closecombat", "encore", "protect"), _spec("aegislash-blade", "stancechange", "shadowsneak", "sacredsword", "kingsshield", "protect", nature="quiet", sp="32/0/2/32/0/0")],
     [_spec("excadrill", "moldbreaker", "ironhead", "rockslide", "earthquake", "protect"), _spec("maushold-family-of-four", "technician", "populationbomb", "superfang", "confuseray", "protect"),
      _spec("whimsicott", "prankster", "thunderwave", "confuseray", "moonblast", "encore"), _spec("garchomp", "roughskin", "earthquake", "dragontail", "rockslide", "protect")]),
    ("042: ally switch, upper hand, psych up",
     [_spec("gardevoir", "telepathy", "allyswitch", "healpulse", "psychup", "dazzlinggleam"), _spec("lucario", "innerfocus", "upperhand", "extremespeed", "swordsdance", "closecombat"),
      _spec("indeedee-female", "psychicsurge", "allyswitch", "followme", "psychup", "psychic"), _spec("rillaboom", "grassysurge", "grassyglide", "fakeout", "uturn", "protect")],
     [_spec("whimsicott", "prankster", "allyswitch", "leechseed", "encore", "moonblast"), _spec("kingambit", "defiant", "suckerpunch", "swordsdance", "ironhead", "protect"),
      _spec("dragonite", "multiscale", "extremespeed", "dragondance", "dualwingbeat", "allyswitch"), _spec("scizor", "technician", "bulletpunch", "uturn", "upperhand", "protect", item="ejectbutton")]),
    ("042: illusion, and the spread cut when one is spared",
     [_spec("zoroark-hisui", "illusion", "bittermalice", "hypervoice", "uturn", "protect", item="focussash"), _spec("tyranitar", "sandstream", "rockslide", "earthquake", "protect", "knockoff"),
      _spec("gengar", "cursedbody", "shadowball", "sludgebomb", "protect", "substitute"), _spec("zoroark", "illusion", "darkpulse", "uturn", "substitute", "protect")],
     [_spec("sylveon", "pixilate", "hypervoice", "quickattack", "protect", "calmmind"), _spec("corviknight", "pressure", "bravebird", "uturn", "roost", "protect"),
      _spec("zoroark", "illusion", "darkpulse", "nastyplot", "uturn", "protect", item="ejectbutton"), _spec("whimsicott", "prankster", "allyswitch", "tailwind", "partingshot", "protect")]),
    ("051: good as gold",
     [_spec("gholdengo", "goodasgold", "shadowball", "nastyplot", "stealthrock", "protect", status="par"), _spec("altaria", "naturalcure", "healbell", "perishsong", "helpinghand", "bodyslam"),
      _spec("gholdengo", "goodasgold", "makeitrain", "thunderwave", "trick", "recover", status="psn"), _spec("milotic", "competitive", "lifedew", "coaching", "scald", "protect")],
     [_spec("grimmsnarl", "prankster", "thunderwave", "taunt", "partingshot", "spiritbreak"), _spec("excadrill", "moldbreaker", "toxic", "swagger", "earthquake", "protect"),
      _spec("hatterene", "magicbounce", "leechseed", "dazzlinggleam", "skillswap", "protect"), _spec("whimsicott", "prankster", "encore", "leechseed", "willowisp", "moonblast")]),
    ("051: cursed body, body slam",
     [_spec("froslass", "cursedbody", "icywind", "shadowball", "disable", "protect", item="focussash"), _spec("gengar", "cursedbody", "sludgebomb", "substitute", "willowisp", "protect"),
      _spec("dragapult", "cursedbody", "dragondarts", "uturn", "bodyslam", "protect"), _spec("banette", "cursedbody", "shadowclaw", "suckerpunch", "knockoff", "protect")],
     [_spec("regigigas", "slowstart", "bodyslam", "earthquake", "knockoff", "protect"), _spec("garchomp", "roughskin", "earthquake", "rockslide", "dragonclaw", "protect", item="choicescarf"),
      _spec("maushold-family-of-four", "technician", "populationbomb", "bite", "superfang", "protect"), _spec("incineroar", "intimidate", "flareblitz", "knockoff", "uturn", "fakeout", item="mentalherb")]),
    ("051: cheap moves, attacks",
     [_spec("jolteon", "voltabsorb", "discharge", "thunderfang", "zingzap", "protect"), _spec("cinderace", "blaze", "pyroball", "blazekick", "flamecharge", "temperflare"),
      _spec("skeledirge", "unaware", "torchsong", "slackoff", "lavaplume", "substitute"), _spec("arbok", "intimidate", "acidspray", "firefang", "sludgewave", "glare")],
     [_spec("garchomp", "roughskin", "bulldoze", "substitute", "sandtomb", "scaryface"), _spec("decidueye-hisui", "scrappy", "triplearrows", "trailblaze", "petalblizzard", "substitute"),
      _spec("weavile", "pressure", "icepunch", "crushclaw", "screech", "brutalswing"), _spec("quaquaval", "torrent", "aquastep", "aquatail", "chillingwater", "waterpulse")]),
    ("051: cheap moves, recharge, traps, power",
     [_spec("rhyperior", "solidrock", "rockwrecker", "gigaimpact", "heatcrash", "hardpress"), _spec("sirfetchd", "scrappy", "meteorassault", "firstimpression", "dynamicpunch", "tailslap"),
      _spec("typhlosion", "blaze", "blastburn", "inferno", "smartstrike", "protect"), _spec("stunfisk-galar", "noability", "snaptrap", "whirlpool", "wrap", "bind")],
     [_spec("venusaur", "overgrow", "frenzyplant", "poisonpowder", "stunspore", "sleeppowder"), _spec("blastoise", "torrent", "hydrocannon", "mudshot", "mudslap", "protect"),
      _spec("toxtricity-amped", "noability", "overdrive", "nightdaze", "megakick", "bonerush"), _spec("flapple", "noability", "gravapple", "crosspoison", "skittersmack", "pounce")]),
    ("051: cheap moves, status",
     [_spec("alcremie", "noability", "decorate", "sweetkiss", "acidarmor", "aromaticmist"), _spec("klefki", "prankster", "metalsound", "switcheroo", "cottonspore", "poisonpowder", item="sitrusberry"),
      _spec("arcanine", "intimidate", "howl", "nobleroar", "flatter", "babydolleyes"), _spec("ariados", "noability", "toxicthread", "stringshot", "sweetscent", "tickle")],
     [_spec("rillaboom", "grassysurge", "cottonguard", "teeterdance", "woodhammer", "doubleteam"), _spec("incineroar", "overcoat", "spicyextract", "tearfullook", "featherdance", "agility", item="lumberry"),
      _spec("excadrill", "moldbreaker", "stunspore", "sing", "amnesia", "rockpolish"), _spec("umbreon", "synchronize", "block", "eerieimpulse", "shelter", "cosmicpower")]),
    ("051: cheap moves, the rest",
     [_spec("metagross", "clearbody", "shiftgear", "psyshieldbash", "bulletpunch", "protect"), _spec("talonflame", "galewings", "aircutter", "flamecharge", "substitute", "uturn"),
      _spec("sirfetchd", "noability", "firstimpression", "trailblaze", "substitute", "protect"), _spec("gyarados", "intimidate", "aquastep", "aquatail", "torchsong", "substitute")],
     [_spec("whimsicott", "prankster", "substitute", "stunspore", "cottonspore", "moonblast"), _spec("venusaur", "chlorophyll", "sleeppowder", "substitute", "gigadrain", "protect"),
      _spec("gholdengo", "goodasgold", "shadowball", "substitute", "makeitrain", "protect"), _spec("dragonite", "multiscale", "substitute", "extremespeed", "heatcrash", "hardpress")]),
    ("051: explosions, damp, final gambit",
     [_spec("metagross", "clearbody", "explosion", "bulletpunch", "protect", "stealthrock"), _spec("staraptor", "intimidate", "finalgambit", "uturn", "bravebird", "protect", item="lifeorb"),
      _spec("sylveon", "mistysurge", "mistyexplosion", "hypervoice", "helpinghand", "protect"), _spec("gengar", "cursedbody", "selfdestruct", "shadowball", "substitute", "memento", item="shellbell")],
     [_spec("swampert", "damp", "earthquake", "icepunch", "protect", "stealthrock"), _spec("glimmora", "toxicdebris", "explosion", "powergem", "memento", "spikyshield"),
      _spec("garganacl", "sturdy", "explosion", "rockslide", "recover", "wideguard"), _spec("lucario", "innerfocus", "finalgambit", "followme", "closecombat", "substitute", item="focussash")]),
    ("051: healing wish, memento",
     [_spec("gardevoir", "trace", "healingwish", "memento", "allyswitch", "mistyexplosion"), _spec("hatterene", "magicbounce", "healingwish", "psychicnoise", "allyswitch", "trickroom"),
      _spec("latias", "levitate", "healingwish", "helpinghand", "icebeam", "substitute"), _spec("garchomp", "roughskin", "earthquake", "rockslide", "dragonclaw", "protect")],
     [_spec("whimsicott", "prankster", "memento", "stunspore", "taunt", "moonblast"), _spec("incineroar", "intimidate", "fakeout", "partingshot", "willowisp", "knockoff"),
      _spec("glimmora", "toxicdebris", "stealthrock", "spikes", "toxicspikes", "selfdestruct"), _spec("gholdengo", "goodasgold", "memento", "shadowball", "makeitrain", "protect")]),
    ("051: the last ones explode",
     [_spec("metagross", "moldbreaker", "explosion", "selfdestruct"), _spec("staraptor", "noability", "finalgambit", "bravebird")],
     [_spec("politoed", "damp", "explosion", "helpinghand"), _spec("regieleki", "noability", "explosion", "selfdestruct")]),
    ("051: signature moves, attacks",
     [_spec("baxcalibur", "thermalexchange", "glaiverush", "icespinner", "protect", "dragondance", item="lifeorb"), _spec("pawmot", "naturalcure", "doubleshock", "revivalblessing", "closecombat", "fakeout"),
      _spec("tinkaton", "moldbreaker", "gigatonhammer", "knockoff", "protect", "encore"), _spec("typhlosion-hisui", "blaze", "burnup", "shadowball", "overheat", "protect")],
     [_spec("morpeko-full-belly", "hungerswitch", "aurawheel", "fakeout", "protect", "partingshot", item="ejectbutton"), _spec("kleavor", "sheerforce", "stoneaxe", "closecombat", "uturn", "protect"),
      _spec("samurott-hisui", "torrent", "ceaselessedge", "aquajet", "suckerpunch", "substitute"), _spec("garganacl", "sturdy", "saltcure", "recover", "bodypress", "protect")]),
    ("051: signature moves, revival",
     [_spec("pawmot", "ironfist", "revivalblessing", "doubleshock", "batonpass", "protect", item="focussash"), _spec("hatterene", "telepathy", "revivalblessing", "trickroom", "psychic", "protect"),
      _spec("aegislash-shield", "stancechange", "poltergeist", "kingsshield", "closecombat", "ironhead"), _spec("gardevoir", "trace", "moonblast", "healingwish", "psychic", "allyswitch")],
     [_spec("grafaiai", "prankster", "doodle", "gunkshot", "encore", "protect"), _spec("sableye", "prankster", "quash", "foulplay", "willowisp", "fakeout"),
      _spec("decidueye", "overgrow", "spiritshackle", "leafblade", "protect", "uturn"), _spec("garchomp", "intimidate", "earthquake", "rockslide", "explosion", "protect")]),
    ("051: signature moves, crash and terrain",
     [_spec("tsareena", "queenlymajesty", "highjumpkick", "tripleaxel", "protect", "uturn", item="shellbell"), _spec("rillaboom", "grassysurge", "steelroller", "woodhammer", "fakeout", "axekick"),
      _spec("archaludon", "stamina", "steelbeam", "dracometeor", "protect", "electroshot"), _spec("luxray", "intimidate", "supercellslam", "crunch", "voltswitch", "protect")],
     [_spec("blastoise", "torrent", "terrainpulse", "icebeam", "shellsmash", "protect"), _spec("gengar", "noability", "substitute", "shadowball", "poltergeist", "protect"),
      _spec("raichu", "electricsurge", "supercellslam", "fakeout", "snipeshot", "soak"), _spec("clefable", "magicguard", "highjumpkick", "steelbeam", "followme", "moonblast")]),
    ("051: signature moves, status",
     [_spec("kommo-o", "overcoat", "clangoroussoul", "clangingscales", "closecombat", "protect", item="sitrusberry"), _spec("alakazam", "trace", "speedswap", "psychic", "skillswap", "protect"),
      _spec("azumarill", "hugepower", "bellydrum", "aquajet", "playrough", "protect", item="sitrusberry"), _spec("oranguru", "telepathy", "afteryou", "trickroom", "quash", "psychic")],
     [_spec("scizor", "technician", "bugbite", "bulletpunch", "swordsdance", "protect"), _spec("milotic", "competitive", "soak", "scald", "recover", "pluck", item="lumberry"),
      _spec("kecleon", "protean", "soak", "fakeout", "speedswap", "roost"), _spec("serperior", "contrary", "clangoroussoul", "leafstorm", "bellydrum", "doodle", item="leppaberry")]),
    ("051: signature moves, pairs to trade",
     [_spec("greninja", "protean", "soak", "darkpulse", "roost", "uturn"), _spec("charizard", "solarpower", "burnup", "roost", "airslash", "protect", item="charizarditey"),
      _spec("alakazam", "trace", "speedswap", "skillswap", "protect", "psychic", item="alakazite"), _spec("grafaiai", "unburden", "doodle", "pluck", "uturn", "protect", item="oranberry")],
     [_spec("incineroar", "intimidate", "knockoff", "fakeout", "partingshot", "protect", item="persimberry"), _spec("gyarados", "intimidate", "waterfall", "soak", "dragondance", "protect", item="occaberry"),
      _spec("pelipper", "drizzle", "roost", "soak", "hurricane", "tailwind"), _spec("aegislash-shield", "stancechange", "speedswap", "shadowball", "kingsshield", "soak")]),
    ("053: situations, power",
     [_spec("qwilfish", "intimidate", "barbbarrage", "venoshock", "flail", "fellstinger"), _spec("zoroark-hisui", "illusion", "hex", "assurance", "payback", "comeuppance"),
      _spec("typhlosion-hisui", "blaze", "infernalparade", "gyroball", "nightshade", "burningjealousy"), _spec("umbreon", "innerfocus", "round", "lashout", "lastresort", "alluringvoice")],
     [_spec("rhyperior", "solidrock", "avalanche", "reversal", "metalburst", "round", item="sitrusberry"), _spec("toxtricity-low-key", "minus", "electroball", "belch", "magneticflux", "round", item="sitrusberry"),
      _spec("ampharos", "plus", "thunderbolt", "round", "magneticflux", "dragoncheer"), _spec("houndoom", "flashfire", "counter", "burningjealousy", "comeuppance", "payback")]),
    ("053: situations, stages and stats",
     [_spec("medicham", "purepower", "powertrick", "powerswap", "guardswap", "acupressure"), _spec("cofagrigus", "noability", "curse", "powersplit", "guardsplit", "hex"),
      _spec("malamar", "contrary", "topsyturvy", "acupressure", "psychup", "nightslash"), _spec("aegislash-shield", "stancechange", "powertrick", "shadowball", "kingsshield", "swordsdance")],
     [_spec("snorlax", "thickfat", "curse", "bodyslam", "counter", "amnesia"), _spec("venusaur", "chlorophyll", "growth", "sunnyday", "sludgebomb", "curse"),
      _spec("milotic", "competitive", "mirrorcoat", "scald", "dragoncheer", "icebeam"), _spec("garganacl", "clearbody", "curse", "recover", "stoneedge", "guardswap")]),
    ("053: situations, holds and crits",
     [_spec("grapploct", "technician", "octolock", "topsyturvy", "drainpunch", "suckerpunch"), _spec("hydrapple", "regenerator", "syrupbomb", "ficklebeam", "dragoncheer", "growth"),
      _spec("starmie", "analytic", "minimize", "surf", "recover", "round"), _spec("falinks", "defiant", "noretreat", "focusenergy", "closecombat", "counter")],
     [_spec("annihilape", "defiant", "seismictoss", "endeavor", "focusenergy", "ragefist"), _spec("gengar", "cursedbody", "clearsmog", "painsplit", "curse", "shadowball", item="focussash"),
      _spec("gholdengo", "goodasgold", "nastyplot", "shadowball", "makeitrain", "protect", item="shedshell"), _spec("snorlax", "thickfat", "bodyslam", "heavyslam", "belch", "rest", item="lumberry")]),
    ("053: situations, cloud nine and soundproof",
     [_spec("altaria", "cloudnine", "dracometeor", "roost", "perishsong", "hypervoice"), _spec("abomasnow", "soundproof", "blizzard", "auroraveil", "round", "avalanche"),
      _spec("venusaur", "chlorophyll", "growth", "gigadrain", "synthesis", "sludgebomb"), _spec("kommo-o", "soundproof", "clangingscales", "dragoncheer", "counter", "protect")],
     [_spec("torkoal", "drought", "eruption", "clearsmog", "solarbeam", "curse"), _spec("tyranitar", "sandstream", "rockslide", "payback", "lashout", "protect"),
      _spec("excadrill", "moldbreaker", "earthquake", "ironhead", "endeavor", "rockslide"), _spec("incineroar", "intimidate", "partingshot", "fakeout", "flareblitz", "burningjealousy")]),
    ("053: situations, passed on and answered",
     [_spec("espeon", "magicbounce", "batonpass", "curse", "focusenergy", "powerswap"), _spec("gengar", "noability", "curse", "substitute", "nightshade", "painsplit"),
      _spec("dondozo", "unaware", "curse", "wavecrash", "bodyslam", "rest"), _spec("mimikyu-disguised", "disguise", "curse", "playrough", "painsplit", "swordsdance")],
     [_spec("machamp", "noguard", "counter", "dynamicpunch", "round", "focusenergy"), _spec("archaludon", "stamina", "metalburst", "mirrorcoat", "dracometeor", "bodypress"),
      _spec("clefable", "unaware", "followme", "minimize", "psychup", "moonblast"), _spec("gyarados", "moldbreaker", "octolock", "topsyturvy", "waterfall", "dragondance", item="gyaradosite")]),
    ("087: hits an ally is glad of",
     [_spec("whimsicott", "prankster", "beatup", "moonblast", "tailwind", "encore"), _spec("armarouge", "weakarmor", "armorcannon", "psychic", "protect", "heatwave", item="weaknesspolicy"),
      _spec("lucario", "justified", "closecombat", "extremespeed", "crunch", "protect"), _spec("baxcalibur", "thermalexchange", "iciclespear", "glaiverush", "iceshard", "protect")],
     [_spec("archaludon", "stamina", "dracometeor", "bodypress", "flashcannon", "protect"), _spec("scizor", "technician", "dualwingbeat", "uturn", "bulletpunch", "protect"),
      _spec("houndoom", "flashfire", "flamethrower", "beatup", "suckerpunch", "protect"), _spec("excadrill", "moldbreaker", "rockslide", "ironhead", "earthquake", "protect", item="weaknesspolicy")]),
    ("053: abilities changed", [_spec("venusaur", "regenerator", "worryseed", "gastroacid", "sleeppowder", "batonpass"),
                                _spec("slowbro", "oblivious", "simplebeam", "roleplay", "yawn", "calmmind")],
     [_spec("zoroark", "illusion", "entrainment", "nastyplot", "darkpulse", "batonpass"), _spec("garchomp", "roughskin", "entrainment", "rest", "swordsdance", "dragonclaw"),
      _spec("snorlax", "insomnia", "roleplay", "doodle", "bodyslam", "skillswap")]),
    ("053: types changed", [_spec("porygon-z", "adaptability", "conversion", "conversion2", "triattack", "reflecttype"),
                            _spec("trevenant", "naturalcure", "trickortreat", "forestscurse", "shadowclaw", "roost")],
     [_spec("sylveon", "pixilate", "electrify", "hypervoice", "magicpowder", "burnup"), _spec("hawlucha", "unburden", "flyingpress", "soak", "earthquake", "roost"),
      _spec("tauros-paldea-aqua-breed", "intimidate", "ragingbull", "reflect", "electrify", "closecombat")]),
    ("053: items thrown and taken", [_spec("weavile", "unburden", "fling", "thief", "recycle", "knockoff", item="flameorb"),
                                     _spec("snorlax", "thickfat", "stuffcheeks", "recycle", "covet", "belch", item="sitrusberry"),
                                     _spec("swalot", "unnerve", "teatime", "fling", "recycle", "bodyslam", item="lumberry")],
     [_spec("garbodor", "levitate", "corrosivegas", "teatime", "willowisp", "thief", item="whiteherb"),
      _spec("gengar", "cursedbody", "trick", "fling", "substitute", "confuseray", item="kingsrock"),
      _spec("lucario", "justified", "fling", "swordsdance", "recycle", "closecombat", item="mentalherb")]),
    ("053: healing and roots", [_spec("vaporeon", "waterabsorb", "wish", "aquaring", "protect", "surf", item="bigroot"),
                                _spec("venusaur", "regenerator", "ingrain", "gigadrain", "worryseed", "sludgebomb", item="leftovers")],
     [_spec("gogoat", "thickfat", "milkdrink", "bodyslam", "roar", "wish"), _spec("volcarona", "flamebody", "pollenpuff", "dragontail", "willowisp", "substitute", item="redcard"),
      _spec("primarina", "liquidvoice", "sparklingaria", "psychicnoise", "flipturn", "shadowball")]),
    ("053: stored up", [_spec("snorlax", "contrary", "stockpile", "swallow", "spitup", "gastroacid"),
                        _spec("ampharos", "simple", "charge", "thunderbolt", "electroshot", "magnetrise")],
     [_spec("garchomp", "roughskin", "earthquake", "smackdown", "haze", "roar"), _spec("slowbro-galar", "regenerator", "shellsidearm", "stockpile", "spitup", "swallow"),
      _spec("gliscor", "sandveil", "smackdown", "magnetrise", "earthquake", "roost")]),
    ("053: aim, spite and love", [_spec("porygon-z", "download", "lockon", "zapcannon", "hyperbeam", "recover"),
                                  _spec("gengar", "cursedbody", "spite", "destinybond", "torment", "phantomforce"),
                                  _spec("slowking-galar", "regenerator", "eeriespell", "attract", "icebeam", "slackoff", item="leppaberry")],
     [_spec("gallade", "justified", "attract", "nightslash", "closecombat", "encore", item="mentalherb"),
      _spec("mabosstiff", "strongjaw", "jawlock", "rockslide", "dragontail", "waterfall", item="lifeorb"), _spec("hatterene", "magicbounce", "destinybond", "drainingkiss", "dazzlinggleam", "imprison")]),
    ("053: sides cleared and swapped", [_spec("cinderace", "protean", "courtchange", "stealthrock", "tailwind", "pyroball"),
                                        _spec("ariados", "unnerve", "stickyweb", "thunder", "electroweb", "uturn"),
                                        _spec("maushold-family-of-four", "technician", "tidyup", "populationbomb", "substitute", "spikes")],
     [_spec("corviknight", "mirrorarmor", "defog", "uturn", "lightscreen", "bravebird"), _spec("blastoise", "raindish", "rapidspin", "flipturn", "safeguard", "toxicspikes"),
      _spec("milotic", "competitive", "flipturn", "reflect", "mistyterrain", "icywind")]),
    ("053: rooms", [_spec("dragonite", "multiscale", "gravity", "earthquake", "bodypress", "hurricane", item="choiceband"),
                    _spec("hatterene", "magicbounce", "magicroom", "wonderroom", "psychic", "trickroom", item="leftovers")],
     [_spec("klefki", "prankster", "fairylock", "magnetrise", "flashcannon", "uturn", item="focussash"), _spec("rotom-wash", "levitate", "gravity", "highjumpkick", "thunder", "wonderroom", item="choicescarf"),
      _spec("garchomp", "unburden", "earthquake", "fling", "psyshock", "magicroom", item="assaultvest")]),
    ("053: can't stop", [_spec("garchomp", "roughskin", "outrage", "protect", "encore", "earthquake", item="lifeorb"),
                         _spec("venusaur", "chlorophyll", "petaldance", "sleeppowder", "yawn", "thrash", item="lumberry"),
                         _spec("arcanine", "intimidate", "ragingfury", "uproar", "helpinghand", "extremespeed", item="choiceband")],
     [_spec("sylveon", "pixilate", "uproar", "mistyterrain", "throatchop", "hypervoice"), _spec("snorlax", "owntempo", "rest", "sleeptalk", "outrage", "followme", item="chestoberry"),
      _spec("dragonite", "multiscale", "outrage", "safeguard", "roost", "substitute", item="ejectbutton")]),
    ("053: out of sight", [_spec("gyarados", "moldbreaker", "bounce", "dive", "waterfall", "thrash"),
                           _spec("charizard", "solarpower", "fly", "dig", "sunnyday", "smackdown", item="sitrusberry"),
                           _spec("dragonite", "multiscale", "thunder", "hurricane", "fly", "raindance")],
     [_spec("garchomp", "sandveil", "earthquake", "dig", "sandstorm", "surf"), _spec("metagross", "clearbody", "gravity", "smackdown", "whirlpool", "allyswitch"),
      _spec("milotic", "noguard", "surf", "dive", "whirlpool", "encore")]),
    ("053: seen ahead and readied", [_spec("espeon", "magicbounce", "futuresight", "substitute", "allyswitch", "calmmind", item="lifeorb"),
                                     _spec("toucannon", "skilllink", "beakblast", "bulletseed", "uturn", "protect"),
                                     _spec("lucario", "justified", "focuspunch", "substitute", "detect", "extremespeed", item="focussash")],
     [_spec("umbreon", "synchronize", "futuresight", "fakeout", "snarl", "knockoff"), _spec("mimikyu-disguised", "disguise", "destinybond", "shadowclaw", "focuspunch", "trickroom"),
      _spec("slowking", "regenerator", "futuresight", "flipturn", "quash", "instruct", item="weaknesspolicy")]),
    ("053: borrowed moves", [_spec("liepard", "prankster", "copycat", "fakeout", "encore", "snarl", item="choicescarf"),
                             _spec("oranguru", "telepathy", "instruct", "psychic", "trickroom", "sleeptalk"),
                             _spec("snorlax", "thickfat", "sleeptalk", "snore", "rest", "bodyslam", item="leftovers")],
     [_spec("lucario", "prankster", "copycat", "closecombat", "swordsdance", "protect"), _spec("torkoal", "drought", "solarbeam", "eruption", "copycat", "yawn"),
      _spec("garchomp", "roughskin", "dragonclaw", "dig", "instruct", "outrage", item="choiceband")]),
    ("053: transform and one hit", [_spec("ditto", "limber", "transform", item="choicescarf"), _spec("glalie", "innerfocus", "sheercold", "iceshard", "protect", "disable"),
                                    _spec("excadrill", "sandrush", "horndrill", "fissure", "substitute", "earthquake", item="widelens")],
     [_spec("pinsir", "moldbreaker", "guillotine", "xscissor", "trickortreat", "focusenergy", item="pinsirite"), _spec("garganacl", "sturdy", "fissure", "heavyslam", "recover", "saltcure"),
      _spec("aegislash-shield", "stancechange", "shadowball", "kingsshield", "transform", "swordsdance")]),
    ("053: imposter", [_spec("ditto", "imposter", "transform", item="choicescarf"), _spec("garchomp", "roughskin", "earthquake", "dragonclaw", "swordsdance", "protect", item="garchompite"),
                       _spec("incineroar", "intimidate", "uturn", "fakeout", "knockoff", "partingshot")],
     [_spec("charizard", "blaze", "heatwave", "substitute", "skillswap", "protect", item="charizarditey"), _spec("ditto", "imposter", "transform", item="focussash"),
      _spec("whimsicott", "prankster", "skillswap", "tailwind", "moonblast", "allyswitch")]),
    ("053: imposter and forms", [_spec("ditto", "imposter", "transform", item="leftovers"), _spec("ditto", "imposter", "transform", item="lifeorb"),
                                 _spec("pelipper", "drizzle", "hurricane", "uturn", "protect", "tailwind")],
     [_spec("aegislash-shield", "stancechange", "shadowball", "kingsshield", "closecombat", "allyswitch"), _spec("mimikyu-disguised", "disguise", "shadowclaw", "substitute", "trickroom", "playrough"),
      _spec("zoroark", "illusion", "nightdaze", "uturn", "protect", "partingshot"), _spec("morpeko-full-belly", "hungerswitch", "aurawheel", "partingshot", "protect", "lowkick")]),
    ("055: red card, sheer force and allies", [_spec("tauros", "sheerforce", "earthquake", "ironhead", "rockslide", "protect", item="redcard"), _spec("garchomp", "roughskin", "earthquake", "dragonclaw", "rockslide", "protect", item="redcard"),
                                               _spec("archaludon", "stamina", "flashcannon", "bodypress", "protect", item="ejectbutton")],
     [_spec("conkeldurr", "sheerforce", "earthquake", "rockslide", "icepunch", "protect", item="ejectbutton"), _spec("incineroar", "intimidate", "fakeout", "flareblitz", "earthquake", item="redcard"),
      _spec("snorlax", "thickfat", "bodyslam", "earthquake", "protect", item="redcard")]),
    ("053: nothing left", [_spec("snorlax", "rockhead", "bodyslam", item="choiceband"), _spec("umbreon", "magicguard", "torment", "taunt", "spite", "moonlight"),
                           _spec("gengar", "cursedbody", "imprison", "protect", "disable", "shadowball")],
     [_spec("whimsicott", "prankster", "encore", "taunt", "torment", "stunspore"), _spec("corviknight", "pressure", "roost", "protect", "irondefense", item="assaultvest"),
      _spec("sableye", "prankster", "disable", "imprison", "protect", "recover", item="mentalherb")]),
]


def rule_games(per_set, rnd):
    return [{"label": f"rules {name} {n}", "teams": [one, two], "seed": rnd.randrange(2 ** 31),
             "policy_seed": rnd.randrange(2 ** 31), "max_turns": 30, "format": "doubles"}
            for name, one, two in RULE_SETS for n in range(per_set)]


def play(item, record=True):
    """One game in the Python engine, in the form of a `champions-rs run` line. Returns (line, turns played)."""
    battle, states, error = None, [], None
    rnd = random.Random(item["policy_seed"])
    try:
        battle = game.start(item["teams"], item["seed"], item["format"])
        battle.record = record
        if record:
            states.append(digest(battle))
        while battle.winner is None and battle.turn < item["max_turns"]:
            game.play_turn(battle, random_choices(battle, 0, rnd) + random_choices(battle, 1, rnd))
            if record:
                states.append(digest(battle))
    except Exception as e:                      # whatever stops Python must stop Rust too
        error = str(e) or type(e).__name__
    events = log_to_list(battle) if battle is not None and record else []
    line = {"events": events, "states": states, "error": error}
    return json.loads(json.dumps(line)), battle.turn if battle is not None else 0


def advance(item, turns):
    """The item's game after up to `turns` random-policy turns, or None if it can't start or is over by then."""
    rnd = random.Random(item["policy_seed"])
    battle = game.start(item["teams"], item["seed"], item["format"])
    played = []
    while battle.winner is None and battle.turn < turns:
        played.append(random_choices(battle, 0, rnd) + random_choices(battle, 1, rnd))
        game.play_turn(battle, played[-1])
    return (battle, played) if battle.winner is None else None


def play_on(battle, policy_seed, max_turns):
    """Play a battle on with the random policy, in the form of a `champions-rs run` line for a game given as a state."""
    states, error, start = [digest(battle)], None, len(battle.log)
    first, rnd = battle.turn, random.Random(policy_seed)
    try:
        while battle.winner is None and battle.turn < max_turns:
            game.play_turn(battle, random_choices(battle, 0, rnd) + random_choices(battle, 1, rnd))
            states.append(digest(battle))
    except Exception as e:
        error = str(e) or type(e).__name__
    line = {"events": log_to_list(battle)[start:], "states": states, "error": error}
    return json.loads(json.dumps(line)), battle.turn - first


def position(state):
    """A snapshot as Rust is sent it: without the event log, which it doesn't read."""
    return {**state, "log": []}


def restore_parity(args):
    rnd = random.Random(args.seed)
    games = meta_games(args.meta, rnd) + random_games(args.random, rnd)
    started = time.perf_counter()
    cut = []
    for item in games:
        turns = rnd.randint(1, 12)
        reached = advance(item, turns)
        if reached:
            battle = reached[0]
            cut.append((item, turns, battle, {"state": position(snapshot(battle)), "policy_seed": rnd.randrange(2 ** 31),
                                              "max_turns": battle.turn + AFTER_CUT}))
    binary = rustbin.build()
    lines, _ = rustbin.run("run", [sent for *_, sent in cut], "--record", binary=binary)
    return report("restore parity", started, args, [
        (f"{item.get('label', '')} cut after {turns} turns: seed {item['seed']}, policy seed {item['policy_seed']} "
         f"then {sent['policy_seed']}, {item['format']}", item, lambda b=battle, s=sent: play_on(b, s["policy_seed"],
                                                                                          s["max_turns"]), rust)
        for (item, turns, battle, sent), rust in zip(cut, lines)], len(cut) - len(lines))


def report(name, started, args, checks, missing):
    """Run each check's Python side, compare, print the mismatches and the one summary line. A check is
    (title, the game item, a function giving (Python's line, turns), Rust's line). Returns the exit status."""
    turns = events = draws = errors = 0
    failed = []
    for title, item, python_side, rust in checks:
        python, played = python_side()
        turns += played
        events += len(python["events"])
        draws += sum(1 for e in python["events"] if e["kind"] == "rng")
        errors += python["error"] is not None
        found = difference(python, rust)
        if found:
            failed.append((item, f"MISMATCH {title}\n{found}"))
    for _, text in failed[:args.show]:
        print(text)
    if missing:
        print(f"champions-rs returned {missing} fewer lines than games")
    if failed and getattr(args, "dump", None):
        Path(args.dump).write_text(json.dumps([item for item, _ in failed]))
        print(f"failing games saved: rust/compare.py parity --file {args.dump}")
    mismatches = len(failed) + missing
    print(f"{name}: {len(checks)} games, {turns} turns, {events} events, {draws} draws, {errors} engine errors, "
          f"{mismatches} mismatches ({time.perf_counter() - started:.1f} s)")
    return 1 if mismatches else 0


def _first_difference(a, b):
    for i in range(max(len(a), len(b))):
        if i >= len(a) or i >= len(b) or a[i] != b[i]:
            return i
    return None


def _at(seq, i):
    return json.dumps(seq[i]) if i < len(seq) else "(nothing: this engine stopped here)"


def _paths(a, b, path="state"):
    """Where two digests differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            yield from _paths(a.get(k), b.get(k), f"{path}.{k}")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from _paths(x, y, f"{path}[{i}]")
    elif a != b:
        yield f"{path}: Python {json.dumps(a)}, Rust {json.dumps(b)}"


def difference(python, rust):
    """What differs between two lines, as text, or None."""
    i = _first_difference(python["events"], rust.get("events", []))
    if i is not None:
        before = [f"      {json.dumps(e)}" for e in python["events"][max(0, i - 6):i]]
        return "\n".join([f"    event {i} differs. Before it:", *before, f"    Python {_at(python['events'], i)}",
                          f"    Rust   {_at(rust.get('events', []), i)}",
                          f"    errors: Python {python['error']!r}, Rust {rust.get('error')!r}"])
    i = _first_difference(python["states"], rust.get("states", []))
    if i is not None:
        states = rust.get("states", [])
        if i < len(python["states"]) and i < len(states):
            return "\n".join([f"    state {i} differs:", *(f"      {p}" for p in
                                                          list(_paths(python["states"][i], states[i]))[:12])])
        return f"    Python has {len(python['states'])} states, Rust {len(states)}"
    if (python["error"] is None) != (rust.get("error") is None):
        return f"    errors differ: Python {python['error']!r}, Rust {rust.get('error')!r}"
    return None


def parity(args):
    if args.file:
        games = json.loads(Path(args.file).read_text())
    else:
        rnd = random.Random(args.seed)
        games = meta_games(args.meta, rnd) + random_games(args.random, rnd) + rule_games(args.rules, rnd)
    started = time.perf_counter()
    binary = rustbin.build()
    lines, _ = rustbin.run("run", games, "--record", binary=binary)
    return report("parity", started, args, [
        (f"{item.get('label', '')}: seed {item['seed']}, policy seed {item['policy_seed']}, {item['format']}", item,
         lambda g=item: play(g), rust) for item, rust in zip(games, lines)], len(games) - len(lines))


def bench(args):
    games = meta_games(args.games, random.Random(args.seed))
    started = time.perf_counter()
    turns = sum(play(item, record=False)[1] for item in games)
    python = time.perf_counter() - started
    binary = rustbin.build()
    _, timing = rustbin.run("run", games, "--repeat", str(args.repeat), binary=binary)
    measured = dict(re.findall(r"(\S+)=(\S+)", timing))
    rust_ms = float(measured["ms/turn"])
    python_ms = python * 1000 / turns
    print(f"Python: {len(games)} games, {turns} turns, {python_ms:.3f} ms/turn, {len(games) / python:.0f} games/s")
    print(f"Rust:   {timing}")
    print(f"bench: Rust is {python_ms / rust_ms:.0f} times as fast per turn")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("parity")
    p.add_argument("--meta", type=int, default=200)
    p.add_argument("--random", type=int, default=800)
    p.add_argument("--rules", type=int, default=25, help="games per rule set (the rules of spec 012)")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--show", type=int, default=3)
    p.add_argument("--dump")
    p.add_argument("--file")
    p = sub.add_parser("restore-parity")
    p.add_argument("--meta", type=int, default=50)
    p.add_argument("--random", type=int, default=150)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--show", type=int, default=3)
    p = sub.add_parser("bench")
    p.add_argument("--games", type=int, default=400)
    p.add_argument("--repeat", type=int, default=20)
    p.add_argument("--seed", type=int, default=1)
    args = parser.parse_args(argv)
    try:
        commands = {"parity": parity, "restore-parity": restore_parity, "bench": bench}
        return commands[args.command](args)
    except rustbin.RustUnavailable as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
