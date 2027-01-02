//! One move, as fixed stages (engine/pipeline/), the charge turn, and the moves that change who is on the field.

use crate::calc::{self, berry_halves, breaks, effectiveness, move_effectiveness, Hit, Used};
use crate::data::{Effects, Fixed, Id, ATK, SPA, SPE};
use crate::effects;
use crate::few::Few;
use crate::forms;
use crate::game;
use crate::rules::*;
use crate::state::{Battle, Mon, Volatile, Who, V};
use crate::turns;

pub struct Ctx {
    pub user: Who,
    pub mv: Used,
    pub fx: &'static Effects,
    /// Sheer Force trades the move's extra effects for power
    pub no_secondary: bool,
    pub chosen: Option<(usize, usize)>,
    pub pivot_to: Option<usize>,
    pub pranked: bool,
    pub bounced: bool,
    pub failed: bool,
    pub targets: Few<Who>,
    /// damage dealt to each target, by its name as Python keys it: two of one species on a side share an entry
    pub damage: Vec<(Id, i64)>,
    pub sub_damage: Vec<(Id, i64)>,
    pub shed_hp: i64,
    /// targets lost at the immunity and accuracy stages (034)
    pub lost: usize,
    pub stopped: bool,
    pub current: Who,
    /// Dragon Darts aimed at both foes, one hit each (037)
    pub smart: bool,
    /// aimed at two or more: the cut stays if one is then protected, immune or missed (042)
    pub spread: bool,
    /// this hit went into a Disguise (042)
    pub absorbed: bool,
    /// Beat Up: the party members that hit, in team order (037)
    pub hitters: Vec<Who>,
    /// it got as far as being used: its PP is spent (053)
    pub used: bool,
    /// the item Fling is throwing (053)
    pub flung: Option<Id>,
    /// nobody aimed it: Sleep Talk, Copycat or Instruct has it used (053)
    pub blind: bool,
    /// the last move used before this one, for Copycat
    pub before: Option<Id>,
    /// the move this one used
    pub called: Option<Box<Ctx>>,
    /// it hit someone or their Substitute, whatever it did
    pub landed: bool,
}

fn put(list: &mut Vec<(Id, i64)>, who: Id, value: i64) {
    match list.iter_mut().find(|(w, _)| *w == who) {
        Some(slot) => slot.1 = value,
        None => list.push((who, value)),
    }
}

fn lookup(list: &[(Id, i64)], who: Id) -> i64 {
    list.iter().find(|(w, _)| *w == who).map_or(0, |(_, v)| *v)
}

/// The extra effects Sheer Force trades for power.
const SHEER_KEYS: [&str; 4] = ["secondary", "lays", "shackles", "cures_burn"];

impl Ctx {
    fn new(user: Who, mv: Used, fx: &'static Effects) -> Ctx {
        Ctx {
            user,
            mv,
            fx,
            no_secondary: false,
            chosen: None,
            pivot_to: None,
            pranked: false,
            bounced: false,
            failed: false,
            targets: Few::new(),
            damage: Vec::new(),
            sub_damage: Vec::new(),
            shed_hp: 0,
            lost: 0,
            stopped: false,
            current: user,
            smart: false,
            spread: false,
            absorbed: false,
            hitters: Vec::new(),
            used: false,
            flung: None,
            blind: false,
            before: None,
            called: None,
            landed: false,
        }
    }
    /// The effects entry's keys, in order. They borrow the data, not this context, so handlers can change it.
    pub fn effect_keys(&self) -> impl Iterator<Item = Id> {
        let (keys, skip): (&'static [Id], bool) = (&self.fx.keys, self.no_secondary);
        keys.iter().copied().filter(move |k| !(skip && SHEER_KEYS.contains(k)))
    }
    pub fn secondary_flinches(&self) -> bool {
        !self.no_secondary
            && self.fx.secondary.as_ref().is_some_and(|all| all.iter().any(|s| s.volatile == Some("flinch")))
    }
    /// Damage dealt to targets and to their Substitutes: what recoil, drain, Shell Bell and Life Orb go by.
    pub fn dealt_total(&self) -> i64 {
        self.damage.iter().chain(&self.sub_damage).map(|(_, d)| d).sum()
    }
    /// Damage dealt to one target, its Substitute apart.
    pub fn dealt(&self, who: Id) -> i64 {
        lookup(&self.damage, who)
    }
    pub fn stop(&mut self) {
        self.stopped = true;
        self.targets = Few::new();
    }
}

fn log_move_event(b: &mut Battle, kind: Id, who: Who, id: Id, rest: Vec<(Id, V)>) {
    if b.record {
        let mut data = vec![("move", V::S(id))];
        data.extend(rest);
        b.log_mon(kind, who, data);
    }
}

type Stage = fn(&mut Battle, &mut Ctx);

const COMMANDING: usize = 2;
const IMMUNITY: usize = 10;
const ACCURACY: usize = 11;
const STAGES: [Stage; 13] =
    [stage_targets, turns::lay, stage_commanding, stage_condition, stage_protect, turns::rouse, stage_terrain, stage_screens, stage_bounce, stage_absorb, stage_immunity,
     stage_accuracy, stage_substitute];

fn run_bounced(b: &mut Battle, holder: Who, id: Id, victim: Who) {
    let m = checked(id);
    let mut ctx = Ctx::new(holder, Used::plain(id, m), &m.effects);
    ctx.bounced = true;
    ctx.targets = std::iter::once(victim).collect();
    log_move_event(b, "move", holder, id, vec![("bounced", V::B(true))]);
    for stage in &STAGES[COMMANDING..] {
        stage(b, &mut ctx);
        if ctx.stopped || ctx.targets.is_empty() {
            return;
        }
    }
    hit_run(b, &mut ctx);
}

/// Use the move; then note whether it failed, as Stomping Tantrum reads it the next turn (034, decision 058): a failure
/// logged during it, or every target lost at the immunity or accuracy stage, and no damage dealt.
/// `blind`: nobody aimed it now (Instruct). Returns the move that this one used, if it is one that does (053).
pub fn run_move(b: &mut Battle, user: Who, id: Id, chosen: Option<(usize, usize)>, pivot_to: Option<usize>, blind: bool) -> Option<Id> {
    let before = b.fails;
    let mut ctx = use_move(b, user, id, chosen, pivot_to, blind, None);
    if ctx.used {
        b.mon_mut(user).facts.focus = None;
    }
    spent(b, &mut ctx);
    turns::after(b, &ctx);
    let mut called = None;
    if let Some(other) = ctx.called.take() {
        ctx = *other;
        called = Some(ctx.mv.id);
        spent(b, &mut ctx);
        turns::after(b, &ctx);
    }
    if b.mon(user).fainted() {
        b.mon_mut(user).pop_vol("helpinghand");
    }
    b.mon_mut(user).move_failed = ctx.dealt_total() == 0 && (b.fails > before || (ctx.lost > 0 && ctx.targets.is_empty()));
    called
}

/// Future Sight comes down (053): its user as it is now, on the field or not. Protect is no help.
pub fn land_late(b: &mut Battle, user: Who, target: Who, id: Id) {
    b.mon_mut(target).pop_vol("endure");
    let mut ctx = Ctx::new(user, move_used(b, user, id), &checked(id).effects);
    ctx.targets = std::iter::once(target).collect();
    for stage in [stage_commanding, stage_immunity, stage_accuracy] {
        stage(b, &mut ctx);
        if ctx.targets.is_empty() {
            return;
        }
    }
    hit_run(b, &mut ctx);
    berserk(b, &ctx);
    if b.on_field(user) && b.mon(user).using() == Some("lifeorb") {
        effects::life_orb(b, &ctx);
    }
}

/// What a move uses up whether it lands or not (053): the item thrown, the stockpile spat, the charge behind an Electric move.
fn spent(b: &mut Battle, ctx: &mut Ctx) {
    let user = ctx.user;
    if b.mon(user).fainted() {
        return;
    }
    crate::held::throw(b, ctx);
    if ctx.used && ctx.fx.power == Some("spit_up") {
        crate::conditions::release(b, user);
    }
    if ctx.mv.type_is("Electric") && ctx.mv.id != "charge" && !b.mon(user).has_vol("charging") {
        b.mon_mut(user).pop_vol("charge");
    }
}

/// The move had a target and did nothing to it (missed, protected, immune): what that costs its user (051). High Jump
/// Kick: half its max HP. Steel Beam pays its half hit or miss.
fn fell_short(b: &mut Battle, ctx: &Ctx) {
    let m = b.mon(ctx.user);
    if m.fainted() || m.ability == "magicguard" {
        return;
    }
    let max = m.max_hp;
    if ctx.fx.keys.contains(&"crash") {
        b.take(ctx.user, (max / 2).max(1), Some("crash"));
    } else if ctx.fx.keys.contains(&"half_recoil") {
        b.take(ctx.user, (max + 1) / 2, Some(ctx.mv.id));
    }
}

/// What this move needs and doesn't have, as a fail reason (051).
fn unmet(b: &Battle, ctx: &Ctx) -> Option<Id> {
    let needs = |key: &str| ctx.fx.keys.contains(&key);
    let user = b.mon(ctx.user);
    if ctx.fx.spends_type.is_some_and(|t| !user.types.contains(&t)) {
        return Some("no_type_left");
    }
    if needs("needs_item") && b.mon(ctx.targets[0]).item.is_none() {
        return Some("target_has_no_item");
    }
    if needs("needs_terrain") && terrain(b).is_none() {
        return Some("no_terrain");
    }
    if needs("revive") && !b.sides[ctx.user.0].team.iter().any(Mon::fainted) {
        return Some("nobody_has_fainted");
    }
    if ctx.fx.sleep_use && user.status != Some("slp") {
        return Some("not_asleep"); // Sleep Talk, Snore (053)
    }
    if needs("needs_berry") && !user.has_vol("ateberry") {
        return Some("no_berry_eaten"); // 053
    }
    if needs("last_resort") && !others_used(user) {
        return Some("other_moves_first");
    }
    if needs("no_retreat") && user.has_vol("noretreat") {
        return Some("already_noretreat");
    }
    if needs("crit_up") && CRIT_UP.iter().any(|v| b.mon(ctx.targets[0]).has_vol(v)) {
        return Some("already_focusenergy");
    }
    if ctx.fx.power == Some("fling") && crate::held::fling_power(user) == 0 {
        return Some("nothing_to_throw"); // 053, step 2
    }
    if (ctx.fx.power == Some("spit_up") || needs("swallow")) && crate::conditions::stockpiled(user) == 0 {
        return Some("nothing_stockpiled");
    }
    if needs("stuff_cheeks") && !crate::held::has_berry(user) {
        return Some("no_berry");
    }
    if needs("magnet_rise") && (user.has_vol("smackdown") || user.has_vol("ingrain")) {
        return Some("held_down");
    }
    if needs("lock_on") && user.has_vol("lockon") {
        return Some("already_lockon");
    }
    if needs("pollen_puff") && user.has_vol("healblock") && ctx.targets[0].0 == ctx.user.0 {
        return Some("heal_block");
    }
    if needs("destiny_bond") && user.has_vol("destinybond") {
        return Some("already_destinybond");
    }
    (needs("aura_wheel") && forms::hunger(user.species).is_none()).then_some("only_morpeko_can")
}

/// Round: the next Pokemon waiting to use Round, on either side, uses it at once and twice as hard (053).
fn sing_along(b: &mut Battle) {
    let chose = |w: &Who| b.arena.choices.iter().any(|(who, mv)| who == w && *mv == "round");
    if let Some(waiting) = b.arena.queue.iter().copied().find(chose) {
        b.arena.after_you = Some(waiting);
        b.arena.round = Some(waiting);
        b.log_mon("order", waiting, [("move", V::S("round"))]);
    }
}

/// `caller`: the Sleep Talk or Copycat that uses this move. It takes no PP, nothing stops its user any more, and it goes by its
/// caller's priority and Prankster (053).
fn use_move(b: &mut Battle, user: Who, id: Id, chosen: Option<(usize, usize)>, pivot_to: Option<usize>, blind: bool, caller: Option<&Ctx>) -> Ctx {
    let m = checked(id);
    let no_secondary = b.mon(user).ability == "sheerforce"
        && m.effects.keys.iter().any(|k| SHEER_KEYS.contains(k));
    b.remove_volatile(user, "glaiverush"); // it lasts until its user's next move, even one it can't make (051)
    if id != "destinybond" {
        b.mon_mut(user).pop_vol("destinybond"); // so does this, except that using it again fails (053)
    }
    let mut mv = move_used(b, user, id);
    if no_secondary {
        mv.sheer = true;
    }
    if let Some(by) = caller {
        mv.priority = by.mv.priority;
    }
    let mut ctx = Ctx::new(user, mv, &m.effects);
    ctx.blind = blind || caller.is_some();
    ctx.no_secondary = no_secondary;
    ctx.chosen = chosen;
    ctx.pivot_to = pivot_to;
    ctx.pranked = caller.map_or(b.mon(user).ability == "prankster" && ctx.mv.is_status(), |by| by.pranked);
    let locked = if caller.is_some() { None } else { locked_move(b.mon(user)) };
    let releasing = locked.is_some_and(|(held, _)| held == id);
    if caller.is_some() {
        if fails_not_first_turn(b.mon(user), id) {
            fail(b, user, Some(id), "first_turn_only");
            return ctx;
        }
    } else if !can_move(b, &mut ctx) {
        if locked.is_some() {
            b.remove_volatile(user, "charging");
        }
        return ctx;
    }
    ctx.used = true;
    forms::take_stance(b, user, &ctx.mv); // Aegislash (042)
    if let Some(by) = caller {
        b.log_mon("move", user, [("move", V::S(id)), ("called", V::S(by.mv.id))]);
    } else {
        b.log_mon("move", user, [("move", V::S(id))]);
        b.mon_mut(user).last_move = Some(id);
    }
    ctx.before = b.arena.last_used;
    turns::note(b, &ctx, caller.is_some());
    if b.mon(user).ability == "protean" && !b.mon(user).has_vol("protean") && ctx.fx.calls.is_none() && !ctx.fx.future_sight {
        if let Some(kind) = ctx.mv.kind {
            let old = b.mon(user).types.clone();
            b.mon_mut(user).set_vol("protean", Volatile::Types(old));
            b.mon_mut(user).types = vec![kind];
            b.mon_mut(user).pop_vol("addedtype");
            let name = crate::data::data().type_name(kind).to_lowercase();
            b.log_mon("ability", user, [("ability", V::S("protean")), ("types", V::Owned(name))]);
        }
    }
    if b.mon(user).using().is_some_and(|i| CHOICE_ITEMS.contains(&i)) && !b.mon(user).has_vol("choicelock")
        && caller.is_none() && id != "struggle"
    {
        b.add_volatile(user, "choicelock", Volatile::Name(id));
    }
    if ctx.blind {
        at_random(b, &mut ctx);
    }
    if releasing {
        b.remove_volatile(user, "charging");
    } else {
        if let Some(i) = b.mon(user).moves.iter().position(|x| *x == id).filter(|_| caller.is_none()) {
            let left = (b.mon(user).pp[i] - 1).max(0);
            b.mon_mut(user).pp[i] = left;
            if b.mon(user).moves.contains(&"lastresort") {
                let used = b.mon(user).vol("used").map_or(0, Volatile::int);
                b.mon_mut(user).set_vol("used", Volatile::Int(used | 1 << i)); // 053
            }
        }
        if ctx.fx.charge.is_some() && charge_turn(b, &mut ctx) {
            return ctx;
        }
    }
    if ctx.fx.faints_always {
        // before it has a target, so a miss or Protect saves nobody (051)
        if damped(b, user) {
            fail(b, user, Some(id), "damp");
            return ctx;
        }
        let helped = b.mon(user).vol("helpinghand").map(Volatile::int);
        b.faint(user);
        if let Some(n) = helped {
            b.mon_mut(user).set_vol("helpinghand", Volatile::Int(n)); // an ally's Helping Hand still counts for this move
        }
    }
    for (k, stage) in STAGES.iter().enumerate() {
        let had = ctx.targets.len();
        stage(b, &mut ctx);
        if k == COMMANDING || k == IMMUNITY || k == ACCURACY {
            ctx.lost += had - ctx.targets.len();
        }
        if ctx.smart && ctx.targets.len() < 2 {
            ctx.smart = false; // Dragon Darts: one target lost, both hits go to the other
        }
        if ctx.stopped || ctx.targets.is_empty() {
            if k > 0 {
                fell_short(b, &ctx);
            }
            return ctx;
        }
    }
    if ctx.fx.calls.is_some() {
        // Sleep Talk, Copycat: the whole of it is another move (053)
        match turns::picked(b, &ctx) {
            Some(other) => ctx.called = Some(Box::new(use_move(b, user, other, None, None, true, Some(&ctx)))),
            None => fail(b, user, Some(id), "nothing_to_use"),
        }
        return ctx;
    }
    hit_run(b, &mut ctx);
    berserk(b, &ctx);
    effects::on_after_all_hits(b, &mut ctx);
    if ctx.fx.force_switch {
        force_out(b, &ctx);
    }
    if !ctx.mv.is_status() && !ctx.mv.sheer {
        for t in ctx.targets {
            let m = b.mon(t);
            if t != ctx.user && m.using().is_some() && !m.fainted() && lookup(&ctx.damage, m.id) != 0 && b.on_field(t) {
                ctx.current = t;
                effects::on_after_hit_target(b, &mut ctx);
            }
        }
    }
    if emergency_exit_after_move(b, &ctx) {
        return ctx; // Emergency Exit calls off a pivot (037)
    }
    if ctx.fx.pivot.is_some() {
        pivot(b, &ctx);
    }
    ctx
}

/// Emergency Exit (037): `who` went from above half HP to half or less and can leave.
pub fn exits(b: &Battle, who: Who, hp_before: i64) -> bool {
    let m = b.mon(who);
    m.ability == "emergencyexit" && !m.fainted() && b.on_field(who) && !held(m)
        && m.hp * 2 <= m.max_hp && m.max_hp < hp_before * 2 && !switch_candidates(b, who.0).is_empty()
}

/// It switches out at once, for the first on the bench (the engine doesn't ask who).
pub fn emergency_exit(b: &mut Battle, who: Who) {
    b.log_mon("ability", who, [("ability", V::S("emergencyexit"))]);
    let to = switch_candidates(b, who.0)[0];
    if let Some(slot) = b.slot_of(who) {
        game::run_switch(b, who.0, slot, to, Some("emergencyexit"), None);
    }
}

/// After a move, its last target that Emergency Exit sends out goes. Not after a Sheer Force move with its effects
/// traded away. Returns true if one went, which calls off the user's pivot.
fn emergency_exit_after_move(b: &mut Battle, ctx: &Ctx) -> bool {
    if ctx.mv.sheer {
        return false;
    }
    let going = ctx.targets.into_iter().filter(|t| {
        let dealt = lookup(&ctx.damage, b.mon(*t).id);
        *t != ctx.user && dealt != 0 && exits(b, *t, b.mon(*t).hp + dealt)
    }).last();
    match going {
        Some(t) => {
            emergency_exit(b, t);
            true
        }
        None => false,
    }
}

/// The first turn of a two-turn move. Returns true if the move waits.
fn charge_turn(b: &mut Battle, ctx: &mut Ctx) -> bool {
    let (user, id) = (ctx.user, ctx.mv.id);
    let Some(entry) = &ctx.fx.charge else { return false };
    b.log_mon("prepare", user, [("move", V::S(id))]);
    for (stat, n) in &entry.boost {
        change_stat(b, user, *stat, *n, Some(user), Cause::Own);
    }
    if entry.skip.is_some() && weather_for(b, user) == entry.skip {
        return false;
    }
    b.add_volatile(user, "charging", Volatile::Charge { mv: id, target: ctx.chosen });
    true
}

/// Can the user act at all? Sleep and freeze, then flinch, then Disable, Taunt and confusion.
fn can_move(b: &mut Battle, ctx: &mut Ctx) -> bool {
    let (user, id) = (ctx.user, ctx.mv.id);
    let reason = status_before_move(b, user, &ctx.mv)
        .or_else(|| (b.mon(user).has_vol("flinch") && b.mon(user).facts.focus != Some("punch")).then_some("flinch"))
        .or_else(|| imprisoned(b, user, id).then_some("imprison"))
        .or_else(|| volatile_before_move(b, user, id, ctx.mv.is_status()))
        .or_else(|| fails_not_first_turn(b.mon(user), id).then_some("first_turn_only"))
        .or_else(|| {
            let m = b.mon(user); // 053
            (ctx.fx.focus == Some("punch") && m.facts.focus.is_some() && m.facts.struck).then_some("lost_focus")
        })
        .or_else(|| (locked_move(b.mon(user)).is_none() && out_of_pp(b.mon(user), id)).then_some("no_pp"));
    match reason {
        Some(why) => {
            fail(b, user, Some(id), why);
            ctx.stop();
            false
        }
        None => true,
    }
}

/// Nobody aimed this move (Outrage, or one that Sleep Talk, Copycat or Instruct uses): it goes at a foe at random (053).
fn at_random(b: &mut Battle, ctx: &mut Ctx) {
    if ctx.chosen.is_none() && ONE_TARGET.contains(&ctx.mv.target) {
        let side = 1 - ctx.user.0;
        let open = b.alive_active(side);
        if !open.is_empty() {
            let at = if open.len() == 1 { 0 } else { b.choose(open.len(), "random_target") };
            ctx.chosen = Some((side, open[at].0));
        }
    }
}

fn stage_targets(b: &mut Battle, ctx: &mut Ctx) {
    if ctx.mv.target == "randomNormal" {
        at_random(b, ctx);
    }
    let found = targets(b, ctx.user, ctx.chosen, &ctx.mv);
    if let (Some(cause), Some(original)) = (found.cause, found.drawn_from) {
        let (mon, was) = (found.mons[0], V::S(b.mon(original).id));
        b.log_mon("redirect", mon, [("was", was), ("move", V::S(ctx.mv.id)), ("cause", V::S(cause))]);
    }
    ctx.targets = found.mons;
    ctx.spread = SPREAD.contains(&ctx.mv.target) && ctx.targets.len() > 1;
    if ctx.fx.keys.contains(&"smart_target") && ctx.targets.len() == 1 {
        if let Some(partner) = smart_partner(b, ctx.user, ctx.targets[0]) {
            ctx.targets.push(partner); // Dragon Darts: one hit at each (037)
            ctx.smart = true;
        }
    }
    if ctx.targets.is_empty() {
        fail(b, ctx.user, Some(ctx.mv.id), if ctx.mv.target == "scripted" { "not_hit_this_turn" } else { "no_target" });
        ctx.stop();
    } else if ctx.fx.keys.contains(&"needs_priority") && !about_to_strike_first(b, ctx.targets[0]) {
        fail(b, ctx.user, Some(ctx.mv.id), "target_not_attacking");
        ctx.stop();
    } else if ctx.fx.needs_attack && !about_to_attack(b, ctx.targets[0]) {
        fail(b, ctx.user, Some(ctx.mv.id), "target_not_attacking");
        ctx.stop();
    }
}

/// A Tatsugiri inside its Dondozo (036): every move aimed at it misses, spread moves and an ally's included.
fn stage_commanding(b: &mut Battle, ctx: &mut Ctx) {
    let mut kept = Few::new();
    for t in ctx.targets {
        if let Some(why) = out_of_reach(ctx.user, Some(ctx.mv.id), b, t, ctx.mv.reaches) {
            log_move_event(b, "missed", t, ctx.mv.id, vec![("reason", V::S(why))]);
        } else {
            kept.push(t);
        }
    }
    ctx.targets = kept;
}

/// Sucker Punch: is `target` still to use a damaging move this turn (as Encore or a Choice lock has it)?
fn about_to_attack(b: &Battle, target: Who) -> bool {
    let mon = b.mon(target);
    let Some((_, chosen)) = b.arena.choices.iter().find(|(who, _)| *who == target) else { return false };
    !b.arena.moved.contains(&mon.id) && !checked(forced_move(mon, chosen)).is_status()
}

/// Upper Hand (042): is `target` still to use, this turn, an attack whose priority is above 0 now?
fn about_to_strike_first(b: &Battle, target: Who) -> bool {
    let Some((_, chosen)) = b.arena.choices.iter().find(|(who, _)| *who == target) else { return false };
    about_to_attack(b, target) && game::move_priority(b, target, forced_move(b.mon(target), chosen)) > 0
}

/// What a Spiky Shield, Baneful Bunker or King's Shield does to a contact attacker.
fn contact_effect(b: &mut Battle, ctx: &Ctx, shield: &str, target: Who) {
    let user = ctx.user;
    if !ctx.mv.flag("contact") || b.mon(user).fainted() {
        return;
    }
    match shield {
        "spikyshield" => {
            let amount = (b.mon(user).max_hp / 8).max(1);
            b.take(user, amount, Some("spikyshield"));
        }
        "banefulbunker" => {
            try_set_status(b, user, "psn", Some(target), Some(ctx.mv.id), false);
        }
        "kingsshield" => {
            change_stat(b, user, ATK, -1, Some(target), Cause::Foe);
        }
        _ => {}
    }
}

/// A move that fails unless the turn is going a certain way: Helping Hand, once its ally has moved.
fn stage_condition(b: &mut Battle, ctx: &mut Ctx) {
    if ctx.fx.helping_hand && ctx.targets.into_iter().any(|t| b.arena.moved.contains(&b.mon(t).id)) {
        fail(b, ctx.user, Some(ctx.mv.id), "ally_already_moved");
        ctx.stop();
        return;
    }
    if ctx.fx.power == Some("round") {
        sing_along(b);
    }
    if ctx.mv.side_arm {
        // Shell Side Arm: settled here, before any hit (053)
        if side_arm(b.mon(ctx.user), b.mon(ctx.targets[0])).unwrap_or_else(|| b.chance(50.0, "shellsidearm")) {
            (ctx.mv.category, ctx.mv.touches) = ("Physical", true);
        }
        ctx.mv.side_arm = false;
    }
    if let Some(reason) = unmet(b, ctx) {
        if reason == "already_destinybond" {
            b.mon_mut(ctx.user).pop_vol("destinybond"); // the old one goes all the same
        }
        fail(b, ctx.user, Some(ctx.mv.id), reason);
        ctx.stop();
    } else if ctx.fx.power == Some("fling") {
        ctx.flung = b.mon(ctx.user).item; // gone whether it lands or not (053)
    }
}

fn stage_protect(b: &mut Battle, ctx: &mut Ctx) {
    let id = ctx.mv.id;
    if ctx.fx.breaks_protect {
        // Feint: the shield and both guards come down
        for t in ctx.targets {
            if t.0 != ctx.user.0 {
                for guard in ["wideguard", "quickguard"] {
                    side_guard_ends(b, t.0, guard, "broken");
                }
            }
            if b.mon(t).has_vol("protect") {
                b.remove_volatile(t, "protect");
            }
        }
        return;
    }
    let natural = ctx.mv.priority;
    let spread = SPREAD.contains(&ctx.mv.target);
    let mut kept = Few::new();
    for t in ctx.targets {
        if t == ctx.user {
            kept.push(t);
        } else if b.sides[t.0].condition("wideguard") != 0 && spread {
            log_move_event(b, "protected", t, id, vec![("by", V::S("wideguard"))]);
        } else if b.sides[t.0].condition("quickguard") != 0 && natural > 0 {
            log_move_event(b, "protected", t, id, vec![("by", V::S("quickguard"))]);
        } else {
            kept.push(t);
        }
    }
    ctx.targets = kept;
    if !ctx.mv.flag("protect") {
        return;
    }
    let ability = b.mon(ctx.user).ability;
    if (ability == "unseenfist" || ability == "piercingdrill") && ctx.mv.flag("contact") {
        return;
    }
    let mut kept = Few::new();
    for t in ctx.targets {
        let shield = match b.mon(t).vol("protect") {
            Some(Volatile::Name(kind)) => Some(*kind),
            _ => None,
        };
        match shield {
            Some(kind) if t != ctx.user && !(kind == "kingsshield" && ctx.mv.is_status()) => {
                log_move_event(b, "protected", t, id, vec![("by", V::S(kind))]);
                contact_effect(b, ctx, kind, t);
            }
            _ => kept.push(t),
        }
    }
    ctx.targets = kept;
}

fn stage_terrain(b: &mut Battle, ctx: &mut Ctx) {
    let mut kept = Few::new();
    for t in ctx.targets {
        if let Some(reason) = priority_block(b, ctx.user, t, ctx.mv.priority, ctx.pranked) {
            log_move_event(b, "blocked", t, ctx.mv.id, vec![("reason", V::S(reason))]);
        } else {
            kept.push(t);
        }
    }
    ctx.targets = kept;
}

fn stage_screens(b: &mut Battle, ctx: &mut Ctx) {
    if !ctx.fx.break_screens {
        return;
    }
    for side in 0..2 {
        let hit = ctx.targets.iter().any(|t| {
            t.0 == side && side != ctx.user.0
                && !ctx.mv.kind.is_some_and(|k| effectiveness(k, &b.mon(*t).types, &[]) == 0.0)
        });
        if hit {
            for name in SCREENS {
                remove_condition(b, side, name, ctx.mv.id);
            }
        }
    }
}

fn stage_bounce(b: &mut Battle, ctx: &mut Ctx) {
    if ctx.bounced || !ctx.mv.is_status() || !ctx.mv.flag("reflectable") {
        return;
    }
    if ctx.mv.target == "foeSide" {
        // a hazard: the first foe with Magic Bounce lays it on our side (038)
        let user = ctx.user;
        let holder = b.alive_active(1 - user.0).into_iter().map(|(_, w)| w)
            .find(|f| b.mon(*f).ability == "magicbounce" && !breaks(b.mon(user), b.mon(*f)));
        if let Some(holder) = holder {
            ctx.targets = Few::new();
            let to = V::S(b.mon(user).id);
            log_move_event(b, "bounce", holder, ctx.mv.id, vec![("to", to)]);
            run_bounced(b, holder, ctx.mv.id, user);
        }
        return;
    }
    let (mut kept, mut bounced) = (Few::new(), Few::new());
    for t in ctx.targets {
        if t != ctx.user && b.mon(t).ability == "magicbounce" && !breaks(b.mon(ctx.user), b.mon(t)) {
            bounced.push(t);
        } else {
            kept.push(t);
        }
    }
    ctx.targets = kept;
    for holder in bounced {
        let to = V::S(b.mon(ctx.user).id);
        log_move_event(b, "bounce", holder, ctx.mv.id, vec![("to", to)]);
        run_bounced(b, holder, ctx.mv.id, ctx.user);
    }
}

fn stage_absorb(b: &mut Battle, ctx: &mut Ctx) {
    let mut kept = Few::new();
    for t in ctx.targets {
        match absorbed_by(b.mon(ctx.user), &ctx.mv, b.mon(t)) {
            Some(effect) => {
                let ability = b.mon(t).ability;
                immune(b, t, Some(ctx.mv.id), Some(ability));
                match effect {
                    Absorb::Boost(stat) => {
                        change_stat(b, t, stat, 1, Some(t), Cause::Own);
                    }
                    Absorb::Heal(part) => {
                        let amount = (b.mon(t).max_hp / part).max(1);
                        b.heal(t, amount, Some(ability));
                    }
                    Absorb::Volatile(name) => b.mon_mut(t).set_vol(name, Volatile::True),
                }
            }
            None => kept.push(t),
        }
    }
    ctx.targets = kept;
}

fn stage_immunity(b: &mut Battle, ctx: &mut Ctx) {
    if ctx.pranked {
        let mut kept = Few::new();
        for t in ctx.targets {
            if t.0 != ctx.user.0 && b.mon(t).has_type("dark") {
                immune(b, t, Some(ctx.mv.id), Some("prankster"));
            } else {
                kept.push(t);
            }
        }
        ctx.targets = kept;
    }
    let mut kept = Few::new();
    for t in ctx.targets {
        match immunity(b.mon(ctx.user), &ctx.mv, b.mon(t), ctx.fx.type_immunity, ctx.user.0 == t.0) {
            Some(why) => {
                let ability = matches!(why, "goodasgold" | "soundproof" | "overcoat" | "bulletproof" | "telepathy" | "sturdy").then(|| b.mon(t).ability);
                immune(b, t, Some(ctx.mv.id), ability);
            }
            None => kept.push(t),
        }
    }
    ctx.targets = kept;
}

/// The move's accuracy after stages and the chained modifiers.
pub fn final_accuracy(u: &Mon, t: &Mon, base: i64, weather: Option<Id>, target_moved: bool, ignore_eva: bool) -> i64 {
    let eva = if ignore_eva || u.ability == "unaware" { 0 } else { t.stages[crate::data::EVA] };
    let accuracy = if t.ability == "unaware" && !breaks(u, t) { 0 } else { u.stages[crate::data::ACC] };
    let s = (accuracy - eva).clamp(-6, 6);
    let mult = if s >= 0 { (3 + s) as f64 / 3.0 } else { 3.0 / (3 - s) as f64 };
    let acc = (base as f64 * mult) as i64;
    let mut value = 4096;
    if t.has_vol("gravity") {
        value = calc::chain(value, 6840); // x5/3 (053)
    }
    let hides = match weather {
        Some("sand") => t.ability == "sandveil",
        Some("snow") => t.ability == "snowcloak",
        _ => false,
    };
    if hides && !breaks(u, t) {
        value = calc::chain(value, 3277);
    }
    if u.using() == Some("widelens") {
        value = calc::chain(value, 4505);
    }
    if u.using() == Some("zoomlens") && target_moved {
        value = calc::chain(value, 4915);
    }
    if t.using() == Some("brightpowder") {
        value = calc::chain(value, 3686);
    }
    if value != 4096 {
        calc::modify(acc, value)
    } else {
        acc
    }
}

/// The move's accuracy now: None never misses.
fn move_accuracy(b: &Battle, ctx: &Ctx) -> Option<i64> {
    if ctx.mv.fixed == Some(Fixed::Ohko) && ctx.mv.type_is("Ice") && !b.mon(ctx.user).has_type("ice") {
        return Some(20); // Sheer Cold (053)
    }
    let now = weather_for(b, ctx.user);
    match ctx.fx.weather_accuracy.iter().find(|(w, _)| Some(*w) == now) {
        Some((_, pct)) => *pct,
        None => ctx.mv.accuracy,
    }
}

/// One accuracy roll against `t`: the accuracy stage's, and each later hit's of a move that rolls per hit (034).
fn lands(b: &mut Battle, ctx: &Ctx, t: Who, acc: i64) -> bool {
    let sure = t == ctx.user || b.mon(ctx.user).ability == "noguard" || b.mon(t).ability == "noguard" || b.mon(t).has_vol("glaiverush")
        || took_aim(b.mon(ctx.user), b.mon(t));
    let flat = b.mon(t).has_vol("minimize") && ctx.mv.flag("minimize"); // 053
    sure || flat || {
        let label = if b.record { format!("accuracy:{}", ctx.mv.id) } else { String::new() };
        if ctx.mv.fixed == Some(Fixed::Ohko) {
            return b.chance(acc as f64, &label); // no stage, item or field counts for Fissure and the like (053)
        }
        let (u, tm) = (b.mon(ctx.user), b.mon(t));
        let pct = final_accuracy(u, tm, acc, weather(b), b.arena.moved.contains(&tm.id), ctx.mv.ignore_stages);
        b.chance(pct as f64, &label)
    }
}

fn stage_accuracy(b: &mut Battle, ctx: &mut Ctx) {
    let Some(acc) = move_accuracy(b, ctx) else { return };
    let mut kept = Few::new();
    for t in ctx.targets {
        let hits = lands(b, ctx, t, acc);
        if hits {
            kept.push(t);
        } else {
            log_move_event(b, "missed", t, ctx.mv.id, vec![]);
        }
    }
    ctx.targets = kept;
}

fn behind(b: &Battle, ctx: &Ctx, target: Who) -> bool {
    target != ctx.user
        && b.mon(target).has_vol("substitute")
        && !(ctx.mv.flag("bypasssub") || matches!(b.mon(ctx.user).ability, "infiltrator" | "stalwart"))
}

fn stage_substitute(b: &mut Battle, ctx: &mut Ctx) {
    if !ctx.mv.is_status() {
        return;
    }
    let mut kept = Few::new();
    for t in ctx.targets {
        if behind(b, ctx, t) {
            fail(b, t, Some(ctx.mv.id), "substitute");
        } else {
            kept.push(t);
        }
    }
    ctx.targets = kept;
}

fn hit_count(b: &mut Battle, ctx: &Ctx) -> i64 {
    if ctx.smart {
        return 1; // Dragon Darts at two foes: one each (037)
    }
    if ctx.fx.keys.contains(&"beat_up") {
        return ctx.hitters.len() as i64;
    }
    match ctx.mv.multihit {
        None => {
            let parental = b.mon(ctx.user).ability == "parentalbond"
                && ctx.mv.damaging()
                && !ctx.mv.flag("noparentalbond")
                && !ctx.mv.flag("charge")
                && !ctx.spread;
            if parental {
                2
            } else {
                1
            }
        }
        Some(Some(n)) => n,
        Some(None) => {
            if b.mon(ctx.user).ability == "skilllink" {
                return 5;
            }
            match b.randint(1, 100, "hit_count") {
                r if r <= 35 => 2,
                r if r <= 70 => 3,
                r if r <= 85 => 4,
                _ => 5,
            }
        }
    }
}

/// Each holds the crit stages it adds (053).
pub const CRIT_UP: [&str; 2] = ["focusenergy", "dragoncheer"];

fn crit_pct(b: &Battle, ctx: &Ctx) -> f64 {
    let stage = ctx.fx.crit_stage + i64::from(b.mon(ctx.user).using() == Some("scopelens"))
        + CRIT_UP.iter().map(|v| b.mon(ctx.user).vol(v).map_or(0, Volatile::int)).sum::<i64>();
    [100.0 / 24.0, 12.5, 50.0, 100.0][stage.clamp(0, 3) as usize]
}

/// Per target: per hit, the crit roll, the damage roll, the damage, then the on-hit handlers.
fn hit_run(b: &mut Battle, ctx: &mut Ctx) {
    let user = ctx.user;
    let id = ctx.mv.id;
    if ctx.fx.keys.contains(&"pollen_puff") && ctx.targets[0].0 == user.0 {
        ctx.mv.base_power = 0; // at an ally it heals (053)
    }
    let damaging = ctx.mv.damaging();
    let spread = ctx.spread;
    let beat_up = ctx.fx.keys.contains(&"beat_up");
    if beat_up {
        ctx.hitters = beat_up_hitters(b, user);
    }
    let mut bond = None;
    for target in ctx.targets {
        let bound = target.0 != user.0 && b.mon(target).has_vol("destinybond") && !ctx.fx.future_sight;
        let (mut total, mut dealt) = (0i64, 0i64);
        let count = hit_count(b, ctx);
        let parental = b.mon(user).ability == "parentalbond" && ctx.mv.multihit.is_none() && count == 2;
        let base = ctx.mv.base_power;
        let mut hits = 0i64;
        for n in 1..=count {
            if n > 1 && ctx.fx.multi_accuracy && b.mon(user).ability != "skilllink" {
                // Triple Axel, Population Bomb: each hit rolls, the first miss ends it
                if let Some(acc) = move_accuracy(b, ctx) {
                    if !lands(b, ctx, target, acc) {
                        break;
                    }
                }
            }
            if ctx.fx.rising_power {
                ctx.mv.base_power = base * n; // Triple Axel: 20, 40, 60
            }
            if beat_up {
                let hitter = ctx.hitters[(n - 1) as usize];
                ctx.mv.base_power = beat_up_power(b, hitter);
            }
            hits += 1;
            ctx.landed = true;
            log_move_event(b, "hit", target, id, vec![("n", V::I(n)), ("spread", V::B(spread))]);
            ctx.absorbed = damaging && forms::absorbs(b.mon(user), b.mon(target)) && !behind(b, ctx, target);
            if let Some(pct) = ctx.fx.all_out {
                // Fickle Beam (053)
                let out = b.chance(pct, "allout");
                ctx.mv.bp_mod = if out { 8192 } else { 4096 };
                if out {
                    b.log_mon("allout", user, [("move", V::S(id))]);
                }
            }
            if damaging {
                let mut dmg = if let Some(rule) = ctx.mv.fixed {
                    // Super Fang: no crit, no roll (037)
                    let hit = Hit { ignore: ignored_immunities(b.mon(user), &ctx.mv, b.mon(target)), ..Hit::default() };
                    let dmg = calc::damage(b.mon(user), b.mon(target), &ctx.mv, &hit);
                    if rule == Fixed::UserHp {
                        b.faint(user); // it gives the HP it had, whatever takes the hit (051)
                    }
                    dmg
                } else {
                let shell = matches!(b.mon(target).ability, "shellarmor" | "battlearmor")
                    && !breaks(b.mon(user), b.mon(target));
                let crit = !shell && {
                    let pct = crit_pct(b, ctx);
                    b.chance(pct, "crit")
                } && !ctx.absorbed;
                if crit {
                    log_move_event(b, "crit", target, id, vec![]);
                }
                let roll = b.randint(85, 100, "damage_roll");
                let ignore = ignored_immunities(b.mon(user), &ctx.mv, b.mon(target));
                let screens = if b.mon(user).ability == "infiltrator" { Few::new() } else { active_screens(b, target.0) };
                let hit = Hit {
                    crit,
                    roll,
                    spread,
                    ignore,
                    weather: weather_for(b, user),
                    terrain: terrain(b),
                    berry_ok: can_eat(b, target),
                    screens: &screens,
                    doubles: b.doubles,
                    hit_mod: if parental && n == 2 { 1024 } else { 4096 },
                    fairy_aura: b.all_active().iter().any(|w| b.mon(*w).ability == "fairyaura"),
                    friend_guard: b.alive_active(target.0).into_iter().any(|(_, w)| w != target && b.mon(w).ability == "friendguard"),
                    charged: b.alive_active(user.0).into_iter().any(|(_, w)| w != user && calc::CHARGED.contains(&b.mon(w).ability)),
                };
                let dmg = calc::damage(b.mon(user), b.mon(target), &against(b, user, target, b.mon(user), &ctx.mv), &hit);
                if dmg != 0 && !ctx.absorbed && can_eat(b, target) {
                    let eff = move_effectiveness(&ctx.mv, &b.mon(target).types, ignore);
                    if berry_halves(b.mon(target).using(), ctx.mv.kind, eff) {
                        consume(b, target, "weaken", Some(("move", V::S(id))));
                    }
                }
                dmg
                };
                if behind(b, ctx, target) {
                    let sub = match b.mon(target).vol("substitute") {
                        Some(Volatile::Substitute { hp }) => *hp,
                        _ => 0,
                    };
                    let taken = dmg.min(sub);
                    let left = sub - taken;
                    b.mon_mut(target).set_vol("substitute", Volatile::Substitute { hp: left });
                    let name = b.mon(target).id;
                    let so_far = lookup(&ctx.sub_damage, name);
                    put(&mut ctx.sub_damage, name, so_far + taken);
                    let broke = left <= 0;
                    log_move_event(b, "substitute", target, id,
                                   vec![("amount", V::I(taken)), ("left", V::I(left.max(0))), ("broke", V::B(broke))]);
                    if broke {
                        b.remove_volatile(target, "substitute");
                    }
                    ctx.current = target;
                    effects::own_boosts(b, ctx); // Flame Charge still speeds its user up (051)
                    continue;
                }
                if ctx.absorbed {
                    forms::bust(b, target); // the Disguise takes this hit whole (042)
                    dealt = 0;
                    struck(b, ctx, target, 0);
                } else {
                let m = b.mon(target);
                if m.ability == "sturdy" && m.hp == m.max_hp && dmg >= m.hp && !breaks(b.mon(user), m) {
                    dmg = m.hp - 1;
                    b.log_mon("ability", target, [("ability", V::S("sturdy"))]);
                }
                dmg = cap_damage(b, target, dmg);
                if b.mon(target).has_vol("endure") && dmg >= b.mon(target).hp {
                    dmg = b.mon(target).hp - 1;
                }
                let before = b.mon(target).hp;
                dealt = b.take(target, dmg, None);
                struck(b, ctx, target, dealt);
                if target != user && b.mon(target).facts.focus == Some("beak") && ctx.mv.flag("contact") {
                    try_set_status(b, user, "brn", Some(target), Some("beakblast"), false); // its beak is red-hot (053)
                }
                if b.mon(target).fainted() && b.mon(target).ability == "innardsout" && !b.mon(user).fainted() {
                    b.take(user, before, Some("innardsout"));
                }
                total += dealt;
                if b.mon(target).fainted() && dealt != 0 && b.mon(user).ability == "battlebond" && !b.mon(user).fainted()
                    && !b.mon(user).has_vol("bonded") && !b.mon(user).has_vol("transformed") && b.has_living(target.0)
                {
                    b.add_volatile(user, "bonded", Volatile::True);
                    for stat in [ATK, SPA, SPE] {
                        change_stat(b, user, stat, 1, Some(user), Cause::Own);
                    }
                }
                }
            }
            ctx.current = target;
            effects::on_hit(b, ctx);
            if damaging && (dealt != 0 || ctx.absorbed) {
                if (ctx.mv.type_is("Fire") || ctx.fx.thaws) && b.mon(target).status == Some("frz") && !b.mon(target).fainted() {
                    b.cure_status(target); // a damaging Fire hit thaws its target
                }
                effects::on_damaging_hit(b, ctx);
                if b.mon(user).ability == "poisontouch" && ctx.mv.flag("contact") && !b.mon(target).fainted()
                    && b.chance(30.0, "poisontouch")
                {
                    try_set_status(b, target, "psn", Some(user), Some(id), false);
                }
            }
            if b.mon(user).using().is_some() && !ctx.mv.sheer {
                effects::on_user_hit(b, ctx);
            }
            if ctx.absorbed && !b.mon(target).fainted() {
                let cost = forms::bust_cost(b.mon(target));
                b.take(target, cost, Some("disguise"));
            }
            if b.mon(target).fainted() {
                break;
            }
        }
        ctx.mv.base_power = base;
        put(&mut ctx.damage, b.mon(target).id, total);
        if damaging && hits > 0 && target != user {
            b.mon_mut(target).times_attacked += hits; // Rage Fist counts every hit, a Substitute's too (037)
        }
        if bound && bond.is_none() && b.mon(target).fainted() {
            bond = Some(target);
        }
    }
    if let Some(by) = bond.filter(|_| !b.mon(user).fainted()) {
        let by = V::S(b.mon(by).id);
        b.log_mon("bond", user, [("by", by)]); // Destiny Bond (053)
        b.faint(user);
    }
}

/// An attack got through to `target`: who did it, and if it was a foe, from which slot and how hard (053).
fn struck(b: &mut Battle, ctx: &Ctx, target: Who, dealt: i64) {
    let user = ctx.user;
    if target == user {
        return;
    }
    let hit = Some((user.0, b.slot_of(user).unwrap_or(0), dealt));
    let facts = &mut b.mon_mut(target).facts;
    facts.struck = true;
    if dealt != 0 {
        facts.by |= 1 << (8 * user.0 + user.1);
    }
    if user.0 != target.0 {
        facts.last = hit;
        if ctx.mv.category == "Physical" {
            facts.physical = hit;
        } else {
            facts.special = hit;
        }
    }
}

/// Beat Up: the user, then every other party member still standing with no status, in team order.
fn beat_up_hitters(b: &Battle, user: Who) -> Vec<Who> {
    (0..b.sides[user.0].team.len())
        .map(|i| (user.0, i))
        .filter(|w| *w == user || (!b.mon(*w).fainted() && b.mon(*w).status.is_none()))
        .collect()
}

/// One Beat Up hit: 5 + the hitter's base Attack / 10.
fn beat_up_power(b: &Battle, hitter: Who) -> i64 {
    5 + crate::data::data().species.get(b.mon(hitter).species).map_or(0, |s| s.stats[1]) / 10
}

/// Berserk: a target pushed from above half HP to half or less by this move gets +1 Sp. Atk.
fn berserk(b: &mut Battle, ctx: &Ctx) {
    for t in &ctx.targets {
        let m = b.mon(*t);
        let dealt = lookup(&ctx.damage, m.id);
        if m.ability == "berserk" && dealt != 0 && !m.fainted() && m.hp * 2 <= m.max_hp && m.max_hp < (m.hp + dealt) * 2 {
            change_stat(b, *t, SPA, 1, Some(*t), Cause::Own);
        }
    }
}

/// The user switches out after its move (U-turn and friends).
fn pivot(b: &mut Battle, ctx: &Ctx) {
    let user = ctx.user;
    let Some(slot) = b.slot_of(user) else { return };
    if b.mon(user).fainted() || ctx.failed || held(b.mon(user)) {
        return;
    }
    let bench = switch_candidates(b, user.0);
    if bench.is_empty() {
        return;
    }
    let to = ctx.pivot_to.filter(|i| bench.contains(i)).unwrap_or(bench[0]);
    let passing = match ctx.fx.pivot {
        Some("baton") => {
            let m = b.mon(user);
            let volatiles = m
                .volatiles
                .iter()
                .filter(|(n, _)| ["confusion", "leechseed", "substitute", "curse", "focusenergy", "dragoncheer", "octolock", "aquaring", "ingrain",
                                  "magnetrise", "charge", "gastroacid"].contains(n))
                .cloned()
                .collect();
            Some(game::Passing { stages: Some(m.stages), volatiles })
        }
        Some("shed") => Some(game::Passing {
            stages: None,
            volatiles: vec![("substitute", Volatile::Substitute { hp: ctx.shed_hp })],
        }),
        _ => None,
    };
    game::run_switch(b, user.0, slot, to, Some(ctx.mv.id), passing);
}

/// Dragon Tail, Circle Throw, Roar, Whirlwind: each surviving target is replaced by a random bench Pokemon.
fn force_out(b: &mut Battle, ctx: &Ctx) {
    for t in ctx.targets {
        if t == ctx.user || b.mon(t).fainted() || held(b.mon(t)) {
            continue;
        }
        let Some(slot) = b.slot_of(t) else { continue };
        let bench = switch_candidates(b, t.0);
        if !bench.is_empty() && b.mon(t).has_vol("ingrain") {
            log_move_event(b, "blocked", t, ctx.mv.id, vec![("reason", V::S("ingrain"))]); // rooted to the spot (053)
        } else if !bench.is_empty() {
            let to = bench[b.choose(bench.len(), "forceswitch")];
            game::run_switch(b, t.0, slot, to, Some(ctx.mv.id), None);
        }
    }
}
