"""Small shared rules for abilities that copy or swap."""
UNCOPYABLE = frozenset({"trace", "noability", "forecast", "multitype", "imposter", "illusion", "disguise", "stancechange",
                        "hungerswitch"})


def copyable(ability):
    return ability not in UNCOPYABLE


# abilities Doodle, Role Play and Entrainment can't give, and abilities nothing can replace or hold down (Showdown's failroleplay and cantsuppress flags)
NOT_GIVEN = frozenset((
    "noability", "asoneglastrier", "asonespectrier", "battlebond", "comatose", "commander", "disguise", "embodyaspectcornerstone",
    "embodyaspecthearthflame", "embodyaspectteal", "embodyaspectwellspring", "flowergift", "forecast", "hungerswitch", "iceface",
    "illusion", "imposter", "multitype", "neutralizinggas", "poisonpuppeteer", "powerconstruct", "powerofalchemy",
    "protosynthesis", "quarkdrive", "receiver", "rkssystem", "schooling", "shieldsdown", "stancechange", "teraformzero",
    "terashell", "terashift", "trace", "wonderguard", "zenmode", "zerotohero"))
NOT_REPLACED = frozenset((
    "noability", "asoneglastrier", "asonespectrier", "battlebond", "comatose", "disguise", "gulpmissile", "iceface", "multitype",
    "powerconstruct", "rkssystem", "schooling", "shieldsdown", "stancechange", "terashift", "zenmode", "zerotohero"))


def replaceable(ability):
    return ability not in NOT_REPLACED


def give_ability(battle, mon, ability, move_id, **data):
    """`mon` has `ability` until it leaves the field, and it starts (053)."""
    from . import forms
    from .game import send_in_ability
    if mon.ability == "illusion":
        forms.show_itself(battle, mon)
    mon.borrow_ability(ability)
    battle.log_event("ability", mon=mon.ref, ability=ability, move=move_id, **data)
    send_in_ability(battle, mon)
