"""Per-target hit loop: per hit, crit roll, damage roll, damage, then on_hit handlers."""
from ...calc.damage import damage
from .. import arena, decisions, forms, items, screens
from ...calc.field import using
from ...calc.items import berry_halves
from ...calc.typechart import move_effectiveness
from ..hooks import fire
from ..stages import change_stat
from ..status import try_set_status
from ...calc.abilities import CHARGED, breaks
from ..volatiles import CRIT_UP
from .accuracy import lands, move_accuracy
from .substitute import behind

# chance of a crit per crit stage, in percent (1/24, 1/8, 1/2, always)
CRIT_PCT = (100 / 24, 12.5, 50, 100)


def hit_count(ctx):
    """Fixed count, or the 2-5 spread: 2 and 3 at 35% each, 4 and 5 at 15% each. Dragon Darts at two foes hits each
    once; Beat Up hits once per party member that joins in (037)."""
    if ctx.smart:
        return 1
    if ctx.effects.get("beat_up"):
        return len(ctx.hitters)
    mh = ctx.move["multihit"]
    if mh is None:
        if (ctx.user.ability == "parentalbond" and ctx.move["category"] != "Status" and ctx.move["base_power"]
                and "noparentalbond" not in ctx.move["flags"] and "charge" not in ctx.move["flags"]
                and not ctx.spread):
            return 2                                   # Parental Bond: a second hit at 1/4 power
        return 1
    if isinstance(mh, int):
        return mh
    if ctx.user.ability == "skilllink":
        return 5
    r = ctx.battle.rng.randint(1, 100, "hit_count")
    return 2 if r <= 35 else 3 if r <= 70 else 4 if r <= 85 else 5


def beat_up_hitters(battle, user):
    """Beat Up: the user, then every other party member still standing with no status, in team order."""
    return [m for m in battle.sides[user.side].team if m is user or (not m.fainted and not m.status)]


def beat_up_power(mon):
    """One Beat Up hit: 5 + the hitter's base Attack / 10."""
    from ..teams import _species
    return 5 + _species()[mon.species]["stats"]["attack"] // 10


def crit_pct(ctx):
    stage = ctx.effects.get("crit_stage", 0) + (1 if using(ctx.user) == "scopelens" else 0) \
        + sum(ctx.user.volatiles.get(v, 0) for v in CRIT_UP)
    return CRIT_PCT[min(stage, 3)]


def roll_damage(ctx, target, crit, roll, parental=False, hits=1):
    """The damage one hit of the move does to `target` at this roll: the one copy of a hit's damage, read by the hit loop
    and by an observer weighing other sets (028). It draws nothing and changes nothing."""
    b, user = ctx.battle, ctx.user
    ignore = decisions.ignore_for(user, ctx.move, target)
    return damage(user, target, arena.against(arena.as_it_stands(b, ctx.move), user, target), crit=crit, roll=roll, spread=ctx.spread,
                  ignore_immunity_to=ignore, weather=arena.weather_for(b, user), terrain=arena.terrain(b),
                  hit_mod=1024 if parental and hits == 2 else 4096,
                  fairy_aura=any(m.ability == "fairyaura" for s in b.sides for _, m in s.alive_active()),
                  berry_ok=items.can_eat(b, target), screens=() if user.ability == "infiltrator" else screens.active_screens(b, target.side),
                  doubles=b.format == "doubles",
                  charged=any(m is not user and m.ability in CHARGED for _, m in b.sides[user.side].alive_active()),
                  friend_guard=any(m is not target and m.ability == "friendguard"
                                   for _, m in b.sides[target.side].alive_active()))


def slot_of(battle, mon):
    active = battle.sides[mon.side].active
    return active.index(mon.idx) if mon.idx in active else 0


def last_stand(battle, target, dmg):
    """Focus Sash, Focus Band and Endure: a hit that would knock `target` out leaves it on 1 HP. Returns the damage."""
    dmg = items.cap_damage(battle, target, dmg)
    if "endure" in target.volatiles and dmg >= target.hp:
        dmg = target.hp - 1                  # Endure: left on 1 HP
    return dmg


def run(ctx):
    b, user = ctx.battle, ctx.user
    if ctx.effects.get("pollen_puff") and ctx.targets[0].side == user.side:
        ctx.move = {**ctx.move, "base_power": 0}       # at an ally it heals (053)
    damaging = ctx.move["category"] != "Status" and ctx.move["base_power"]
    spread = ctx.spread                                # roll_damage reads it too
    seen = getattr(b, "hit_seen", None)                # an observer told of each hit before it lands (028)
    if ctx.effects.get("beat_up"):
        ctx.hitters = beat_up_hitters(b, user)
    bonds = []
    for target in list(ctx.targets):
        total, hits, dealt = 0, 0, 0
        b.rng.aim(user, target)
        bound = "destinybond" in target.volatiles and target.side != user.side and "futuremove" not in ctx.move["flags"]
        count = hit_count(ctx)
        parental = user.ability == "parentalbond" and ctx.move["multihit"] is None and count == 2
        base = ctx.move["base_power"]
        for _ in range(count):
            if hits and ctx.effects.get("multi_accuracy") and user.ability != "skilllink":
                acc = move_accuracy(ctx)                     # Triple Axel, Population Bomb: each hit rolls, the first miss ends it
                if acc is not True and acc is not None and not lands(ctx, target, acc):
                    break
            hits += 1
            if ctx.effects.get("rising_power"):
                ctx.move = {**ctx.move, "base_power": base * hits}      # Triple Axel: 20, 40, 60
            if ctx.effects.get("beat_up"):
                ctx.move = {**ctx.move, "base_power": beat_up_power(ctx.hitters[hits - 1])}
            b.log_event("hit", mon=target.ref, move=ctx.move_id, n=hits, spread=spread)
            ctx.absorbed = bool(damaging) and forms.absorbs(user, target) and not behind(ctx, target)
            if ctx.effects.get("all_out"):                       # Fickle Beam (053)
                out = b.rng.chance(ctx.effects["all_out"], "allout")
                ctx.move = {**ctx.move, "bp_mod": 8192 if out else 4096}
                if out:
                    b.log_event("allout", mon=user.ref, move=ctx.move_id)
            if damaging and "fixed" in ctx.move:
                dmg = roll_damage(ctx, target, False, 100)       # Super Fang: no crit, no roll (037)
                if ctx.move["fixed"] == "user_hp":
                    user.faint()                                 # it gives the HP it had, whatever takes the hit (051)
            elif damaging:
                no_crit = target.ability in ("shellarmor", "battlearmor") and not breaks(user, target)
                crit = not no_crit and b.rng.chance(crit_pct(ctx), "crit") and not ctx.absorbed
                if crit:
                    b.log_event("crit", mon=target.ref, move=ctx.move_id)
                if seen and not ctx.absorbed:
                    seen(ctx, target, crit=crit, hits=hits, count=count, parental=parental)
                roll = b.rng.randint(85, 100, "damage_roll")
                ignore = decisions.ignore_for(user, ctx.move, target)
                dmg = roll_damage(ctx, target, crit, roll, parental, hits)
                if dmg and not ctx.absorbed and items.can_eat(b, target) and berry_halves(target.item, ctx.move["type"],
                                        move_effectiveness(ctx.move, target.types, ignore)):
                    items.consume(b, target, cause="weaken", move=ctx.move_id)   # the calc already halved this hit
            if damaging:
                if behind(ctx, target):                  # the Substitute takes the hit; nothing reaches the mon
                    sub_state = target.volatiles["substitute"]
                    taken = min(dmg, sub_state["hp"])
                    sub_state["hp"] -= taken
                    ctx.sub_damage[target.ref] = ctx.sub_damage.get(target.ref, 0) + taken
                    broke = sub_state["hp"] <= 0
                    b.log_event("substitute", mon=target.ref, move=ctx.move_id, amount=taken, left=max(0, sub_state["hp"]), broke=broke)
                    if broke:
                        target.remove_volatile("substitute")
                    ctx.current = target
                    fire(b, "on_user_boost", ctx, ["effect:secondary"] if "secondary" in ctx.effects else [])    # Flame Charge still speeds its user up (051)
                    continue
            if ctx.absorbed:
                forms.bust(b, target)                        # the Disguise takes this hit whole (042)
                dealt = 0
                target.struck(user, slot_of(b, user), ctx.move["category"], 0)
            elif damaging:
                if target.ability == "sturdy" and target.hp == target.max_hp <= dmg and not breaks(user, target):
                    dmg = target.hp - 1
                    b.log_event("ability", mon=target.ref, ability="sturdy")
                dmg = last_stand(b, target, dmg)
                before = target.hp
                dealt = target.take(dmg)
                if target is not user:
                    target.struck(user, slot_of(b, user), ctx.move["category"], dealt)
                    if target.facts.get("focus") == "beak" and "contact" in ctx.move["flags"]:
                        try_set_status(b, user, "brn", target, "beakblast", announce=False)      # its beak is red-hot (053)
                if target.fainted and target.ability == "innardsout" and not user.fainted:
                    user.take(before, cause="innardsout")  # Innards Out: the attacker takes the HP the holder had left
                total += dealt
                if target.fainted and dealt and user.ability == "battlebond" and not user.fainted \
                        and "bonded" not in user.volatiles and "transformed" not in user.volatiles and b.sides[target.side].has_living():
                    user.add_volatile("bonded")
                    for stat in ("atk", "spa", "spe"):
                        change_stat(b, user, stat, 1, source=user, cause="self")
            ctx.current = target
            fire(b, "on_hit", ctx, ctx.sources(user, target))
            if damaging and (dealt or ctx.absorbed):
                if (ctx.move["type"] == "Fire" or ctx.effects.get("thaws")) and target.status == "frz" and not target.fainted:
                    target.cure_status()                 # a damaging Fire hit thaws its target
                fire(b, "on_damaging_hit", ctx, ([f"item:{target.item}"] if using(target) else []) + [f"ability:{target.ability}"])
                if user.ability == "poisontouch" and "contact" in ctx.move["flags"] and not target.fainted \
                        and b.rng.chance(30, "poisontouch"):
                    try_set_status(b, target, "psn", user, ctx.move_id, announce=False)
            if using(user) and not ctx.move.get("sheer"):
                fire(b, "on_user_hit", ctx, [f"item:{user.item}"])
            if ctx.absorbed and not target.fainted:
                target.take(forms.bust_cost(target), cause="disguise")
            if target.fainted:
                break
        if ctx.effects.get("rising_power") or ctx.effects.get("beat_up"):
            ctx.move = {**ctx.move, "base_power": base}
        if damaging and hits and target is not user:
            target.times_attacked += hits               # Rage Fist counts every hit, a Substitute's too (037)
        ctx.damage[target.ref] = total
        ctx.hit_count[target.ref] = hits
        if bound and target.fainted:
            bonds.append(target)
    if bonds and not user.fainted:                     # Destiny Bond (053)
        b.log_event("bond", mon=user.ref, by=bonds[0].ref)
        user.faint()
