"""Which species have one gender only, or none (053). A team says nothing of gender, so for every other species it is unknown.
From Showdown's data/pokedex.ts, for the species Champions has; a form named -male or -female says its own."""
ONE_GENDER = {
    "F": "alcremie floette florges froslass hatterene kangaskhan latias salazzle tinkaton tsareena",
    "M": "gallade greninja-ash grimmsnarl latios tauros",
    "N": "cobalion cryogonal ditto falinks gholdengo golurk maushold metagross polteageist porygon-z regice regidrago regieleki "
         "regigigas regirock registeel rotom sinistcha starmie terrakion virizion",
}
COSPLAY = ("pikachu-belle", "pikachu-cosplay", "pikachu-libre", "pikachu-phd", "pikachu-pop-star", "pikachu-rock-star")


def gender(species):
    """"F", "M", "N" (none), or None when it could be either."""
    parts = species.split("-")
    if "female" in parts or species in COSPLAY:
        return "F"
    if "male" in parts:
        return "M"
    return next((g for g, names in ONE_GENDER.items() for n in names.split() if species == n or species.startswith(n + "-")), None)


def may_attract(one, other):
    """Could these two be of opposite genders, as far as their species say?"""
    a, b = gender(one), gender(other)
    return "N" not in (a, b) and (a is None or a != b)
