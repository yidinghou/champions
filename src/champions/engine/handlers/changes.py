"""Moves that change an ability or a type (053, step 2). Showdown's rules."""
from ...calc.typechart import chart
from .. import arena
from ..game_hooks import NOT_GIVEN, NOT_REPLACED, give_ability
from ..hooks import on
from ..teams import moves_data
from .signature import _fail


@on("on_hit", "effect:sets_ability")
def sets_ability(battle, ctx):
    """Worry Seed: Insomnia, which wakes a sleeper. Simple Beam: Simple."""
    t, new = ctx.current, ctx.effects["sets_ability"]
    if t.ability in (new, "truant") or t.ability in NOT_REPLACED:
        return _fail(battle, ctx, "ability_stays")
    give_ability(battle, t, new, ctx.move_id, given=True)
    if new == "insomnia" and t.status == "slp":
        t.cure_status()


@on("on_hit", "effect:entrainment")
def entrainment(battle, ctx):
    """The target's ability becomes the user's."""
    user, t = ctx.user, ctx.current
    if t.ability in (user.ability, "truant") or t.ability in NOT_REPLACED or user.ability in NOT_GIVEN:
        return _fail(battle, ctx, "ability_stays")
    give_ability(battle, t, user.ability, ctx.move_id, given=True)


@on("on_hit", "effect:role_play")
def role_play(battle, ctx):
    user, t = ctx.user, ctx.current
    if t.ability == user.ability or t.ability in NOT_GIVEN or user.ability in NOT_REPLACED:
        return _fail(battle, ctx, "cannot_copy")
    give_ability(battle, user, t.ability, ctx.move_id, copied_from=t.ref)


@on("on_hit", "effect:gastro_acid")
def gastro_acid(battle, ctx):
    """The target has no ability until it leaves, and hands that on with Baton Pass."""
    t = ctx.current
    if t.ability in NOT_REPLACED:
        return _fail(battle, ctx, "ability_stays")
    give_ability(battle, t, "noability", ctx.move_id, given=True)
    t.volatiles["gastroacid"] = True


@on("on_hit", "effect:conversion")
def conversion(battle, ctx):
    """The type of the first move it knows."""
    user = ctx.user
    new = moves_data()[user.moves[0]]["type"].lower()
    if new in user.types:
        return _fail(battle, ctx, f"already_{new}")
    user.retype([new])


@on("on_hit", "effect:conversion2")
def conversion2(battle, ctx):
    """A type that resists, or is immune to, the last move the target used; one of them at random."""
    user, last = ctx.user, ctx.current.last_move
    hit = chart()[moves_data()[last]["type"]] if last else {}
    open_ = [t.lower() for t in sorted(hit) if hit[t] < 1 and t.lower() not in user.types]
    if not open_:
        return _fail(battle, ctx, "no_type_to_take")
    user.retype([battle.rng.choice(open_, "conversion2")])


@on("on_hit", "effect:reflect_type")
def reflect_type(battle, ctx):
    """The target's types, one it was given by Trick-or-Treat or Forest's Curse too."""
    user, t = ctx.user, ctx.current
    if not t.types:
        return _fail(battle, ctx, "no_type_to_take")
    user.retype(t.types)
    if "addedtype" in t.volatiles:
        user.volatiles["addedtype"] = t.volatiles["addedtype"]


@on("on_hit", "effect:adds_type")
def adds_type(battle, ctx):
    """Trick-or-Treat: Ghost as well. Forest's Curse: Grass."""
    new = ctx.effects["adds_type"]
    if new in ctx.current.types:
        return _fail(battle, ctx, f"already_{new}")
    ctx.current.add_type(new)


@on("on_hit", "effect:electrify")
def electrify(battle, ctx):
    """The move the target is still to use this turn is Electric."""
    if not arena.yet_to_move(battle, ctx.current):
        return _fail(battle, ctx, "target_already_moved")
    ctx.current.add_volatile("electrify")
