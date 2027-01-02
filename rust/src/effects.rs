//! Every effect, ability and item handler, dispatched in the order the Python hook registry fires them
//! (engine/hooks.py and engine/handlers/): by hook, then by source in the order the caller lists the sources.

use crate::data::{data, intern, Id, ACC, ATK, DEF, SPA, SPD, SPE};
use crate::changes;
use crate::conditions;
use crate::game;
use crate::held;
use crate::moves::Ctx;
use crate::rules::*;
use crate::calc::{CHARGED, modify, move_effectiveness, stat_with_stage};
use crate::state::{Battle, Volatile, Who, RAISED, V};

/// The abilities with modeled behaviour. Anything else the data calls modeled is refused, per game.
pub const ABILITIES: [&str; 78] = [
    "intimidate", "innerfocus", "oblivious", "owntempo", "scrappy", "guarddog", "clearbody", "whitesmoke",
    "hypercutter", "guts", "magicguard", "drizzle", "drought", "sandstream", "snowwarning", "electricsurge",
    "grassysurge", "mistysurge", "psychicsurge", "chlorophyll", "swiftswim", "sandrush", "slushrush", "surgesurfer",
    "sandforce", "sandveil", "snowcloak", "overcoat", "raindish", "icebody", "unnerve", "lightningrod", "stormdrain",
    "sapsipper", "motordrive", "voltabsorb", "waterabsorb", "hugepower", "purepower", "toughclaws", "adaptability",
    "megalauncher", "strongjaw", "ironfist", "sharpness", "technician", "pixilate", "aerilate", "refrigerate",
    "dragonize", "thickfat", "multiscale", "filter", "shellarmor", "battlearmor", "noguard", "skilllink", "speedboost",
    "unseenfist", "piercingdrill", "infiltrator", "stalwart", "bulletproof", "eelevate", "regenerator", "contrary",
    "defiant", "competitive", "solarpower", "magicbounce", "trace", "moldbreaker", "healer", "prankster",
    "thermalexchange", "sheerforce", "berserk", "fairyaura",
];
pub const MORE_ABILITIES: [&str; 71] = [
    "damp",
    "shadowtag", "protean", "parentalbond", "auraguard", "megasol", "firemane", "spicyspray", "innardsout", "roughskin",
    "rockhead", "mirrorarmor", "unburden", "flashfire",
    "watercompaction", "specialorder",
    "blaze", "overgrow", "torrent", "dragonsmaw", "transistor", "unaware", "justified", "toxicboost", "slowstart",
    "battlebond", "costar", "download", "poisontouch", "flamebody", "immunity", "waterveil", "sturdy", "commander",
    "liquidvoice", "armortail", "queenlymajesty", "stamina", "hospitality", "solidrock", "weakarmor", "galewings",
    "naturalcure", "friendguard", "flowerveil", "poisonheal",
    "toxicdebris",
    "marvelscale", "magmaarmor", "leafguard", "illuminate", "telepathy", "synchronize", "analytic", "magician",
    "emergencyexit", "moody",
    "limber", "disguise", "stancechange", "illusion",
    "goodasgold", "cursedbody", "hungerswitch",
    "cloudnine", "soundproof", "plus", "minus", "insomnia", "simple", "imposter",
];

// ---- on_switch_in ----

pub fn on_switch_in(b: &mut Battle, mon: Who) {
    let ability = b.mon(mon).ability;
    match ability {
        "intimidate" => {
            for foe in b.foes(mon.0) {
                if !b.mon(foe).has_vol("substitute") {
                    change_stat(b, foe, ATK, -1, Some(mon), Cause::Intimidate);
                }
            }
        }
        "specialorder" => drop(change_stat(b, mon, SPA, 1, Some(mon), Cause::Own)),
        "cloudnine" => b.log_mon("ability", mon, [("ability", V::S("cloudnine"))]),
        "slowstart" => b.add_volatile(mon, "slowstart", Volatile::Int(5)),
        "download" => {
            let foes = b.foes(mon.0);
            if foes.is_empty() {
                return;
            }
            let (mut def, mut spd) = (0, 0);
            for foe in foes {
                let f = b.mon(foe);
                def += stat_with_stage(f.stats[2], f.stages[DEF]);
                spd += stat_with_stage(f.stats[4], f.stages[SPD]);
            }
            change_stat(b, mon, if def >= spd { SPA } else { ATK }, 1, Some(mon), Cause::Own);
        }
        "costar" => {
            for (_, ally) in b.alive_active(mon.0) {
                if ally == mon {
                    continue;
                }
                for stat in 0..7 {
                    let change = b.mon(ally).stages[stat] - b.mon(mon).stages[stat];
                    if change != 0 {
                        b.boost(mon, stat, change, vec![("cause", V::S("costar"))]);
                    }
                }
                copy_crit(b, mon, ally);
            }
        }
        "hospitality" => {
            for (_, ally) in b.alive_active(mon.0) {
                if ally != mon && b.mon(ally).hp < b.mon(ally).max_hp {
                    let amount = (b.mon(ally).max_hp / 4).max(1);
                    b.heal(ally, amount, Some("hospitality"));
                }
            }
        }
        "trace" => {
            let copyable = |a: &str| !["trace", "noability", "forecast", "multitype", "imposter", "illusion", "disguise", "stancechange", "hungerswitch"].contains(&a);
            let foes: crate::few::Few<Who> = b.foes(mon.0).into_iter().filter(|f| copyable(b.mon(*f).ability)).collect();
            if foes.is_empty() {
                return;
            }
            let foe = foes[b.choose(foes.len(), "trace")];
            let taken = b.mon(foe).ability;
            b.mon_mut(mon).borrow_ability(taken);
            let from = V::S(b.mon(foe).id);
            b.log_mon("ability", mon, [("ability", V::S(taken)), ("copied_from", from)]);
            on_switch_in(b, mon);
        }
        "drizzle" => drop(set_weather(b, "rain", Some(mon), ability)),
        "drought" => drop(set_weather(b, "sun", Some(mon), ability)),
        "sandstream" => drop(set_weather(b, "sand", Some(mon), ability)),
        "snowwarning" => drop(set_weather(b, "snow", Some(mon), ability)),
        "electricsurge" => drop(set_terrain(b, "electric", Some(mon), ability)),
        "grassysurge" => drop(set_terrain(b, "grassy", Some(mon), ability)),
        "mistysurge" => drop(set_terrain(b, "misty", Some(mon), ability)),
        "psychicsurge" => drop(set_terrain(b, "psychic", Some(mon), ability)),
        _ => {}
    }
}

// ---- on_try_boost: abilities that block or flip a stat change ----

pub fn on_try_boost(b: &Battle, ctx: &mut StatChange) {
    let ability = b.mon(ctx.mon).ability;
    let foe_drop = ctx.cause != Cause::Own && ctx.n < 0;
    match ability {
        "innerfocus" | "oblivious" | "owntempo" | "scrappy" if ctx.cause == Cause::Intimidate => ctx.blocked = true,
        "clearbody" | "whitesmoke" if foe_drop => ctx.blocked = true,
        "hypercutter" if foe_drop && ctx.stat == ATK => ctx.blocked = true,
        "illuminate" if foe_drop && ctx.stat == ACC => ctx.blocked = true, // 037
        "guarddog" if ctx.cause == Cause::Intimidate => ctx.n = 1,
        "mirrorarmor"
            if foe_drop
                && ctx.cause != Cause::MirrorArmor
                && ctx.source.is_some_and(|s| s != ctx.mon)
                && b.mon(ctx.mon).stages[ctx.stat] > -6 =>
        {
            ctx.bounce_to = ctx.source;
            ctx.blocked = true;
        }
        _ => {}
    }
}

// ---- on_hit: the move's own effects, in the effects entry's order ----

pub fn on_hit(b: &mut Battle, ctx: &mut Ctx) {
    let (user, current, id) = (ctx.user, ctx.current, ctx.mv.id);
    for key in ctx.effect_keys() {
        match key {
            "status" => {
                if let Some(status) = ctx.fx.status {
                    try_set_status(b, current, status, Some(user), Some(id), true);
                }
            }
            "rest" => rest(b, user, id),
            "cure_team" => {
                for i in 0..b.sides[user.0].team.len() {
                    let who = (user.0, i);
                    if b.mon(who).fainted() || b.mon(who).status.is_none() {
                        continue;
                    }
                    if good_as_gold(b.mon(user), b.mon(who)) || soundproof(b.mon(user), b.mon(who), &ctx.mv) {
                        let ability = b.mon(who).ability;
                        immune(b, who, Some(id), Some(ability));
                    } else {
                        b.cure_status(who);
                    }
                }
            }
            "yawn" => yawn(b, current, user, id),
            "target_boost" => {
                if !b.mon(current).fainted() {
                    let mut moved = 0;
                    let cause = if current == user { Cause::Own } else { Cause::Foe };
                    let sun = !ctx.fx.sun_boost.is_empty() && weather_for(b, user) == Some("sun"); // Growth (053)
                    for (stat, n) in if sun { &ctx.fx.sun_boost } else { &ctx.fx.target_boost } {
                        moved += change_stat(b, current, *stat, *n, Some(user), cause).abs();
                    }
                    if moved == 0 {
                        ctx.failed = true;
                    }
                }
            }
            "volatile" => {
                if let Some(name) = ctx.fx.volatile {
                    apply_volatile(b, current, name, user, id, true);
                }
            }
            "trap" => {
                if let Some((turns, dmg)) = ctx.fx.trap {
                    trap(b, current, user, id, turns, dmg);
                }
            }
            "protect" => protect(b, ctx.fx.protect.unwrap_or("protect"), user, id),
            "substitute" => substitute(b, user, id),
            "shed_tail" => shed_tail(b, ctx),
            "trick_room" => {
                let mon = V::S(b.mon(user).id);
                if b.arena.trick_room != 0 {
                    b.arena.trick_room = 0;
                    b.log("field", [("effect", V::S("trick_room")), ("end", V::B(true)), ("cause", V::S("reused")), ("mon", mon)]);
                } else {
                    b.arena.trick_room = 5;
                    b.log("field", [("effect", V::S("trick_room")), ("start", V::B(true)), ("turns", V::I(5)), ("mon", mon)]);
                }
            }
            "weather" => {
                if let Some(kind) = ctx.fx.weather {
                    if !set_weather(b, kind, Some(user), id) {
                        fail(b, user, Some(id), intern(&format!("already_{kind}")));
                        ctx.failed = true;
                    }
                }
            }
            "terrain" => {
                if let Some(kind) = ctx.fx.terrain {
                    if !set_terrain(b, kind, Some(user), id) {
                        fail(b, user, Some(id), intern(&format!("already_{kind}")));
                    }
                }
            }
            "weather_heal" => {
                if b.mon(user).hp == b.mon(user).max_hp {
                    fail(b, user, Some(id), "full_hp");
                } else {
                    let amount = heal_amount(b.mon(user).max_hp, weather_for(b, user));
                    b.heal(user, amount, None);
                }
            }
            "roost" => roost(b, ctx),
            "trick" => trick(b, ctx),
            "redirect" => {
                if let Some(name) = ctx.fx.redirect {
                    let order = b.arena.moved.len() as i64 + 1;
                    b.add_volatile(user, name, Volatile::Int(order));
                }
            }
            "side_condition" => {
                if let Some(name) = ctx.fx.side_condition {
                    if let Some(reason) = set_condition(b, user.0, name, user, id) {
                        let reason = if reason == "no_snow" { reason } else { intern(&format!("already_{name}")) };
                        fail(b, user, Some(id), reason);
                    }
                }
            }
            "secondary" => secondary(b, ctx),
            "hazard" => {
                // Stealth Rock, Spikes, Toxic Spikes: a layer on the foes' side (038)
                if let Some(name) = ctx.fx.hazard {
                    if lay_hazard(b, 1 - user.0, name, user, id).is_some() {
                        fail(b, user, Some(id), "max_layers");
                    }
                }
            }
            "heal" => {
                if let Some((n, d)) = ctx.fx.heal {
                    if b.mon(current).hp >= b.mon(current).max_hp {
                        fail(b, current, Some(id), "full_hp");
                        ctx.failed = true;
                    } else {
                        let amount = (b.mon(current).max_hp * n / d).max(1);
                        b.heal(current, amount, Some(id));
                    }
                }
            }
            "strength_sap" => strength_sap(b, ctx),
            "imprison" => {
                // foes can't use any move the user knows while it is on the field (037)
                if b.mon(user).has_vol("imprison") {
                    fail(b, user, Some(id), "already_imprison");
                    ctx.failed = true;
                } else {
                    b.add_volatile(user, "imprison", Volatile::True);
                }
            }
            "perish_song" => perish_song(b, ctx),
            "skill_swap" => skill_swap(b, ctx),
            "heal_pulse" => {
                // half the target's max HP rounded up; 3/4 with Mega Launcher (037)
                let max_hp = b.mon(current).max_hp;
                let amount = if b.mon(user).ability == "megalauncher" { modify(max_hp, 3072) } else { (max_hp + 1) / 2 };
                if b.mon(current).fainted() || b.heal(current, amount, Some(id)) == 0 {
                    let full = b.mon(current).hp >= max_hp;
                    fail(b, current, Some(id), if full { "full_hp" } else { "no_heal" });
                    ctx.failed = true;
                }
            }
            "haze" => {
                for who in [0, 1].into_iter().flat_map(|side| b.alive_active(side).into_iter().map(|(_, w)| w).collect::<Vec<_>>()).collect::<Vec<_>>() {
                    for stat in 0..7 {
                        let stage = b.mon(who).stages[stat];
                        if stage != 0 {
                            b.boost(who, stat, -stage, vec![("cause", V::S("haze"))]);
                        }
                    }
                }
            }
            "psych_up" => {
                // the user's stages become the target's (042)
                for stat in 0..7 {
                    let change = b.mon(current).stages[stat] - b.mon(user).stages[stat];
                    if change != 0 {
                        b.boost(user, stat, change, vec![("cause", V::S("psychup"))]);
                    }
                }
                copy_crit(b, user, current);
            }
            "ally_switch" => ally_switch(b, user, id),
            "self_faint" => {
                if !ctx.fx.faints_always {
                    b.faint(user); // Memento: once it reached its target, even if no stat could drop (051)
                }
            }
            "healing_wish" => {
                if switch_candidates(b, user.0).is_empty() {
                    fail(b, user, Some(id), "no_bench");
                    ctx.failed = true;
                } else {
                    leave_wish(b, user);
                    b.faint(user);
                }
            }
            "shackles" => {
                // Spirit Shackle: the target can't leave while the user stays; Ghost types can (051)
                if !b.mon(current).has_type("ghost") {
                    trap(b, current, user, id, None, false);
                }
            }
            "pays_hp" => pays_hp(b, ctx),
            "speed_swap" => {
                let (mine, theirs) = (b.mon(user).stats[SPE + 1], b.mon(current).stats[SPE + 1]);
                b.mon_mut(user).restat(SPE, theirs);
                b.mon_mut(current).restat(SPE, mine);
                let target = V::S(b.mon(current).id);
                b.log_mon("speedswap", user, [("target", target), ("got", V::I(theirs)), ("gave", V::I(mine))]);
            }
            "soak" => {
                // Soak: a pure Water type; Magic Powder: a pure Psychic one
                let new: Vec<usize> = ctx.fx.new_type.into_iter().collect();
                if b.mon(current).types == new {
                    let name = ctx.fx.new_type.map_or(String::new(), |t| data().type_name(t).to_lowercase());
                    fails(b, ctx, intern(&format!("already_{name}")));
                } else {
                    b.retype(current, new);
                }
            }
            "eat_berry" => {
                // Bug Bite, Pluck: the user eats the target's berry, even one it has just knocked out (051)
                if let Some(item) = b.mon(current).item.filter(|i| i.ends_with("berry") && !b.mon(user).fainted()) {
                    let by = b.mon(user).id;
                    take_item(b, current, "bitten", by);
                    bite(b, user, item);
                }
            }
            "moves_next" => moves_next(b, ctx),
            "curse" => curse(b, ctx),
            "clear_stages" => {
                // Clear Smog (053)
                if !b.mon(current).fainted() {
                    for (stat, stage) in b.mon(current).stages.into_iter().enumerate().filter(|(_, n)| *n != 0) {
                        b.boost(current, stat, -stage, vec![("cause", V::S("clearsmog"))]);
                    }
                }
            }
            "invert_stages" => {
                // Topsy-Turvy: it fails on a target with no stage changed
                let stages = b.mon(current).stages;
                for (stat, stage) in stages.into_iter().enumerate().filter(|(_, n)| *n != 0) {
                    b.boost(current, stat, -2 * stage, vec![("cause", V::S("topsyturvy"))]);
                }
                if stages == [0; 7] {
                    fails(b, ctx, "no_stages");
                }
            }
            "swap_stages" => {
                // Power Swap, Guard Swap
                for stat in &ctx.fx.stats {
                    let gap = b.mon(current).stages[*stat] - b.mon(user).stages[*stat];
                    if gap != 0 {
                        b.boost(user, *stat, gap, vec![("cause", V::S(id))]);
                        b.boost(current, *stat, -gap, vec![("cause", V::S(id))]);
                    }
                }
            }
            "split_stats" => {
                // Power Split, Guard Split: both now have the average of those stats, stages aside
                let (mine, theirs) = (b.mon(user).stats, b.mon(current).stats);
                let new: Vec<(usize, i64)> = ctx.fx.stats.iter().map(|s| (*s, (mine[s + 1] + theirs[s + 1]) / 2)).collect();
                restat(b, user, id, &new);
                restat(b, current, id, &new);
            }
            "power_trick" => {
                let own = b.mon(user).stats;
                restat(b, user, id, &[(ATK, own[DEF + 1]), (DEF, own[ATK + 1])]);
            }
            "crit_up" => {
                // Focus Energy: two crit stages; Dragon Cheer: one, or two for a Dragon
                let two = id == "focusenergy" || b.mon(current).has_type("dragon");
                b.add_volatile(current, id, Volatile::Int(if two { 2 } else { 1 }));
            }
            "random_boost" => {
                // Acupressure: two stages of one stat not yet at +6, accuracy and evasion too
                let open: Vec<usize> = (0..7).filter(|s| b.mon(current).stages[*s] < 6).collect();
                if open.is_empty() {
                    fails(b, ctx, "stats_maxed");
                } else {
                    let stat = open[b.choose(open.len(), "acupressure")];
                    change_stat(b, current, stat, 2, Some(user), Cause::Own);
                }
            }
            "no_retreat" => b.add_volatile(user, "noretreat", Volatile::True),
            "minimize" => {
                if !b.mon(user).has_vol("minimize") {
                    b.add_volatile(user, "minimize", Volatile::True);
                }
            }
            "octolock" => {
                if b.mon(current).has_vol("octolock") {
                    fails(b, ctx, "already_octolock");
                } else {
                    let by = b.mon(user).id;
                    b.add_volatile(current, "octolock", Volatile::Trap { by, turns: None, dmg: false, band: false });
                }
            }
            "magnetic_flux" => {
                // Defense and Sp. Def for whoever on the user's side has Plus or Minus
                let (mut changed, mut anyone) = (0, false);
                for (_, who) in b.alive_active(user.0) {
                    if CHARGED.contains(&b.mon(who).ability) {
                        anyone = true;
                        for stat in [DEF, SPD] {
                            changed += change_stat(b, who, stat, 1, Some(user), Cause::Own).abs();
                        }
                    }
                }
                if changed == 0 {
                    fails(b, ctx, if anyone { "stats_maxed" } else { "nobody_to_charge" });
                }
            }
            "pain_split" => {
                // both end on the average of their HP, each up to its own max; neither damage nor healing
                let half = ((b.mon(user).hp + b.mon(current).hp) / 2).max(1);
                for who in [current, user] {
                    let hp = b.mon(who).hp;
                    if hp > half {
                        b.take(who, hp - half, Some("painsplit"));
                    } else {
                        b.heal(who, half - hp, Some("painsplit"));
                    }
                }
            }
            "doodle" => doodle(b, ctx),
            "revive" => revive(b, ctx),
            "helping_hand" => {
                let count = b.mon(current).vol("helpinghand").map_or(0, Volatile::int);
                b.add_volatile(current, "helpinghand", Volatile::Int(count + 1));
            }
            _ => {
                let _ = changes::on_hit(b, ctx, key) || held::on_hit(b, ctx, key) || conditions::on_hit(b, ctx, key) || crate::turns::on_hit(b, ctx, key);
            }
        }
    }
}

/// Heal half the max HP, and lose the Flying type until the end of the turn (a pure Flying type is Normal).
fn roost(b: &mut Battle, ctx: &mut Ctx) {
    let (user, id) = (ctx.user, ctx.mv.id);
    if b.mon(user).hp == b.mon(user).max_hp {
        fail(b, user, Some(id), "full_hp");
        ctx.failed = true;
        return;
    }
    let amount = heal_amount(b.mon(user).max_hp, None);
    b.heal(user, amount, None);
    let (flying, normal) = (data().type_index("Flying"), data().type_index("Normal"));
    let types = b.mon(user).types.clone();
    if flying.is_some_and(|f| types.contains(&f)) && !b.mon(user).has_vol("roost") {
        let m = b.mon_mut(user);
        m.set_vol("roost", Volatile::Types(types.clone()));
        let kept: Vec<usize> = types.into_iter().filter(|t| Some(*t) != flying).collect();
        m.types = if kept.is_empty() { normal.into_iter().collect() } else { kept };
    }
}

/// The user's item and the target's swap. It fails if neither holds one, if either can't be lost, or if either can't
/// go to its new holder.
fn trick(b: &mut Battle, ctx: &mut Ctx) {
    let (user, target, id) = (ctx.user, ctx.current, ctx.mv.id);
    if target == user || b.mon(target).fainted() {
        return;
    }
    let (mine, theirs) = (b.mon(user).item, b.mon(target).item);
    if mine.is_none() && theirs.is_none() {
        fail(b, user, Some(id), "no_items");
        ctx.failed = true;
        return;
    }
    let ok = (mine.is_none() || can_lose(b.mon(user)))
        && (theirs.is_none() || can_lose(b.mon(target)))
        && theirs.is_none_or(|item| can_get(b.mon(user), item))
        && mine.is_none_or(|item| can_get(b.mon(target), item));
    if !ok {
        fail(b, user, Some(id), "cannot_swap");
        ctx.failed = true;
        return;
    }
    b.mon_mut(user).item = theirs;
    b.mon_mut(target).item = mine;
    for (who, got, gave) in [(user, theirs, mine), (target, mine, theirs)] {
        let (item, cause) = if got.is_some() { (got, "trick") } else { (gave, "trick_gave") };
        b.log_mon("item", who, [("item", V::opt(item)), ("cause", V::S(cause))]);
        if b.mon(who).item.is_none() {
            left_empty(b.mon_mut(who));
        }
    }
    for who in [user, target] {
        b.mon_mut(who).pop_vol("choicelock");
    }
}

fn rest(b: &mut Battle, user: Who, id: Id) {
    let m = b.mon(user);
    let full = m.hp == m.max_hp;
    if full || m.status == Some("slp") {
        fail(b, user, Some(id), if full { "full_hp" } else { "already_asleep" });
        return;
    }
    let awake = (b.mon(user).ability == "insomnia").then_some("insomnia");
    if let Some(reason) = awake.or_else(|| blocks_status(b, user, "slp")) {
        fail(b, user, Some(id), reason);
        return;
    }
    b.cure_status(user);
    let max = b.mon(user).max_hp;
    b.heal(user, max, None);
    b.set_status(user, "slp", 3);
}

fn yawn(b: &mut Battle, t: Who, user: Who, id: Id) {
    if b.sides[t.0].condition("safeguard") != 0 && t != user && b.mon(user).ability != "infiltrator" {
        fail(b, t, Some(id), "safeguard");
        return;
    }
    let status = b.mon(t).status.is_some();
    if status || b.mon(t).has_vol("yawn") {
        fail(b, t, Some(id), if status { "already_status" } else { "already_yawning" });
        return;
    }
    if let Some(reason) = blocks_volatile(b, t, "yawn") {
        fail(b, t, Some(id), reason);
        return;
    }
    b.add_volatile(t, "yawn", Volatile::Int(2));
}

fn protect(b: &mut Battle, kind: Id, user: Who, id: Id) {
    let chain = b.mon(user).vol("protect_chain").map_or(0, Volatile::int);
    if b.arena.pending == Some(0) {
        fail(b, user, Some(id), "last_to_move");
        b.mon_mut(user).set_vol("protect_chain", Volatile::Int(0));
        return;
    }
    let pct = 100.0 / 3f64.powi(chain as i32);
    if !b.chance(pct, "protect") {
        fail(b, user, Some(id), "protect_chain");
        b.mon_mut(user).set_vol("protect_chain", Volatile::Int(0));
        return;
    }
    b.mon_mut(user).set_vol("protect_chain", Volatile::Int(chain + 1));
    if kind == "wideguard" || kind == "quickguard" {
        b.sides[user.0].set_condition(kind, 1);
        let mon = V::S(b.mon(user).id);
        b.log("field", [("effect", V::S("side")), ("which", V::S(kind)), ("side", V::I(user.0 as i64)),
                            ("start", V::B(true)), ("turns", V::I(1)), ("mon", mon), ("cause", V::S(id))]);
    } else if kind == "endure" {
        b.add_volatile(user, "endure", Volatile::True);
    } else {
        b.add_volatile(user, "protect", Volatile::Name(kind));
    }
}

/// Ally Switch: the user and its ally trade places. Used again on the next turn it works 1 time in 3, then 1 in 9, on a
/// count of its own (042).
fn ally_switch(b: &mut Battle, user: Who, id: Id) {
    let chain = b.mon(user).vol("switch_chain").map_or(0, Volatile::int);
    if !b.chance(100.0 / 3f64.powi(chain as i32), "protect:allyswitch") {
        fail(b, user, Some(id), "protect_chain");
        b.mon_mut(user).set_vol("switch_chain", Volatile::Int(0));
        return;
    }
    b.mon_mut(user).set_vol("switch_chain", Volatile::Int(chain + 1));
    let Some((_, ally)) = b.alive_active(user.0).into_iter().find(|(_, w)| *w != user) else {
        fail(b, user, Some(id), "no_ally");
        return;
    };
    b.sides[user.0].active.reverse();
    b.sides[user.0].order.swap(0, 1);
    b.arena.swapped[user.0] = !b.arena.swapped[user.0];
    let target = V::S(b.mon(ally).id);
    b.log_mon("swap", user, [("target", target)]);
    for who in [ally, user] {
        wish_arrives(b, who); // a Healing Wish waiting at the place it now has (051)
    }
}

fn substitute(b: &mut Battle, user: Who, id: Id) {
    let cost = b.mon(user).max_hp / 4;
    if b.mon(user).has_vol("substitute") {
        fail(b, user, Some(id), "already_substitute");
        return;
    }
    if b.mon(user).hp <= cost {
        fail(b, user, Some(id), "too_weak");
        return;
    }
    b.take(user, cost, Some("substitute"));
    b.add_volatile(user, "substitute", Volatile::Substitute { hp: cost });
}

fn shed_tail(b: &mut Battle, ctx: &mut Ctx) {
    let user = ctx.user;
    let cost = (b.mon(user).max_hp + 1) / 2;
    let reason = if switch_candidates(b, user.0).is_empty() {
        Some("no_bench")
    } else if b.mon(user).has_vol("substitute") {
        Some("already_substitute")
    } else if b.mon(user).hp <= cost {
        Some("too_weak")
    } else {
        None
    };
    if let Some(reason) = reason {
        fail(b, user, Some(ctx.mv.id), reason);
        ctx.failed = true;
        return;
    }
    b.take(user, cost, Some("substitute"));
    ctx.shed_hp = cost / 2;
}

/// The hit went into a Substitute: only what the move gives its own user still happens (051).
pub fn own_boosts(b: &mut Battle, ctx: &Ctx) {
    let (user, id) = (ctx.user, ctx.mv.id);
    let Some(all) = ctx.fx.secondary.as_ref().filter(|_| !ctx.no_secondary) else { return };
    let label = if b.record { format!("secondary:{id}") } else { String::new() };
    for sec in all.iter().filter(|s| !s.self_boost.is_empty()) {
        if !b.mon(user).fainted() && b.chance(sec.chance, &label) {
            for (stat, n) in &sec.self_boost {
                change_stat(b, user, *stat, *n, Some(user), Cause::Own);
            }
        }
    }
}

/// The move fails, and so does what would follow it.
pub fn fails(b: &mut Battle, ctx: &mut Ctx, reason: Id) {
    fail(b, ctx.user, Some(ctx.mv.id), reason);
    ctx.failed = true;
}

/// Psych Up and Costar take Focus Energy and Dragon Cheer along with the stages (053).
fn copy_crit(b: &mut Battle, who: Who, from: Who) {
    for name in crate::moves::CRIT_UP {
        b.remove_volatile(who, name);
        if let Some(value) = b.mon(from).vol(name).cloned() {
            b.add_volatile(who, name, value);
        }
    }
}

/// These stats, not their stages, are its own until it leaves the field (053).
fn restat(b: &mut Battle, who: Who, id: Id, new: &[(usize, i64)]) {
    for (stat, value) in new {
        b.mon_mut(who).restat(*stat, *value);
    }
    if b.record {
        let text: Vec<String> = new.iter().map(|(s, n)| format!("{}:{n}", crate::data::STAGE_NAMES[*s])).collect();
        b.log_mon("restat", who, [("move", V::S(id)), ("stats", V::Owned(text.join(",")))]);
    }
}

/// Curse (053). From a Ghost: half its max HP, and the target loses a quarter of its own each turn. From anyone else:
/// slower, stronger.
fn curse(b: &mut Battle, ctx: &mut Ctx) {
    let (user, target) = (ctx.user, ctx.current);
    if ctx.mv.target == "self" {
        let mut changed = 0;
        for (stat, n) in [(SPE, -1), (ATK, 1), (DEF, 1)] {
            changed += change_stat(b, user, stat, n, Some(user), Cause::Own).abs();
        }
        if changed == 0 {
            fails(b, ctx, "stats_maxed");
        }
    } else if b.mon(target).has_vol("curse") {
        fails(b, ctx, "already_curse");
    } else {
        let cost = (b.mon(user).max_hp / 2).max(1);
        b.take(user, cost, Some("curse_cost"));
        b.add_volatile(target, "curse", Volatile::True);
    }
}

fn secondary(b: &mut Battle, ctx: &mut Ctx) {
    let (user, target, id) = (ctx.user, ctx.current, ctx.mv.id);
    if target == user {
        return;
    }
    let Some(all) = &ctx.fx.secondary else { return };
    // the label is only read by the log
    let label = if b.record { format!("secondary:{id}") } else { String::new() };
    for sec in all {
        if b.mon(target).fainted() && sec.self_boost.is_empty() {
            continue; // only the user's own boost outlives the target
        }
        if sec.volatile == Some("flinch")
            && (b.arena.moved.contains(&b.mon(target).id) || b.mon(target).ability == "innerfocus")
        {
            continue;
        }
        if sec.if_rose && !b.mon(target).facts.rose {
            continue; // Alluring Voice, Burning Jealousy: only on one raised this turn (053)
        }
        if !b.chance(sec.chance, &label) {
            continue;
        }
        match sec.volatile {
            Some("confusion") => {
                apply_volatile(b, target, "confusion", user, id, false);
            }
            Some(name @ ("throatchop" | "healblock")) => {
                if !b.mon(target).has_vol(name) {
                    b.add_volatile(target, name, Volatile::Int(2));
                }
            }
            Some("syrupbomb") => {
                if !b.mon(target).has_vol("syrupbomb") {
                    let by = b.mon(user).id;
                    b.add_volatile(target, "syrupbomb", Volatile::Trap { by, turns: Some(3), dmg: false, band: false }); // 053
                }
            }
            Some("saltcure") if b.mon(target).has_vol("saltcure") => {}
            Some(name) => b.add_volatile(target, name, Volatile::True),
            None => {}
        }
        if sec.spite != 0 {
            spite(b, target, id, sec.spite); // Eerie Spell (053)
        }
        let picked = if sec.status_one_of.is_empty() {
            sec.status
        } else {
            let label = if b.record { intern(&format!("status_pick:{id}")) } else { "" };
            Some(sec.status_one_of[b.choose(sec.status_one_of.len(), label)])
        };
        if let Some(status) = picked {
            try_set_status(b, target, status, Some(user), Some(id), false);
        }
        for (stat, n) in &sec.boost {
            change_stat(b, target, *stat, *n, Some(user), Cause::Foe);
        }
        for (stat, n) in &sec.self_boost {
            if !b.mon(user).fainted() {
                change_stat(b, user, *stat, *n, Some(user), Cause::Own);
            }
        }
    }
}

// ---- on_after_all_hits: self-drops, recoil and drain, then the user's item ----

pub fn on_after_all_hits(b: &mut Battle, ctx: &mut Ctx) {
    let user = ctx.user;
    let item = b.mon(user).using();
    for key in ctx.effect_keys() {
        match key {
            "order_up" => {
                // Order Up (036): once it hit, +1 to the stat the form of the Tatsugiri inside the user gives
                if let Some(stat) = order_up_stat(b, user) {
                    if (!ctx.damage.is_empty() || !ctx.sub_damage.is_empty()) && !b.mon(user).fainted() {
                        change_stat(b, user, stat, 1, Some(user), Cause::Own);
                    }
                }
            }
            "self_drop" => {
                if !ctx.damage.is_empty() {
                    for (stat, n) in &ctx.fx.self_drop {
                        change_stat(b, user, *stat, *n, None, Cause::Own);
                    }
                }
            }
            "recoil" => {
                let total = ctx.dealt_total();
                let ability = b.mon(user).ability;
                let paid = total > 0 && !b.mon(user).fainted();
                if let (true, Some((n, d)), false) = (paid, ctx.fx.recoil, ability == "rockhead" || ability == "magicguard") {
                    let amount = ((total * n * 2 + d) / (2 * d)).max(1); // the game rounds, at least 1
                    b.log_mon("recoil", user, [("amount", V::I(amount))]);
                    b.take(user, amount, Some("recoil"));
                }
            }
            "knock_off" => {
                let by = b.mon(user).id;
                for target in ctx.targets.clone() {
                    if b.mon(user).fainted() {
                        break;
                    }
                    let name = b.mon(target).id;
                    let dealt = ctx.damage.iter().find(|(n, _)| *n == name).map_or(0, |(_, d)| *d);
                    if dealt != 0 && !b.mon(target).fainted() && can_lose(b.mon(target)) {
                        take_item(b, target, "knockoff", by);
                    }
                }
            }
            "steals" => held::steals(b, ctx),
            "struggle" => crate::turns::struggled(b, ctx),
            "cures_burn" => conditions::cures_burn(b, ctx),
            "drain" => {
                let total = ctx.dealt_total();
                // a Destiny Bond or Rough Skin may have taken it first (053)
                if let (true, Some((n, d))) = (total > 0 && !b.mon(user).fainted(), ctx.fx.drain) {
                    let mut amount = (total * n / d).max(1);
                    if b.mon(user).using() == Some("bigroot") {
                        amount = amount * 5324 / 4096;
                    }
                    b.heal(user, amount, Some("drain"));
                }
            }
            "recharge" => {
                // Hyper Beam: once it hit, the user must recharge, and has nothing to choose, next turn (037)
                if (!ctx.damage.is_empty() || !ctx.sub_damage.is_empty()) && !b.mon(user).fainted() {
                    let turn = b.turn;
                    b.add_volatile(user, "mustrecharge", Volatile::Int(turn));
                }
            }
            "open_guard" => {
                // Glaive Rush: until its user's next move, everything aimed at it lands and does double damage (051)
                if landed(b, ctx) {
                    b.add_volatile(user, "glaiverush", Volatile::True);
                }
            }
            "spends_type" => {
                if landed(b, ctx) {
                    let left = b.mon(user).types.iter().copied().filter(|t| Some(*t) != ctx.fx.spends_type).collect();
                    b.retype(user, left);
                }
            }
            "ko_boost" => {
                // Fell Stinger: three stages of Attack if the hit knocked its target out (053)
                let felled = ctx.targets.iter().any(|t| {
                    let m = b.mon(*t);
                    m.fainted() && ctx.damage.iter().any(|(n, d)| *n == m.id && *d != 0)
                });
                for (stat, n) in ctx.fx.ko_boost.iter().filter(|_| felled) {
                    if !b.mon(user).fainted() {
                        change_stat(b, user, *stat, *n, Some(user), Cause::Own);
                    }
                }
            }
            "half_recoil" => {
                // Steel Beam: Rock Head doesn't help, Magic Guard does (051)
                if ctx.dealt_total() > 0 && !b.mon(user).fainted() && b.mon(user).ability != "magicguard" {
                    let amount = (b.mon(user).max_hp + 1) / 2;
                    b.take(user, amount, Some(ctx.mv.id));
                }
            }
            "lays" => {
                // Stone Axe, Ceaseless Edge: once it hit, a layer on the foes' side (051)
                let hit = ctx.damage.iter().chain(&ctx.sub_damage).any(|(_, d)| *d != 0);
                if let Some(name) = ctx.fx.lays.filter(|_| hit && !b.mon(user).fainted()) {
                    lay_hazard(b, 1 - user.0, name, user, ctx.mv.id);
                }
            }
            "clear_terrain" => {
                // Ice Spinner: once it hit, the terrain ends; a hit on a Substitute counts only if the user stands (037)
                let hit = ctx.damage.iter().any(|(_, d)| *d != 0);
                let sub = ctx.sub_damage.iter().any(|(_, d)| *d != 0);
                if hit || (sub && !b.mon(user).fainted()) {
                    end_terrain(b, ctx.mv.id);
                }
            }
            "mortal_spin" => {
                // once it hit, the user's side loses its hazards, and the user its Leech Seed and binding;
                // not with Sheer Force, and a hit on a Substitute counts only if the user stands (038)
                let hit = ctx.damage.iter().any(|(_, d)| *d != 0);
                let sub = ctx.sub_damage.iter().any(|(_, d)| *d != 0);
                if !ctx.mv.sheer && (hit || (sub && !b.mon(user).fainted())) {
                    b.remove_volatile(user, "leechseed");
                    clear_hazards(b, user.0, ctx.mv.id, user);
                    if matches!(b.mon(user).vol("trapped"), Some(Volatile::Trap { dmg: true, .. })) {
                        b.remove_volatile(user, "trapped");
                    }
                }
            }
            _ => {}
        }
    }
    if b.mon(user).ability == "magician" {
        magician(b, ctx);
    }
    let total = ctx.dealt_total();
    match item {
        Some("shellbell") => {
            if total > 0 && !b.mon(user).fainted() {
                b.heal(user, (total / 8).max(1), Some("shellbell"));
            }
        }
        Some("lifeorb") => life_orb(b, ctx),
        _ => {}
    }
}

pub fn life_orb(b: &mut Battle, ctx: &Ctx) {
    let m = b.mon(ctx.user);
    if ctx.dealt_total() > 0 && !m.fainted() && m.ability != "magicguard" && !ctx.mv.sheer {
        let amount = (m.max_hp / 10).max(1);
        b.take(ctx.user, amount, Some("lifeorb"));
    }
}

// ---- when a hit lands ----

/// The target was hit by a damaging move: its item, then its ability.
pub fn on_damaging_hit(b: &mut Battle, ctx: &mut Ctx) {
    let (user, target) = (ctx.user, ctx.current);
    let (item, ability) = (b.mon(target).using(), b.mon(target).ability);
    match item {
        Some("rockyhelmet") => {
            if ctx.mv.flag("contact") && !b.mon(user).fainted() && b.mon(user).ability != "magicguard" {
                let amount = (b.mon(user).max_hp / 6).max(1);
                b.take(user, amount, Some("rockyhelmet"));
            }
        }
        Some("airballoon") => consume(b, target, "popped", None),
        Some("weaknesspolicy") if !b.mon(target).fainted() && !ctx.absorbed => {
            let ignore = ignored_immunities(b.mon(user), &ctx.mv, b.mon(target));
            if move_effectiveness(&ctx.mv, &b.mon(target).types, ignore) > 1.0 {
                consume(b, target, "policy", None);
                for stat in [ATK, SPA] {
                    change_stat(b, target, stat, 2, Some(target), Cause::Own);
                }
            }
        }
        _ => {}
    }
    match ability {
        "toxicdebris" => {
            // hit by a physical attack, it lays Toxic Spikes on its foes' side, even if it fainted (038)
            if ctx.mv.category == "Physical" {
                lay_hazard(b, 1 - target.0, "toxicspikes", target, "toxicdebris");
            }
        }
        "illusion" => {
            // an attack that damages it shows who it is (042)
            crate::forms::show_itself(b, target);
        }
        "roughskin" => {
            if ctx.mv.flag("contact") && !b.mon(user).fainted() && b.mon(user).ability != "magicguard" {
                let amount = (b.mon(user).max_hp / 8).max(1);
                b.take(user, amount, Some("roughskin"));
            }
        }
        "thermalexchange" => {
            if ctx.mv.type_is("Fire") {
                change_stat(b, target, ATK, 1, Some(target), Cause::Own);
            }
        }
        "watercompaction" => {
            if ctx.mv.type_is("Water") && !b.mon(target).fainted() {
                change_stat(b, target, DEF, 2, Some(target), Cause::Own);
            }
        }
        "justified" => {
            if ctx.mv.type_is("Dark") && !b.mon(target).fainted() {
                change_stat(b, target, ATK, 1, Some(target), Cause::Own);
            }
        }
        "stamina" => {
            if !b.mon(target).fainted() {
                change_stat(b, target, DEF, 1, Some(target), Cause::Own);
            }
        }
        "weakarmor" => {
            if ctx.mv.category == "Physical" && !b.mon(target).fainted() {
                change_stat(b, target, DEF, -1, Some(target), Cause::Own);
                change_stat(b, target, SPE, 2, Some(target), Cause::Own);
            }
        }
        "flamebody" => {
            if ctx.mv.flag("contact") && !b.mon(user).fainted() && b.chance(30.0, "flamebody") {
                try_set_status(b, user, "brn", Some(target), Some(ctx.mv.id), false);
            }
        }
        "cursedbody" => {
            // for each hit, contact or not, even if it fainted: the move that hit it is disabled (051)
            if !b.mon(user).fainted() && !b.mon(user).has_vol("disable") && b.chance(30.0, "cursedbody") {
                let id = ctx.mv.id;
                let m = b.mon(user);
                if m.moves.iter().position(|x| *x == id).is_some_and(|i| m.pp[i] > 0) {
                    b.add_volatile(user, "disable", Volatile::Timed { mv: id, turns: DISABLE_TURNS });
                }
            }
        }
        "spicyspray" => {
            if !b.mon(user).fainted() {
                try_set_status(b, user, "brn", Some(target), Some(ctx.mv.id), false);
            }
        }
        _ => {}
    }
}

/// The user's move hit a target: the user's item.
pub fn on_user_hit(b: &mut Battle, ctx: &mut Ctx) {
    let (user, t) = (ctx.user, ctx.current);
    if b.mon(user).using() != Some("kingsrock") || !ctx.mv.damaging() || b.mon(t).fainted() || t == user {
        return;
    }
    if ctx.secondary_flinches() || b.arena.moved.contains(&b.mon(t).id) || b.mon(t).ability == "innerfocus" {
        return;
    }
    if b.chance(10.0, "kingsrock") {
        b.add_volatile(t, "flinch", Volatile::True);
    }
}

/// The target survived the move: Eject Button and Red Card.
pub fn on_after_hit_target(b: &mut Battle, ctx: &mut Ctx) {
    let (holder, attacker) = (ctx.current, ctx.user);
    match b.mon(holder).using() {
        Some("ejectbutton") => {
            let bench = switch_candidates(b, holder.0);
            if !bench.is_empty() && !b.mon(holder).fainted() && !held(b.mon(holder)) {
                let slot = b.slot_of(holder);
                consume(b, holder, "eject", None);
                if let Some(slot) = slot {
                    game::run_switch(b, holder.0, slot, bench[0], None, None);
                }
            }
        }
        Some("redcard") => {
            if b.mon(attacker).fainted() || attacker.0 == holder.0 {
                return;
            }
            let Some(slot) = b.slot_of(attacker) else { return };
            let bench = switch_candidates(b, attacker.0);
            if !bench.is_empty() {
                consume(b, holder, "red_card", None);
                if held(b.mon(attacker)) || b.mon(attacker).has_vol("ingrain") {
                    return; // used up, but Commander (036) or its roots (053) keep it in
                }
                let to = bench[b.choose(bench.len(), "redcard")];
                game::run_switch(b, attacker.0, slot, to, None, None);
            }
        }
        _ => {}
    }
}

// ---- on_update: berries, herbs and seeds ----

pub const MENTAL_HERB_CURES: [&str; 6] = ["taunt", "encore", "disable", "torment", "attract", "healblock"];

/// `who` eats a berry it took from someone (Bug Bite, Pluck): its effect at once, whatever its own condition (051).
pub fn bite(b: &mut Battle, who: Who, item: Id) {
    ate(b.mon_mut(who));
    let max = b.mon(who).max_hp;
    match item {
        "sitrusberry" => drop(b.heal(who, (max / 4).max(1), Some(item))),
        "oranberry" => drop(b.heal(who, 10, Some(item))),
        _ => {}
    }
    let status = b.mon(who).status;
    if status.is_some_and(|s| item == "lumberry" || cures(item).is_some_and(|c| c.contains(&s))) {
        b.cure_status(who);
    }
    if item == "lumberry" || item == "persimberry" {
        b.remove_volatile(who, "confusion");
    }
    if item == "leppaberry" {
        let m = b.mon(who);
        let full = |i: usize| data().move_pp.get(m.moves[i]).copied().unwrap_or(0);
        let low = (0..m.pp.len()).find(|i| m.pp[*i] == 0).or_else(|| (0..m.pp.len()).find(|i| m.pp[*i] < full(*i)));
        if let Some(i) = low {
            let now = (m.pp[i] + 10).min(full(i));
            b.mon_mut(who).pp[i] = now;
        }
    }
}

fn cures(item: &str) -> Option<&'static [&'static str]> {
    Some(match item {
        "cheriberry" => &["par"],
        "chestoberry" => &["slp"],
        "pechaberry" => &["psn", "tox"],
        "rawstberry" => &["brn"],
        "aspearberry" => &["frz"],
        _ => return None,
    })
}

pub fn on_update(b: &mut Battle, who: Who) {
    let Some(item) = b.mon(who).using() else { return };
    let eat = can_eat(b, who);
    let m = b.mon(who);
    let (hp, max, status) = (m.hp, m.max_hp, m.status);
    match item {
        "sitrusberry" | "oranberry" => {
            if eat && hp * 2 <= max && !b.mon(who).has_vol("healblock") {
                consume(b, who, "eat", None);
                let amount = if item == "sitrusberry" { (max / 4).max(1) } else { 10 };
                b.heal(who, amount, Some(item));
            }
        }
        "lumberry" => {
            if eat && (status.is_some() || b.mon(who).has_vol("confusion")) {
                consume(b, who, "eat", None);
                b.cure_status(who);
                b.remove_volatile(who, "confusion");
            }
        }
        "persimberry" => {
            if eat && b.mon(who).has_vol("confusion") {
                consume(b, who, "eat", None);
                b.remove_volatile(who, "confusion");
            }
        }
        "leppaberry" => {
            if eat {
                if let Some(i) = b.mon(who).pp.iter().position(|pp| *pp == 0) {
                    let mv = b.mon(who).moves[i];
                    consume(b, who, "eat", Some(("move", V::S(mv))));
                    b.mon_mut(who).pp[i] = data().move_pp.get(mv).copied().unwrap_or(10).min(10);
                }
            }
        }
        "mirrorherb" => {
            let mut raised = [0i64; 7];
            for foe in b.foes(who.0) {
                for (i, name) in RAISED.iter().enumerate() {
                    raised[i] += b.mon(foe).vol(name).map_or(0, Volatile::int);
                }
            }
            if raised.iter().any(|n| *n != 0) {
                consume(b, who, "herb", None);
                let sign = match b.mon(who).ability {
                    "contrary" => -1,
                    "simple" => 2,
                    _ => 1,
                };
                for (stat, n) in raised.into_iter().enumerate().filter(|(_, n)| *n != 0) {
                    b.boost(who, stat, sign * n, vec![("cause", V::S("mirrorherb"))]);
                }
            }
        }
        "whiteherb" => {
            let low: Vec<usize> = (0..7).filter(|i| b.mon(who).stages[*i] < 0).collect();
            if !low.is_empty() {
                consume(b, who, "herb", None);
                for i in low {
                    b.mon_mut(who).stages[i] = 0;
                }
            }
        }
        "mentalherb" => {
            if MENTAL_HERB_CURES.iter().any(|v| b.mon(who).has_vol(v)) {
                consume(b, who, "herb", None);
                for v in MENTAL_HERB_CURES {
                    b.remove_volatile(who, v);
                }
            }
        }
        "electricseed" | "grassyseed" | "mistyseed" | "psychicseed" => {
            let (kind, stat) = match item {
                "electricseed" => ("electric", crate::data::DEF),
                "grassyseed" => ("grassy", crate::data::DEF),
                "mistyseed" => ("misty", crate::data::SPD),
                _ => ("psychic", crate::data::SPD),
            };
            if terrain(b) == Some(kind) {
                consume(b, who, "seed", None);
                change_stat(b, who, stat, 1, Some(who), Cause::Own);
            }
        }
        _ => {
            if let Some(statuses) = cures(item) {
                if eat && status.is_some_and(|s| statuses.contains(&s)) {
                    consume(b, who, "eat", None);
                    b.cure_status(who);
                }
            }
        }
    }
}

/// End of turn, the holder's item.
pub fn on_residual(b: &mut Battle, who: Who) {
    if b.mon(who).using() == Some("leftovers") {
        let amount = (b.mon(who).max_hp / 16).max(1);
        b.heal(who, amount, Some("leftovers"));
    }
}

// ---- 037: handlers/backlog.py ----

/// Strength Sap: the user heals by the target's Attack as it stands (its stage counted, nothing else), then the target's
/// Attack drops by 1. It fails at -6, and when neither happens.
fn strength_sap(b: &mut Battle, ctx: &mut Ctx) {
    let (user, t, id) = (ctx.user, ctx.current, ctx.mv.id);
    if b.mon(t).stages[ATK] == -6 {
        fail(b, t, Some(id), "stat_min");
        ctx.failed = true;
        return;
    }
    let atk = stat_with_stage(b.mon(t).stats[ATK + 1], b.mon(t).stages[ATK]);
    let dropped = change_stat(b, t, ATK, -1, Some(user), Cause::Foe);
    let amount = if b.mon(user).using() == Some("bigroot") { modify(atk, 5324) } else { atk };
    let healed = if b.mon(user).fainted() { 0 } else { b.heal(user, amount, Some("strengthsap")) };
    if dropped == 0 && healed == 0 {
        fail(b, user, Some(id), "no_effect");
        ctx.failed = true;
    }
}

/// Magician: an attack that hit takes the item of the first Pokémon it hit, fastest first, if the user holds none.
/// Not with Sheer Force on, and not with a status move.
fn magician(b: &mut Battle, ctx: &Ctx) {
    let user = ctx.user;
    if b.mon(user).fainted() || b.mon(user).item.is_some() || ctx.mv.is_status() || ctx.mv.sheer {
        return;
    }
    let mut hit: Vec<Who> = ctx
        .targets
        .iter()
        .copied()
        .filter(|t| {
            let name = b.mon(*t).id;
            *t != user && (ctx.damage.iter().any(|(n, _)| *n == name) || ctx.sub_damage.iter().any(|(n, _)| *n == name))
        })
        .collect();
    hit.sort_by_key(|t| -game::speed(b, *t));
    for t in hit {
        if can_lose(b.mon(t)) {
            let item = b.mon(t).item;
            let by = b.mon(user).id;
            take_item(b, t, "magician", by);
            b.mon_mut(user).item = item;
            let from = b.mon(t).id;
            b.log_mon("item", user, [("item", V::opt(item)), ("cause", V::S("magician_got")), ("by", V::S(from))]);
            return;
        }
    }
}

/// Perish Song: every Pokémon on the field not already counting starts at 3 (4 here, counted down at the end of this
/// turn); out of reach it is missed, and Good as Gold is immune. It fails if nobody was touched.
fn perish_song(b: &mut Battle, ctx: &mut Ctx) {
    let (user, id) = (ctx.user, ctx.mv.id);
    let mut touched = false;
    for who in b.all_active() {
        if let Some(why) = out_of_reach(user, Some(id), b, who, None) {
            b.log_mon("missed", who, [("move", V::S(id)), ("reason", V::S(why))]);
            touched = true;
        } else if good_as_gold(b.mon(user), b.mon(who)) || soundproof(b.mon(user), b.mon(who), &ctx.mv) {
            let ability = b.mon(who).ability;
            immune(b, who, Some(id), Some(ability));
            touched = true;
        } else if !b.mon(who).has_vol("perishsong") {
            b.add_volatile(who, "perishsong", Volatile::Int(4));
            touched = true;
        }
    }
    if !touched {
        fail(b, user, Some(id), "already_perishsong");
        ctx.failed = true;
    }
}

/// It hit something, a Substitute too, and its user still stands.
fn landed(b: &Battle, ctx: &Ctx) -> bool {
    !(ctx.damage.is_empty() && ctx.sub_damage.is_empty()) && !b.mon(ctx.user).fainted()
}

/// Clangorous Soul, Belly Drum (051): HP for stages. It fails without HP to spare, or if none of them can rise.
fn pays_hp(b: &mut Battle, ctx: &mut Ctx) {
    let (user, id) = (ctx.user, ctx.mv.id);
    let Some(((n, d), boost)) = &ctx.fx.pays_hp else { return };
    let m = b.mon(user);
    let (cost, contrary) = (m.max_hp * n / d, m.ability == "contrary");
    let stuck = boost.iter().all(|(s, _)| if contrary { m.stages[*s] <= -6 } else { m.stages[*s] >= 6 });
    if m.hp <= cost || stuck {
        fail(b, user, Some(id), if b.mon(user).hp <= cost { "too_weak" } else { "stats_maxed" });
        ctx.failed = true;
        return;
    }
    b.take(user, cost, Some(id));
    for (stat, by) in boost {
        change_stat(b, user, *stat, *by, Some(user), Cause::Own);
    }
}

/// After You: the target moves next. Quash: last. Either fails if it has moved, or in a single battle (051).
fn moves_next(b: &mut Battle, ctx: &mut Ctx) {
    let t = ctx.current;
    if !b.doubles || !yet_to_move(b, t) {
        fail(b, ctx.user, Some(ctx.mv.id), "target_already_moved");
        ctx.failed = true;
        return;
    }
    b.arena.quashed.retain(|w| *w != t);
    if ctx.fx.moves_next {
        b.arena.after_you = Some(t);
    } else {
        b.arena.quashed.push(t);
        if b.arena.after_you == Some(t) {
            b.arena.after_you = None;
        }
    }
    b.log_mon("order", t, [("move", V::S(ctx.mv.id))]);
}

/// Abilities Doodle, Role Play and Entrainment can't give, and abilities nothing can replace or hold down.
pub const NOT_GIVEN: [&str; 36] = [
    "noability",
    "asoneglastrier", "asonespectrier", "battlebond", "comatose", "commander", "disguise", "embodyaspectcornerstone",
    "embodyaspecthearthflame", "embodyaspectteal", "embodyaspectwellspring", "flowergift", "forecast", "hungerswitch", "iceface",
    "illusion", "imposter", "multitype", "neutralizinggas", "poisonpuppeteer", "powerconstruct", "powerofalchemy",
    "protosynthesis", "quarkdrive", "receiver", "rkssystem", "schooling", "shieldsdown", "stancechange", "teraformzero",
    "terashell", "terashift", "trace", "wonderguard", "zenmode", "zerotohero",
];
pub const NOT_REPLACED: [&str; 17] = [
    "noability",
    "asoneglastrier", "asonespectrier", "battlebond", "comatose", "disguise", "gulpmissile", "iceface", "multitype",
    "powerconstruct", "rkssystem", "schooling", "shieldsdown", "stancechange", "terashift", "zenmode", "zerotohero",
];

/// Doodle (051): the user and its ally take the target's ability, which starts.
fn doodle(b: &mut Battle, ctx: &mut Ctx) {
    let ability = b.mon(ctx.current).ability;
    let mut done = false;
    if !NOT_GIVEN.contains(&ability) {
        for (_, who) in b.alive_active(ctx.user.0) {
            let has = b.mon(who).ability;
            if has != ability && !NOT_REPLACED.contains(&has) {
                b.mon_mut(who).borrow_ability(ability);
                let from = V::S(b.mon(ctx.current).id);
                b.log_mon("ability", who, [("ability", V::S(ability)), ("copied_from", from), ("move", V::S(ctx.mv.id))]);
                on_switch_in(b, who);
                done = true;
            }
        }
    }
    if !done {
        fail(b, ctx.user, Some(ctx.mv.id), "cannot_copy");
        ctx.failed = true;
    }
}

/// Revival Blessing (051): one of the user's party that fainted is back with half its HP and no status. If its place on
/// the field is still its own it stands there again at once, with no move this turn; an empty place is filled at the
/// end of the turn.
fn revive(b: &mut Battle, ctx: &mut Ctx) {
    let side = ctx.user.0;
    let down: Vec<usize> = (0..b.sides[side].team.len()).filter(|i| b.mon((side, *i)).fainted()).collect();
    let Some(to) = ctx.pivot_to.filter(|i| down.contains(i)).or(down.first().copied()) else { return };
    let (who, by) = ((side, to), V::S(b.mon(ctx.user).id));
    let m = b.mon_mut(who);
    crate::forms::leave(m);
    m.clear_on_switch();
    m.status = None;
    m.status_turns = 0;
    m.hp = (m.max_hp / 2).max(1);
    let hp = format!("{}/{}", m.hp, m.max_hp);
    b.log_mon("revive", who, [("by", by), ("hp", V::Owned(hp))]);
    b.arena.choices.retain(|(w, _)| *w != who);
    let s = &mut b.sides[side];
    for slot in 0..s.active.len() {
        if s.active[slot].is_none() {
            s.active[slot] = Some(usize::from(s.order[slot])); // the one that fell there last
        }
    }
    if let Some(slot) = s.active.iter().position(|a| *a == Some(to)) {
        game::come_in(b, side, slot, to, Some(ctx.mv.id), None);
    }
}

const NO_SWAP: [&str; 30] = [
    "noability",
    "battlebond", "commander", "illusion", "multitype", "neutralizinggas", "powerconstruct", "protosynthesis",
    "quarkdrive", "schooling", "shieldsdown", "stancechange", "wonderguard", "zenmode", "zerotohero", "disguise",
    "iceface", "comatose", "rkssystem", "hungerswitch", "asoneglastrier", "asonespectrier", "poisonpuppeteer",
    "terashift", "terashell", "teraformzero", "embodyaspectcornerstone", "embodyaspecthearthflame",
    "embodyaspectteal", "embodyaspectwellspring",
];

/// Skill Swap: the user and the target trade abilities; the target's new one starts, then the user's. It fails if
/// either can't be traded.
fn skill_swap(b: &mut Battle, ctx: &mut Ctx) {
    let (user, t, id) = (ctx.user, ctx.current, ctx.mv.id);
    let (mine, theirs) = (b.mon(user).ability, b.mon(t).ability);
    if b.mon(t).fainted() || b.mon(user).fainted() || NO_SWAP.contains(&mine) || NO_SWAP.contains(&theirs) {
        fail(b, user, Some(id), "cannot_swap");
        ctx.failed = true;
        return;
    }
    b.mon_mut(user).borrow_ability(theirs);
    b.mon_mut(t).borrow_ability(mine);
    let target = V::S(b.mon(t).id);
    b.log_mon("skillswap", user, [("target", target), ("gave", V::S(mine)), ("got", V::S(theirs))]);
    on_switch_in(b, t);
    on_switch_in(b, user);
}
