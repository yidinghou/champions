# Decisions

Numbering continues the old codebase's decision log (001–029). Each entry says what was chosen, what was measured, and how to reproduce it.

## 030 · MCTS and rollouts offer Protect and every switch

*Retired by 067, with the joint search.*

**Choice.** The root options of `solver/rollout.py` and `solver/mcts.py` (`rollout.ROOT`) are the top 2 damaging moves, Protect, and every switch per slot: `dict(moves=2, status=0, switches=2, protect=1)`. Bring-4 doubles has at most 2 on the bench, so `switches=2` is every switch. The root table grows from 8×8 to 14×14 on teams without Protect and 23×23 on teams with it. `search.LIVE`, `FALLBACK` and `recommend.py` are unchanged (`protect=0` ranks Protect with the other status moves, as before). The old options stay available as `OLD_ROOT` for comparisons.

**Why.** The old root could not choose Protect at all, and offered only the best switch. A known-answer position (`tests/test_rollout.py::protect_or_lose`: Protect beats a burned 1 HP Extreme Speed user) is worth +1 with the new options and −1 with the old ones, in both rollouts and MCTS.

**Measured: does it win games?** Not shown. Each row is 10 games on Protect teams (every mon's last move is Protect), 2 s per move, one core, new options (`mcts`) against old (`mcts-old`), sides swapped on each team pair:

| Bot picks its move by | Playouts | New | Old |
|---|---|---|---|
| sampling its mix | random | 5 | 5 |
| sampling its mix | greedy | 6 | 4 |
| its top option | random | 5 | 5 |
| its top option, second seed | random | 5 | 5 |

The new bots chose Protect for 20–28% of their choices and switched 11–19% of the time; the old ones never Protected and switched 8–14%. So the options are used, but 10 games cannot separate a 5–5 from a real difference of a few points. These runs did not reproduce the loss that sampling a mix spread over 23 options might be expected to cause, and they do not show a gain either.

**Not done.** Longer runs (20+ games, 5 s per move, more seeds). If sampling the wide mix does turn out to cost games, the next step is to drop options with a tiny share of the mix in `solve_mcts` and renormalize.

**Reproduce.**

```
PYTHONPATH=src .venv/bin/python scripts/compare_solvers.py 1 --match 10 --bots mcts,mcts-old --budget 2 --protect
PYTHONPATH=src .venv/bin/python scripts/compare_solvers.py 1 --match 10 --bots mcts-greedy,mcts-greedy-old --budget 2 --protect
PYTHONPATH=src .venv/bin/python scripts/compare_solvers.py 1 --match 10 --bots mcts,mcts-old --budget 2 --protect --top
PYTHONPATH=src .venv/bin/python scripts/compare_solvers.py 8 2 --match 10 --bots mcts,mcts-old --budget 2 --protect --top
```

Add `--shard I/N` to split games over processes, and `--json FILE` to keep every game (winner, turns, and each bot's choices, Protects and switches).

## 031 · Charge moves: one forced release, Showdown's rules

Electro Shot, Meteor Beam, Solar Beam, Solar Blade and Sky Attack are modeled. The five that hide while they charge
(Dig, Fly, Dive, Bounce, Phantom Force) are a later batch and still read "move not modeled".

- **The release is the slot's only legal choice:** same move, same slot, no switch, no Mega. Validation refuses anything
  else rather than swapping it quietly (Showdown swaps a move choice and refuses a switch), so a wrong action mask or
  UI shows up at once. Encore keeps its quiet swap.
- **The charge** is the `charging` volatile, {move, target slot}, read by one decision (`locked_move`). No lock shared
  with Encore, no evaluator weight: the +1 Sp. Atk already counts and the search plays the release.
- **A new `prepare` event** carries the game's line, from one table.
- **Showdown's rulings** (cited line by line in `charge-moves-decisions.html`): PP is spent on the charge turn only; the
  weather that skips the wait is read when the move is used (Mega Sol counts as sun; Electro Shot still gets its boost);
  the boost stays if the release never lands; Solar Beam and Solar Blade are half power in rain, sand and snow; a user
  that can't move starts nothing, or loses a charge it holds; the charge turn can't be blocked or miss; the release hits
  whoever is in the slot, or retargets to a living foe by the engine's usual rule (Showdown picks at random); leaving
  the field clears the charge; a Choice Scarf locks on the charge turn; a charge move can be Encored; Sky Attack has a
  high crit ratio, a 30% flinch and target "any"; the charge turn reveals the move.
- **The explorer's charging chip** waits on a mock-up the owner picks.

**Fuzz** (`tests/test_charge_fuzz.py`): 150 seeded games among 10 sets; 4,464 turns, 3,193 charge turns, 1,610 charges
held, 1,497 releases, 1,103 Protect blocks, 469 sleep and 110 flinch failures, 0 broken rules. The engine doesn't yet
stop a move with no PP left, for any move, so a charge can start with none to spend.

## 032 · The explorer: a stateless server, seeded cases, two players

(031 is reserved for charge moves, `specs/006-charge-moves.md`.)

**Choice.** `champions explore` (`specs/002-explorer-core.md`) is how a person checks the engine and the solver.
- **The server holds no game state.** The page holds every state it has visited, as engine snapshots, and sends the
  one it asks about. So states form a tree that can be branched from anywhere, and a reload starts over.
- **A seeded case is the acceptance unit** for every behaviour change: `cases/NAME.json`, with numbered look-for
  lines that the builder walks through the explorer's own analyze and step calls before hand-off.
- **The sides are "Player 1" and "Player 2".** The policy is a small tag, because both sides can be MCTS.
- **Watching a roll and committing it are separate actions.** The preview can be re-rolled and closed; only "Go to"
  makes it the next state.
- **One copy of the root filter** (`solver.rollout.ROOT`) and of every display label (`engine/labels.py`).

**Why.** The owner checks the engine by watching it, not by reading code. An auto-played replay couldn't answer "what
if Player 2 had played X?".

**Reproduce.** `PYTHONPATH=src python3 -m unittest tests.test_explore`, then
`PYTHONPATH=src python3 -m champions explore --case explorer-tour`.

## 033 · The opening is how you reach State 0

State 0 stays the first point where both players choose. What happens before it (the leads coming in, then their
abilities and items) is recorded and played as State 0's "How we got here", not as a state of its own: there is nothing
to analyze on an empty field.

- All leads come in together, in one `leads` step, as the engine does it: every lead is on the field before any ability
  starts. Playing them one by one would suggest an early Intimidate misses a later Pokemon.
- A switch-in ability's stat changes record their source (`by`). At the opening several can happen back to back, so the
  events alone couldn't say which Pokemon did what.
- An edit at turn 0 is a new game, so it has its own opening, played with the new sets. Showing the old opening, or
  none, could leave the board holding effects nobody saw happen.
- It has no Re-roll: most openings would come out the same, and a new roll would change the whole game after it.
- Team preview (choosing the leads) is later work. It would be a real choice with its own analysis, and would lead
  into this opening.

## 034 · One shared rulebook for who a move hits and what stops it

The solver's quick damage estimate knew only the type chart, so it rated moves stopped by an ability or item as strong
(Earthquake into a Levitate Rotom: 74% of its HP) and rated Scrappy and Iron Ball hits as 0. The engine's answers are
now pure functions in `engine/decisions.py`: the engine's absorb, immunity, redirect and target stages ask them and
then log, heal or boost, and everything else asks the same ones. The engine's logs and outcomes didn't change (600
seeded games, 8,138 turns, hash the same before and after).

Who uses what:
- **The move estimate** (MCTS's shortlist and the greedy opponent): targets, then landing, then hit damage. So it
  sees retargeting, redirection, Psychic Terrain, absorbing and immunity, and the type -ate abilities and Weather
  Ball give a move. The priority bonus needs something to be hit.
- **Switch scoring:** hit damage, so blocked attacks count 0. It doesn't redirect: the incoming Pokemon isn't on the
  field yet, so who would draw its move isn't known.
- **Position scoring:** hit damage on the move's plain data. It doesn't look at the board, so redirection, terrain,
  weather and changed types stay out. Its cache is bounded (oldest out) and keyed on all the damage reads.
- **The live page:** the calc uses hit damage ("no effect (immune)" for a blocked move), and "who it hits" uses
  targets. It stays one attacker against one target: no -ate typing, Weather Ball or redirection in the calc.

**The spread cut** (0.75x) applies only when two or more Pokemon are really hit, as the engine does it. With a
no-ability Rotom as the only thing Earthquake can hit, the estimate went from 92 to 122 of 125 HP.

**The shortlist stays.** A spike (original build, 8 positions, 5 s, one core; `SPIKE_mcts_no_shortlist.md`) searched
every legal option: the first-turn table grew 31x (196 to 6,160 pairs), only 11% of pairs were tried (70% with the
shortlist), and it lost 5-15 to the shortlist. Keeping 3 attacks instead of 2 made no difference (19-21 in 40 games;
the same team won both games for 17 of 20 team pairs). So the shortlist has to be right instead.

**Checks.** The estimate is compared with the engine rule by rule (30 boards) and in a sweep over every modeled and
inert ability and every modeled item: 5,472 single turns, 0 disagreements. Undoing the fix (every listed target
counts, or redirection is ignored) fails both. On the four examples the estimate went from 0.74, 0.86, 1.00 and 0.19
to 0.

**Cost,** old and new in one process, alternating: building the shortlist takes 182 us a call against 126 us (+45%),
and MCTS runs about 4% fewer iterations a second (615 against 639, then 606 against 630). The original fix, with four
copies of the damage helper, measured +28% and -8% on its machine.

Open follow-ups, to be filed as issues: Mold Breaker doesn't yet get past Lightning Rod and Storm Drain redirection
in the engine; the engine's spread-cut rule isn't checked against Showdown (catalogue case `spread-with-protect` is
"verify"); the live calc ignores -ate typing, Weather Ball and redirection; `pressure` reads like the ability and
should be renamed; the greedy opponent picks each slot alone, never switches or Protects, and plays a random move 10%
of the time with no setting.

## 035 · The solver leaves out moves that are sure to fail

The explorer showed MCTS picking Incineroar's Fake Out on its second turn out. The engine was right to fail it; the
solver was wrong to offer it, because the damage estimate never asks whether a move can work this turn, and a few
seconds of search can't tell "does nothing" from a weak attack.

- The engine's check is now a pure decision, `decisions.fails_not_first_turn`: its can-move stage asks it, and so does
  the solver's one list of per-slot options (`solver/actions.slot_choices`). So MCTS, the joint actions and both playout
  policies leave such a move out, unless it is the slot's only choice. Which moves count comes from the effects table.
- The engine's legal choices don't change: you can still choose it, and it fails as in the game.
- Only this rule. Other sure failures would each need their own decision and measure (§5).

**Measured** on the reproduction (Incineroar, Aerodactyl and Garchomp against Tyranitar, Golisopod and Gengar, the turn
after a Fake Out, 3 s): the shortlist had Night Slash at Golisopod (0.26), Fake Out at Golisopod (0.20), ahead of Night
Slash at Tyranitar (0.13), and 94% of the mix was on actions with the failing Fake Out. After: Night Slash at both
foes, no Fake Out, 96% of the mix on Night Slash actions.

## 036 · A Rust engine that matches Python draw for draw

Simulation is the limit on search. A second engine helps only if it is the same engine, so `rust/` is a port that must
match the Python one exactly, and the gate checks that on every run (docs/ENGINE.md, "The Rust engine").

- **Python leads.** It defines behaviour. Rust reads its tables through an export made at build time, names no move or
  species in code, and has no crates.
- **The check is equality:** the whole event log (each draw with its label and value) and a compact state digest after
  every turn, over meta teams and random teams that draw from everything the engine models.
- **What Rust can't play fails alone,** by name: one game, not the process.
- **Rules Python keys by name became data** for the export: half power in Grassy Terrain, and Light Ball's species.
- **One Python quirk is copied:** the move pipeline keeps damage per target under the target's name (`p1:skarmory`), so
  two Pokemon of one species on a side share an entry, and Shell Bell or Berserk can read the wrong one. Real teams
  can't have two of a species. Parity's random teams can, which is how it showed.

**Measured** (one core, this machine): Python 0.171 ms a turn with the event log off (0.222 with it on), Rust
0.0087 ms: 20 times as fast, about 7,150 games a second. The spec expected 49 times, from 0.44 ms a turn in Python;
its Rust figure (0.009) matches, so the gap is in how fast Python ran. Reproduce: `python3 rust/compare.py bench`.

## 037 · Analyze searches in Rust, equal to the Python search

*Retired by 067, with the joint search.*

The playouts were already Rust-fast, but the tree search ran in Python, so Analyze got only a few thousand iterations.
The search is now ported too, and the explorer's Analyze runs it.

- **Equal, not similar.** At a fixed iteration count both searches give the same options, counts, matrix, mixes, value
  and tree size, from a replayed game and from a snapshot. The gate checks 20 positions. That needs the same draws
  from the search's own random stream, positions sharing a node exactly when Python's keys are equal, and Python 3.12's
  compensated sum wherever Python uses `sum()`.
- **One way in** (`solver/native.py`), a drop-in for the Python search. No fallback: without a binary the explorer
  stops at startup, because a silent switch would show slower, different numbers.
- **No lock around searches.** Each is its own process. The lock left guards only the turn recorder.

**Measured** (this machine): 302 iterations a second in Python, 12,400 in Rust on one thread (41 times) and 57,441 on
ten (190 times). At 3 s, State 0 of the cases gets 33,000 to 141,000 iterations, 35 to 43 times Python's. The spec
expected 62 and 300 times, from 160 a second in Python; its Rust figures (10,300 and 54,000) are met. Reproduce:
`python3 rust/compare.py mcts-bench`.

**What changes for the person using it.** With about 40 times the iterations, shares settle much further. Where every
cell of a position is within 0.01 of the others, the mix no longer stays even: regret matching leans on the tiny
differences, and options fold under 5% that a short search left level. Shares in such a position mean little.


## 038 · The play page: one server that holds the searches that are running

`champions play` serves `/play` on the explorer's server. A person plays Player 1 against the engine's search, which
thinks while they choose and is stopped at lock-in.

- **The one exception to a stateless server (§8).** The server keeps `{id: running search}` and nothing else: a search
  is dropped when it is locked, when the page starts another, and 12 minutes after it began. The page still holds every
  state, so a restarted server loses only the thinking in progress.
- **The engine never sees my pick.** Lock-in checks the pick, ends the search, draws the engine's column from its mix
  and only then plays the turn. The draw is the first random number of `random.Random(S × 100 + t)`.
- **A stop is exact.** In stop mode the Rust search runs the same loop; stopped after N iterations on one worker it
  equals a fixed N-iteration search. Each worker's tree is capped by node count (cap ÷ 27 KB, the worst node measured),
  and the reply says why it ended (`stop`, `nodes`, `budget`).
- **One rule for joint actions.** `solver.actions.refusal` gives the reason a pair of choices is illegal; `joint_actions`
  and the page's lock-in use it. The page works out no rule.
- **Team and bring on one screen** (owner's pick of mock-up C), built from the explorer's own cards and editor.
- **Left for later.** Choosing who comes in after a faint (013), the engine's own preview, saved games (010).

## 039 · Recoil rounds, two thaw rules, and which common moves the engine plays

- **Recoil follows the game.** `round(damage × n / d)`, at least 1, half rounding up, in both engines. "33%" moves
  (Double-Edge, Wood Hammer, Flare Blitz, Wave Crash, Brave Bird) use 33/100, as Showdown does: a 47 hit gives 16
  where the floored third gave 15. This moves some recoil numbers and the MCTS numbers that depend on them (spec 011's
  play cases). Rock Head and Magic Guard take no recoil; Life Orb still costs HP.
- **Thawing, both ways.** A move whose data has the `defrost` flag thaws its frozen user with no thaw roll and no tick
  of the freeze count; before, the check read a field nothing set, and Rust had none. A damaging Fire hit that lands on
  the Pokémon (not a Substitute) thaws a frozen target. A status Fire move does not.
- **Rough Skin** hooks where Rocky Helmet does. The engine runs the item first and the ability second. From memory
  Showdown runs Rough Skin first; the HP lost is the same, only the order of two log lines differs. Left open in the
  catalogue (`rough-skin-rocky-helmet`, `verify`).
- **Darkest Lariat** ignores the target's Defense and evasion stages through the move mark `ignore_stages`, which the
  calculator and the accuracy check read in both engines; the solver's estimate gets it from the same move.
- **The rule for the list.** A common move whose effects the engine already has is listed; a move that needs a new
  rule waits for its own spec. 96 moves were added (192 now) plus Rough Skin and Rock Head.
- **Measured.** Moves played 96 → 192; abilities 98 → 100; common move slots 53.8% → 79.3%; common ability picks
  66.0% → 70.7%. Rust parity: 0 mismatches over 575 games, including 175 rule games for the new rules.

## 040 · A side can choose its replacements

Playing against the engine, a faint of mine ends the turn with my slot empty and asks who comes in. The engine's side
still takes the next in bring order.

- **The engine decision.** `play_turn(hold=side)`: when the held side has fainted Pokémon *and* someone waiting, nobody
  comes in at the end of the turn (neither side). `waiting_options` lists the ways its waiting Pokémon can fill the
  empty slots (with fewer waiting than empty slots, the left slots are filled); `finish_replacement(side, pick)` then
  sends in the held side's pick and the other side's next in order, Player 1 first, as it always happened. With no
  held side, or nothing to choose, the turn is exactly what it was: the same digest, and Rust is untouched, because a
  waiting state is never sent to a search (`think` refuses it).
- **Nothing comes in unseen.** Anyone waiting means a question, even with one button. Pivot moves (U-turn, Flip Turn,
  Parting Shot) always show "Then send in:" the same way: the server's slot view carries `pivot_default`, the one
  Pokémon a pivot with no named replacement would send in, so the engine's choice list does not change.
- **Reply.** The lock reply and `POST /api/play/replace` are the explorer's step shape; the lock reply adds `replace`
  (my empty slots and each option with its slot views). The game record keeps my pick per turn; a record missing one
  is reported on replay.
- **Static mock-ups of the panel's dock were not made** (the owner asked to go straight to the build). The panel is
  docked at the bottom over my side; the dock is CSS only (`#panelbox` in `play.css`).

## 041 · Knock Off, Trick, Unburden and the rest of the sand team

Nine moves and two abilities that each needed a rule the engine lacked, in both engines, draw for draw.

- **Items leave a holder in one place.** `items.take` (Knock Off) and `items.consume` (used up) both call `left_empty`,
  which starts Unburden; Trick swaps and does the same for whoever ends up empty. Whether an item can be lost or given
  is `can_lose`/`can_get`, shared by Knock Off and Trick: not a Mega Stone held by its own species, before or after it
  Mega Evolves. Unburden is a volatile on the holder that doubles Speed while it holds nothing, read in `speed()` like
  Tailwind; it clears on a switch. A Choice lock goes when the Choice item leaves, and a Scarf given locks on the next move.
- **Knock Off** takes the item after the whole hit (after Rocky Helmet and Rough Skin), only if its user is still
  standing, and never from a Substitute. Its x1.5 is a `bp_mod` in the power chain, chosen per target (`arena.against`).
- **Power that depends on the target or the user** goes through `against` in both engines: Low Kick's weight bands
  (from new `weight` in the species data, Showdown's `weightkg`; a Mega has its own), Power Trip's 20 + 20 per raised
  stage. Moves with no base power in the data get a placeholder so nothing mistakes them for a status move.
- **Expanding Force** in Psychic Terrain with a grounded user is `allAdjacentFoes` with x1.5; its menu entry follows
  (`decisions.target_kind`), one option when it spreads.
- **Roost** heals half (`heal_amount`) and removes Flying until the end of the turn or a switch; a pure Flying type is
  Normal. **Dire Claw** draws its 30% and then the status (`status_pick`) in the same order in both engines.
- **Mirror Armor** sends a foe-caused drop back through the stat-change hook (not self-caused, not already sent back,
  not at -6, nothing if the source fainted); Mold Breaker ignores it. The sent-back drop counts as foe-caused for its
  new target, so Defiant and Competitive react to it.
- **Measured.** Moves 192 → 201; abilities 100 → 102; common move slots 79.3% → 84.2%; common ability picks 70.7% → 76.0%;
  species whose usual set plays 32.9% → 45.2%; species with a weight 0 → 380. Rust parity: 0 mismatches over 2,360
  games (including rule games built for these rules).

## 042 · A hint while I choose: a snapshot of the running search, read for my side

- **The peek.** In the Rust stop mode a "peek" line makes the search write its result at the next iteration boundary and
  carry on (`stopped_by: "peek"`); with several workers each deposits its root at its own next boundary and the roots
  are summed in worker order, as for the final reply. A one-worker peek at N iterations is exactly a fixed N-iteration
  search, and a search peeked k times then stopped equals an unpeeked one (gate checks). A peek that arrives before the
  search begins waits for it; one after the end gets no line (the final reply is always the last line, written under a
  lock that sets `ENDED` first).
- **A hint is a snapshot, on request.** `POST /api/play/hint` waits for the floor like lock-in, peeks, and replies with the
  pairs the search scored for my side (`rows`: option indexes per slot, share of its mix for me, score against the
  engine's mix) and the value. It never carries the engine's own options or mix. The engine's thinking, draw and choice
  are the same with or without hints (a gate check); a record keeps the iterations of each hint and replays as before.
- **Two kinds of "best", both shown.** Its mix for me (what it would play in my seat) as the top three bars, and the best
  reply to its mix (highest score, ties to the higher share) tagged; the two can differ.
- **Definitions, once.** A pair's share is its share of the row mix; its score is the sum over the engine's columns of
  column share times the cell's mean. An option's share is the total share of the pairs it is in (after a partner pick,
  over the pairs holding that pick, divided by their total); its score is the best of those pairs. An option no row
  contains keeps "not expected" and shows no numbers. The page only adds up what the server sends.
- **No mock-ups first.** The owner asked to go straight to the build; the Hint button sits in the panel, and the hint block
  scrolls inside the panel when it must.

## 043 · One engine in play: the per-slot search, and what it plays

*066 says when AlphaZero may replace this search. The rule for what the engine plays stays. The joint search,
which this entry kept, went in 067.*

- **Every option, slot by slot.** `rust/src/slot.rs` searches the engine's legal choices per slot (`policy::slot_choices`:
  every move on every target, each Pokémon a pivot can send in, every switch, Mega), for both sides. Each slot keeps its own
  regrets and learns from the turn's result whoever its partner chose; no two slots of a side switch to one Pokémon or both
  Mega Evolve. Nodes are shared by position as in the joint search. Nothing in it knows a move, a weather or a pivot.
- **Rust only, one tree, one worker** (constitution 2). Its gate checks are properties: same seed and count give the same
  result, a stop or a peek at N iterations equals an N-iteration search, a peek changes nothing, only legal pairs are
  offered (`tests/test_slot.py`, plus unit tests in `slot.rs`). The joint search and its Python reference stay, checked
  by parity; nothing in play uses them.
- **Pairs.** A pair's share is the product of its slots' mixes (summed strategy, normalised) over the legal pairs; its
  score is the mean result over the iterations that played it; the search's value is the mean result at the root. The
  root keeps a sparse table of my pairs against its pairs: that is the Matrix.
- **What the engine plays** (`solver/slot.py`, the one definition): its top pair; when other pairs have at least half its
  share, a draw among those by share with the turn's seed. Lock-in replies `p` (the played pair's share) and
  `contenders`. A draw from the whole mix played pairs of a few percent; 042's "drawn from its mix" is gone.
- **One view of what MCTS thought: the Matrix.** The hint is up to six of my tried pairs, biggest share first (`options`),
  with the best reply among them (highest score, then share, then the search's order) and the Matrix as it stands
  (`table`). The turn's analysis adds the same `table`, with my pick's row and its played column marked and added after the
  six when outside them. Buttons carry no numbers and no "not expected"; 042's option shares and second view are gone.
- **Gone:** `champions play --engine` and `--workers`, `expected` on menu options.
- **Tree size.** A node here is about 12 KB at most; the 2,000 MB cap is about 160,000 nodes (`BYTES_PER_SLOT_NODE`).

## 044 · Team preview: the engine's bring is searched, and hidden until Start

- **180 brings a side** (`solver/preview.brings`, defined once and sent to Rust): four of six, two of them lead, one of the
  other two first. The Rust search (`rust/src/preview.rs`) learns a mix over its brings against a mix over mine by regret
  matching over the bring × bring table, playing each pairing out from its opening with the greedy playout. Rust only
  (constitution 2); the same seed and count give the same result.
- **It searches my six as they are** (`POST /api/play/preview`), never my bring; other sixes drop it and start again.
  `start` waits for the search's budget (60 s, `--preview`), plays its bring by 016's rule with the game's seed, and keeps
  `preview` with the game: iterations, seconds, seed, the six brings with the biggest shares, and the one played.
- **Hidden:** the page shows its six cards without bring numbers and "MCTS is choosing its four."; pressed early, Start
  counts down. `--preview 0`, and a case with no `preview_iterations`, bring the team file's four, shown.
- **Replay** searches again at the recorded count and reports "drifted" when it brings other Pokémon.
- **Speed.** Playouts are short, so 50,000 iterations take about 3 s: a 60 s budget runs about a million.

## 045 · The server holds the game (018) and the page at /new is the only page (019)

- **The server holds the game.** `Play.game` keeps the states (`nodes`, as a page draws them, and `snaps`, the engine's own,
  which never leave), the open turn's search and menu, or the question of who comes in, and the record. `GET /api/play`
  returns what a page starts from, including the game; `start`, `lock`, `replace` reply `{game}` with the nodes from `at`
  on, and `hint`, `value`, `preview` and `new` as the spec says. A lock-in is `{picks: [one option number per slot]}`.
  A reload opens where the game was and MCTS's search runs on; the hint on screen and picks not yet locked are the page's.
- **One page.** `champions play` serves `/new`; `/` and `/play` redirect there. `champions explore`, `champions live`,
  `/api/analyze`, `/api/step`, `/api/edit`, `/api/play/check`, `/api/play/save` and `/api/play/think` are gone, with the
  explorer's static files, the live tracker and their tests. The explorer's cases stay in `cases/` as data.
- **The engine says how effective a move is and why one can't be chosen.** `decisions.type_multiplier` (the move's type as
  used now, 0 when the foe is immune or absorbs it) and `volatiles.refusal` (Encore, Disable, Taunt, a Choice lock; a charge is
  `game.locked_move`) answer the menu's `eff` and `unusable`, so the page computes no rule. A move step has `guard` for a
  Protect-like move (`decisions.SELF_SHIELDS`, one list).
- **Ratings.** Any part of the page can be rated 👍 or 👎 with a why; `POST /api/feedback` writes `.tmp/ui-feedback.md`.
- **A case can pre-play turns** (`preplay`: rows and cols as choice dicts) for one `bring`; they are marked `preplayed` and
  replay without a search.

## 046 · Every game I play is saved, and a report lists where MCTS was surprised

- **Saved by the server when the game ends** (`explore/saved.py`), won, lost or drawn, to `runs/play/` (git ignores `runs/`):
  `<start time>-<my team>-vs-<theirs>[-case-NAME]-<result>.json`. The file has the replayable record (`seed`, `teams`, `turns`),
  `title`, `look_for`, each searched turn's `analysis` (value, iterations, top 3 pairs a side, the pair played, my pick's share
  and score, the best reply, and the Matrix) and `play` (the teams, the six, the bring, the engine, the settings, the commit,
  the times and the result). The game's `saved` says where, or why it couldn't.
- **A game saves only once its record plays again to the same end**: the choices are replayed (no search rerun) and must end
  on the same state.
- **`champions games [--dir DIR] [--replay]`** prints won and lost, then each game, games I won first, with its surprises:
  the turns after which the value moved toward me by 0.3 or more over one turn, the last turn judged against how the game
  ended. `--replay` reruns each turn's search at its count and names the first turn that drifted; a game another engine
  played is "not rerun". Pre-played turns of a case count as no search.
- A case may leave some of the engine's Pokémon hurt (`vs_hp`).

## 047 · A real game: I say what happened, in the order it happened, and the engine replays it forced

- **A real opponent** (`start {real: true}`) needs only my four. `leads` {the two they led with} opens turn 1 on a state where
  their back two are the engine's guess (the team file's bring, else its first four); `unseen` lists them and the page
  gets them as '?' (`real.mask_node`, which also masks the boards inside steps). `reveal` swaps the last never-seen guess for
  another of their six and plays the record again from the opening; what I thought and chose stays.
- **Lock in plays nothing.** The game then asks for the record: `expect` replays the turn as said so far without playing
  it, `record` plays it (Done), `unlock` gives my picks back. A move of theirs not said plays as a stand-in.
- **The engine's dice are told, not drawn** (`rng.TellingRng`): every chance, damage roll and hit count is keyed
  `label|user|target|n`, kept as a draw for the page to ask about, and answered by what I told or the likely way (a chance of
  50% or more happens, a roll is 93, a 2–5 hit move hits 3 times). The move pipeline says who a draw is about (`rng.aim`).
- **The order is told, too:** `battle.told_order` places the Pokémon who acted (switches and Megas still come first), and
  `battle.told_sends` says who of theirs was sent in; both are set on the recording copy only.
- **The record keeps** `real` {told, order, sends, unseen} per turn, so a saved real game replays from what I said (020).
- **Not built:** the order rows saying "↑ priority +4" for a move that went ahead by itself, and a Pokémon of theirs coming in
  through a pivot, Roar or Red Card asking the first-time-out question.

## 048 · Nobody sees where a charge is aimed: not MCTS, and not my record of a real game

- **The search can't read an aim.** At the root of the per-slot search, each iteration draws the aim of every pending charge at
  random among the foes' two slots and plays the release there (`slot::hide_aims`). The draw is made only when a Pokémon at the
  root is charging at a foe and two foes stand, so any other search draws nothing extra. MCTS's play, its live table and the
  hint are the same whichever foe the charge was aimed at (a gate check, exact).
- **A real game's record.** A charge of theirs that starts this turn has `charges: true` in its menu view and one option, with
  no target; it reads "(aim unseen)" on its card, in the log and in the last card. When it is released, the record's draws
  start with one `pick` per release with two of mine standing: `aim|THEIR SLOT`, value my slot (the left one until told),
  options my slots by name. `told` takes `aim|SLOT: MY SLOT` and refuses anything else under `aim|` in words. The saved turn
  keeps the aim in their choice's target, not in `told`, and replay holds the charge there.
- Not done: hiding the aim from the tree below the root, MCTS's own charge from me, aims at an ally.

## 049 · A real game is recorded one move at a time, and what I see overrides the engine

- **Per action:** who moved, what it used, then its card, confirmed before the next question.
- **Fixes** (HP, status, stages, item gone, confused) are applied by the engine after that action (`engine/told.py`), on
  the recording copy only, and saved with the turn so a replay matches. This relaxes 021's "the state never leaves the
  engine's rules": their set is a guess, so the screen wins.
- HP typed is kept: reactions (a berry) run, then my HP is set again.

## 050 · The two tournament teams of 2026-12-07 are saved and playable

- `teams/conner-pietrusinski.json` and `teams/sam-pletcher.json`, read from the owner's screenshots. **Stat points are
  guesses** (typical spreads for each nature): the lists don't show them.
- Nine moves and three abilities were modeled for them, in Python and Rust, by the main games' gen 9 rules.
- In a real game, whether Sucker Punch worked is asked ("It worked?"), since the target's move may not be said yet.
- Fixed on the way: Rust let an Encored Pokémon choose its Disabled move.

## 051 · A real game is one I watch, not one I play

- It replaces 021's and 047's game against a real opponent: neither side's four is known, there is no lock-in, and both
  sides' choices, send-ins and Megas are told. `engine/game.request_replacements_for` takes told send-ins for either side.
- HP reaches the page only as a percentage.
- A species not seen is named as it appears: it takes a guess's place and the record is replayed from the opening.

## 052 · A watched game's turn is logged in three tabs, picked by name

- Pre-move, Mega and Moves replace 024's "Before anyone moved". The log shows the entry being written.
- Typing the start of a name only narrows; Enter picks. It replaces number keys in a watched game, so a slip costs a
  Backspace, not a wrong entry. Playing against MCTS keeps its number keys.
- Shift Enter goes forward (first Shift →) and Shift ← back one step: Enter alone only picks, and the far-off Esc does neither. A rejected entry is reopened
  before it is discarded, so a stray press loses nothing.
- Mock-ups came first, at the owner's ask, and were removed once built.
- A watched game puts the logger and the log in their own columns beside the field, so the field, the logger and a
  whole turn's log fit one screen, and the MCTS table below keeps its width. Only the page's styles and a body class
  change; playing against MCTS is laid out as before.
- Who a move or item brings in (a pivot, Roar and the like, Red Card, Eject Button) is asked through one engine hook,
  `rng.send`, after the switch is known to happen. A normal game's hook returns the engine's own pick and draws nothing,
  so parity is unchanged; the record's asks. Before this, a pivot's replacement was asked with the move, before knowing
  whether it landed, and a forced switch was never asked: the record took the first on the bench.

## 053 · A closed sheet's damage clue reads the engine's own replay, and only an HP I set (028)

- Each recorded turn is played again from its snapshot with an observer on the hit step (`battle.hit_seen`, told after the
  crit roll and before the damage roll; it draws nothing). `pipeline/hit.roll_damage` is the one copy of a hit's damage,
  so the clue copies no rule: whatever came before the hit that turn (Intimidate, a boost, a screen) counts.
- A hit is a clue only when I set its target's HP on the card. An HP left as the card had it is the stand-in's own roll.
  A multi-hit move, Parental Bond, a Substitute, or an HP that moved again in the same action (a berry) isn't read.
- Each nature and spread keeps the share of their item and ability chances whose 85-100 rolls land within 1% of what I
  entered; a Mega's ability counts once it has evolved. A candidate that fits nowhere keeps 0.5% (028's Default).
- An HP I entered for one of theirs is raw HP of the stand-in it was set on, so when a clue changes that stand-in's HP
  stat, the record's entries are rescaled (`_keep_shares`): the share I saw stays.

## 054 · In a closed-sheet game the search draws their sets each iteration, from samples of the guess (029)

- Python samples 256 sets a Pokémon from the guess with its clues (`ClosedSheet.drawn_sets`), seeded by the turn's
  seed, duplicates merged into weights; a sample keeps the guess's tail, where its top sets alone would not. What was
  seen is in every set; an item the field has changed stays as the field has it.
- The per-slot search (`rust/src/slot.rs`) draws one set per Pokémon at the start of each iteration from a stream of
  its own (the search's seed and the iteration) and `wear`s it: moves (PP kept for those it had), item, ability, nature,
  stat points, HP as the same share; one that has Mega Evolved keeps its item and ability. The search's own draws are
  untouched, so one set at weight 1 equal to the stand-in is the search without sets, exactly (a test).
- The root's drawn slots take every set's options. An option this iteration's draw can't play is not picked, not
  counted in the mix, and its regret stays; the root counts the iterations whose draw held each option (`in_set`).
  One tree: nodes below the root are keyed by the battle as drawn.
- The field, the replay and the log still play the likeliest set; only the search draws.

## 055 · Regulation M-D (030): usage from Pikalytics, and Champions overrides read whole

- **Pikalytics is the primary usage source** while MunchStats shows Reg M-C. Its M-D pages carry natures and Stat Point
  spreads from the game's ranked data, so nothing is lost by switching. MunchStats fills species it lacks.
- **`fetch moves` reads the `flags`, `secondary` and `self` overrides**, not only the scalar ones. It had dropped them,
  so Iron Head, Moonblast and Make It Rain played main-series numbers. A test now holds the effects table to them.
- **Flash Fire's boost is a volatile**, read by the damage calc whatever the holder's ability now is, so it survives
  Mega Evolution, as Showdown's Champions mod has it.
- **Fixed on the way:** the Rust engine let an Encored Pokémon choose its encored status move while Taunted; Python
  didn't. New random parity teams found it.

## 056 · M-D's items (031): what Mirror Herb saw is state, not a callback

- A stage that rises is noted on that Pokémon (`raised:<stat>`) until the next item update, which runs after every
  action. A Mirror Herb on the other side reads the notes there. The engines need no link from a Pokémon back to its
  battle, and a clone or a restored state carries nothing extra.
- A Pokémon whose item changes hands loses its Choice lock, whatever it receives, as Showdown has it.

## 057 · M-D's moves and abilities go by usage; Commander waits (032)

- What to model was picked by how much of early M-D usage it covers, not by which Pokémon are new.
- Commander is allowed where it can do nothing (no Dondozo on the side), so Mega Tatsugiri and lone Tatsugiri play.
  Beside Dondozo it is refused, because playing it as nothing would be silently wrong.
- Four abilities listed as inert (Blaze, Overgrow, Unaware, Justified) changed results in real games; they are modeled.
- **Since the merge with 023–029** (decision 050 had modeled eight of the same moves for the tournament teams), one version of each is kept. Sucker Punch is 050's `needs_attack`, decided with its target and reading `arena["choices"]` by place, so a real game can ask "It worked?"; it reads the forced move (Encore, a Choice lock) as M-D's did. Armor Tail and Queenly Majesty stop a priority move in `arena.priority_block`, counting Prankster's +1. Freeze-Dry, Grassy Glide, Last Respects, Helping Hand, Ancient Power and Flame Body are M-D's; Freeze-Dry keeps its 10% freeze. Psychic Noise and Heal Block are 050's alone.

## 058 · A failed move is noted per Pokémon, from the engines' one `fail` path (034)

- **What counts as failing** follows Showdown's `moveLastTurnResult === false`: a `fail` logged during the move (it
  couldn't move, no target, Fake Out late, Protect chained, Recover at full HP...), or every target lost at the
  immunity or accuracy stage, and in either case no damage dealt. Protected, absorbed and bounced moves leave no
  failure, and a status move into a Substitute (logged as a `fail` with reason `substitute`) doesn't count.
- **The count of failures lives on the battle** (`fails`), bumped where each engine logs a `fail`: Python's
  `log_event`, Rust's `rules::fail`. It counts with the log off, so a search plays Stomping Tantrum as a game does.
  It is a running total, not part of the position: the state key ignores it.
- **Two fields per Pokémon:** `move_failed` (this turn) becomes `failed_last_turn` at the end of the residuals. Both
  clear on switching out. Only `failed_last_turn` goes in a state dump, since `move_failed` is always false between
  turns; both go in the search's position key, which changes every search table from here on.
- **Per-hit accuracy reuses the accuracy stage's roll and label** (`accuracy:<move>`), so forced rolls queue the first
  roll and the later ones together. Skill Link skips the later rolls. Triple Axel's power is set per hit (20, 40, 60)
  before the damage calc, so Technician and the like see each hit's own power.
- **Battle Armor is modeled** in both engines now (it was already read by the crit check), and Mold Breaker ignores it.

## 059 · Commander is two volatiles and a slot with no choice (036)

- **Commander replaces decision 057's refusal.** A Tatsugiri with Commander beside a Dondozo goes in; alone, or beside
  anyone else, it does nothing. The stand-ins that played it with no ability (sampled opponents, the closed sheet,
  the parity script's random teams) are gone.
- **The state is two volatiles**, `commanding` on Tatsugiri and `commanded` on Dondozo, each the other's team index,
  so a state dump and the Rust engine restore them with no new field.
- **It is checked on every update** (`commander.update`, first in `update_all` in both engines), Showdown's onUpdate,
  so it comes after a switch-in's other abilities (Intimidate first) and ends as soon as Dondozo has fainted.
- **Inside, Tatsugiri has no choice:** `legal_choices` leaves its slot out, as a fainted slot is, so the solver, the
  play page and a real game's turn cards need no change. An action it chose before going in is dropped from the
  turn's queue, so it doesn't count as still to move for Protect.
- **"Can't be hit" is its own move stage** (`commanding`, just after targets), logging `missed` with reason
  `commanding`, and counted as lost for Stomping Tantrum. `decisions.blocked` answers the same for the solver.
  Redirection comes first, as in Showdown: a Thunderbolt at Tatsugiri can be drawn to a Lightning Rod.
- **Staying in:** both are trapped ahead of the Ghost and Shed Shell escapes; pivots, Roar and its kind, and Eject
  Button do nothing to them; Red Card is used up but its switch doesn't happen.

## 060 · The M-D backlog: new state only where Showdown keeps it (037)

- **Rage Fist's count is a field on each Pokémon** (`times_attacked`), not a volatile, because it outlives switching.
  It is in the state dump, the digest and the search key. Every other new state is a volatile: `mustrecharge` (the
  turn it was set), `imprison`, `perishsong` (the count).
- **Hyper Beam's recharge turn is a slot with no choice,** the way decision 059 made Commander's, so the solver, the
  play page and a real game's cards need no change.
- **"Out of reach" is one check for two causes:** inside a Dondozo (036) and vanished by Phantom Force. The move stage,
  Perish Song and the solver's `blocked` all ask it. No Guard on either side reaches a vanished Pokémon.
- **Emergency Exit uses the first bench Pokémon,** as Eject Button does, and calls off the attacker's pivot. It acts
  after hits and after end-of-turn damage, not after recoil, Life Orb or hazards.
- **Heal Pulse aims at the user's ally,** not at the foes, so the choices don't double. With no ally it aims at the
  foes. Aimed at an ally that has fainted, it fails with no retarget, as Showdown has it.
- **Damp is inert:** it stops only explosion moves, and none is modeled.

## 061 · Hazards are side conditions that hold layers, and act before abilities (038)

- **A hazard's value in `side.conditions` is its layer count,** not turns left, and the end-of-turn countdown skips
  it. It goes in a state dump, the digest and the search key as the screens do, and the Rust restore accepts it.
- **On entry, hazards act before the ability,** as Showdown's switch-in order has it (side conditions before
  abilities). A Pokémon knocked out by one does nothing else: its Intimidate doesn't start.
- **They act in a fixed order:** Stealth Rock, Spikes, Toxic Spikes. Showdown uses the order they were set, which a
  state dump sorted by name can't keep.
- **`foeSide` makes the user the only target,** as `allySide` does, so Protect doesn't stop a hazard and the handler
  lays it on the other side. Magic Bounce is checked for the side as a whole: the first foe with it, in slot order,
  sends the hazard back.
- **A replacement that faints to a hazard is replaced at once** by the next on the bench, in both engines. With a held
  side (the play page's choice of replacement) the second one is the engine's pick.
- **Toxic Spikes name the foe's first slot as their source,** as Showdown does, so Safeguard stops them and
  Synchronize doesn't pass the poison back.

## 062 · A form is one field, Ally Switch moves places and not choices, and the spread cut is set at the start (042)

- **`Mon.form` holds the form it is in when its species doesn't say so,** and the species never changes. The log, the
  record and the told dice name a Pokémon by its species, so a change of species mid-battle would break all three.
- **Ally Switch swaps `side.active` and remembers that it did** (`arena.swapped`, gone by the end of the turn). A choice keeps
  the slot it was made from, which the told order and the cards are keyed by; the engine works out where that Pokémon
  stands now. Moves aimed at a slot need no change: they hit whoever is there.
- **`Side.order` is the party's order,** changed as each Pokémon comes in, because Illusion copies the last one. It is
  in the dump, the digest and the search key.
- **The ×0.75 is decided when the targets are found,** as Showdown's `trySpreadMoveHit` sets `spreadHit` before Protect,
  immunity and accuracy. The solver's estimate asks the same question.
- **In a watched game the page never says whom Zoroark copies.** That rests on the engine's guess at their back two.
- **An Illusion is told after the fact, and the whole stay is replayed.** The moves go to Zoroark's sheet if it can learn
  them, an HP I entered stays the share I saw, and it is refused, with nothing changed, if Zoroark can't have done it.

## 063 · Going back is one step that the server names, and Trace is asked, not rolled (043)

- **`now.back` says what came just before the open turn:** a Trace I answered, who came in, my last lead, or the turn before.
  The page only shows its label and calls it, so the button and Esc can't disagree with what the server would do.
- **A send-in is undone by playing the last turn again without it.** Nothing is kept to restore, so a rebuild in between
  (a set that changed) can't make it stale. It is offered only when there was a choice of who came in.
- **Esc takes back the last thing submitted, one at a time, always on the typed line** (the owner, 2026-12-30): a lead, a
  Trace answer, a send-in, a line, or Next turn. Lines come back as typed; a second Esc on one left untouched takes back
  the one before it. This replaces a screen that listed the four leads to click the wrong one.
- **The last turn reopens without asking,** as nothing is lost. Redoing an earlier one still asks before it drops turns.
- **Trace's answer is the foe's slot, told like an aim,** and kept with the turn it happened in. The leads' is kept in
  `record.told`. Until it is told, the dice pick as they always did, so every older saved game replays the same.
- **The board waits for the answer.** From the Trace on, what the engine has is a guess, so neither the board nor the
  log shows it.
- **A case can play itself** (`--walk`): its steps are in the case file, typed through the page's own key handling, and each
  check reads the page, so a wrong one stops it with ✕. What it types is not logged: the logs are for how I type.
- **The file is the saved game's own format,** made in the browser from the reply. The server writes nothing.

## 064 · Lines stay as typed unless priority says otherwise, and a reorder plays them again (044)

- **As entered, then dragged** (the owner, 2026-12-31). The page places a line only across ranks, where the rules leave no
  doubt, and never guesses who was faster: on a closed sheet that guess would come back as a Speed clue.
- **The priority comes from the engine,** as each action began, so Prankster and Gale Wings need no rule in the page.
- **A new order plays the lines again** from the turn's start. An order that can't be is refused by the same checks as a line.

## 065 · A slot's regrets compare options against what the others play now, and a position gets its tables the second time

Decided by the owner, 2027-01-01, after asking "why would we ever Power Gem Charizard?" It was built on `worktree-slot-regret-fix`
(numbered 064 there); only the search, its tests and its cases were brought over.

- **What was wrong.** A slot moved its regrets on the difference between its options' averages. Those come from different times, when
  the other slots played differently, so in a guessing game it chased old results. In rock-paper-scissors it settled on mixes like
  81/17/2. On turn 1 of `play-far-behind`, 400,000 iterations gave Power Gem into an expected Protect 2% to 92% of the share, by the
  seed alone.
- **The rule now** (`slot.rs`, `Node::update`): each open option is worth its average, and the one played is corrected by how far the
  result was from that average over the chance of playing it. That is right on average whatever the average was. The regret is each
  worth less what the slot's current strategy is worth.
- **Checked by games with known answers,** as unit tests in `slot.rs`: rock-paper-scissors (gap from equilibrium 1.10 before, 0.01 to
  0.06 after) and random 5x5 and 12x12 games (0.10 after).
- **Checked on real turns,** 5 seeds each at 400,000 iterations. How much the engine's mix differs from seed to seed: 72% before and
  12% after on `play-far-behind`, 74% and 35% on `play-coin-flip`. What its mix gives up against the replies it expects: 0.28 to 0.03,
  and 0.52 to 0.27.
- **Four a side it plays better:** 93–67 at 1 s a move and 28–20 at 10 s. **Two a side it isn't shown to:** 165–154 with 1 neither, at 10,000
  iterations a move with seats swapped, which is level.
- **It needs time to settle.** At 50,000 iterations Power Gem still has about 27%. The two-a-side cases think for 400,000, about 10 s.
- **Two slots still learn apart,** so a side can settle on a worse pair than the best one.
- **Tables on the second visit.** Nearly every iteration ends at a position never met again, so a position's tables are built when it is
  met a second time. That changes no number. A 30 s search peaks near 650 MB, where the 2,000 MB cap used to end it early.
- **Games saved before this drift** when replayed with `champions games --replay`, as any change to the search makes them.

## 066 · AlphaZero, and what it must do before it replaces the per-slot search

Decided by the owner, 2027-01-01. The spec is 047; its first two checks are done, and both passed. Both were
measured against the per-slot search as it was before 065's rule, which AlphaZero uses too and must now beat.

- **From the original AlphaZero:** a net that starts from random weights, self-play, and training on the search's own results. The net
  scores a position in place of a playout, and suggests which choices to try first.
- **Not a literal copy.** The original's rule for choosing what to search (PUCT) is made for players who take turns. Here both
  sides choose at once, so the search may use a rule made for that. Regret matching guided by the net is the first
  candidate. It is compared with PUCT in the real engine before either is built on.
- **What it plays is 043's rule:** its top pair, or a draw by share among the pairs with at least half the top pair's
  share. Always playing the most-visited pair is easy to read.
- **It replaces the per-slot search only when it wins** (constitution 5): at equal time a move, seats swapped, over several
  hundred games. Forty games can't tell a small edge from luck. Until then the per-slot search is what play uses, and a
  temporary switch may choose AlphaZero; 043 had removed that switch.
- **What it must keep:** the peek (042), hidden charge aims (048), their sets drawn each iteration (054), and leaving out
  moves that are sure to fail (035). Its list of choices must cover where a pivot sends, and a slot with no choice.
- **The team-preview search (044) stays** and uses the same rule for what it plays, so that rule must outlive the per-slot
  search.
- **Constitution changed:** 2 (searches and the net live in Rust), 3 (training needn't repeat bit for bit; a saved game
  names its net), 4 (a case names its net), 6 (`torch` and `numpy`, to train only), 9 (the net play uses is committed).

**Measured,** on small games with known answers, not on Pokémon: even priors, root noise for PUCT, one choice a side. The
number is what the two sides' best replies would gain, added up; 0 can't be exploited. 20,000 simulations; the mean of 10
seeds for PUCT and 4 for the regret rule.

| Game | PUCT, its visit mix | PUCT, most visited | Corrected regret rule |
|---|---|---|---|
| Rock-paper-scissors | 0.14 | 2.00 | 0.03 |
| The same, uneven payoffs | 0.72 | 1.93 | 0.13 |
| Random 12×12 | 0.45 | 1.42 | 0.08 |
| Random 60×60 | 0.47 | 1.92 | 0.26 |

At 800 simulations on the 60×60 game both did worse than an even mix (0.62 and 0.48, against 0.35), so 800 a move may be too
few here without a trained net.

## 067 · The joint search goes

Decided by the owner, 2027-01-01, and done the same day.

- **Why.** Nothing in the app had called it since 045 removed the explorer's Analyze. Only tests, the gate's search parity
  and the comparison scripts still did, and every change to it had to be made twice.
- **What went:** the joint search in Rust (the tree in `mcts.rs`, the shortlist in `prior.rs`) and in Python (`solver/mcts.py`),
  the gate's `mcts-parity`, `mcts-bench`, `compare_solvers.py`'s `mcts` bots, and the tests that existed only for it. This
  retires 030 and 037, so the commands they give to reproduce their numbers no longer run.
- **What stayed:** the engine's own parity and restore parity (036), the per-slot and preview searches, and whatever they shared
  with the joint search (the playouts, the stop and peek handling, the list of a slot's choices).
- **`champions recommend`** is a separate tool and isn't part of this.
- **Python 3.12's float sum went too:** only the joint search copied it. 3.12 is still the oldest Python supported.
- **A search request names its engine,** `slot` or `preview`. One that names none used to get the joint search; now it is an
  error.
- **Play is unchanged:** six per-slot searches and one preview search at fixed counts reply the same, byte for byte apart from
  the time taken, before and after.

## 068 · At team preview, a game against an exploring pick teaches less

Decided by the owner, 2027-01-01: bring the regret fix to the preview search, starting two a side with open sheets.

- **065's rule was tried and not used.** The preview search already compared averages for the same pairing, which don't go stale.
  With 065's rule its mix came out no nearer to the right one.
- **What was wrong.** One pick in five is drawn evenly, to explore. Each side learned from those games as if the other side meant
  them, so it learned to beat an opponent who brings a random pair a fifth of the time.
- **The rule now** (`preview.rs`, `Table::learn`): a game counts by how much of the other side's chance of that bring came from its
  strategy, and regret is measured against what the side's own strategy is worth.
- **Measured two a side,** where the 225 pairings can each be played 4,000 times and the right answer is known to about 0.02. What both sides'
  best replies would gain, added up, over four matchups and 8 seeds each, at 200,000 games: 0.094 before, 0.104 to 0.120 with two
  forms of 065's rule, 0.029 now.
- **Measured four a side** by playing each rule's brings against the other's over four matchups, with the same quick games: the new rule
  is ahead by 0.008 a game on average (from -0.013 to +0.032). That is about level.
- **Not shown:** that the quick games judge a bring as the turn search would. They mostly use each Pokémon's strongest attack.
- **The turn search explores the same way** and may have the same flaw. It hasn't been measured.
- **Games saved before this** may be reported as drifted when replayed, since the engine's bring is searched again.

## 069 · Start doesn't wait for the engine's bring

Asked for by the owner, 2027-01-01: a progress bar at team preview, "and if we start before it finishes we should go with what is there".

- **Start stops the search** and draws from the mix as it stands. It waits only until the search has had `--floor` seconds (1), as a
  turn's search does.
- **A game still replays.** It keeps how many games the search had played, and a search stopped at N games gives what a search of N
  games gives.
- **Two a side, the search starts when I press Start,** so it doesn't run while I am still choosing. The game opens when it is done; Start
  now goes with what it has, and Esc goes back to choosing. It is not told my two. Four a side it starts when team preview opens, as before.
- **The bar** shows the share of the 30 seconds gone, or of a case's fixed count, and how many games have been played out.
- **A case's bring holds only if I let the bar fill.** Its look-for lines say so.

## 070 · A fixed count shows how far it is, and its moves from 100,000 iterations

Asked for by the owner, 2027-01-01. The two-a-side cases think for 400,000 iterations, about 10 s, and the page said only "still thinking".

- **The matrix has a bar,** and from 100,000 iterations it shows both sides' options as they stand. Before that the shares are mostly
  noise. A case with a smaller count shows them when it is done, as before.
- **Locking in early still waits for the whole count,** with the same bar, so a case's look-for lines hold. This is unlike team preview (069).
- **The moves stay in the matrix,** not beside my choices: I see them only if I open it.
- **Looking changes nothing:** a count read on its way ends with the same numbers as one that isn't.
- **A count I abandon now stops.** It used to run to its end in the background.

## 071 · Two a side, MCTS judges each pairing by short real searches

Decided by the owner, 2027-01-01, after Blaziken + Latios kept meeting Charizard + Venusaur, a pairing it wins with Detect.

- **What was wrong.** The preview search judged pairings by quick games where each Pokémon uses its strongest attack nine times in ten.
  For Blaziken + Latios against each of 15 pairs they agreed with the turn search's own games (60 each) at a correlation of 0.22.
- **The rule now** (`preview.rs`, `judge`): every pairing gets a turn search from its opening, of 300 iterations, then 1,000, then 3,000; the last
  one's value is the verdict. Correlations: 0.69, 0.77 and 0.81. At 100,000 it is 0.84, for 30 times the work.
- **Then the mix** is solved on the whole table of 225 verdicts, in place of learning it game by game (068).
- **Four threads,** 9 to 16 s in all, and a whole first round within about a second. Stopped after N searches it replays as N searches.
- **It plays better:** choosing for each side in turn over six matchups, 60 real games a side each, new 419, old 300. It lost one matchup, 49–71.
- **Two a side it draws among the pairs with a tenth of the top share,** not half (016). Half left one pair to draw from in the owner's
  matchup, 55% against 25%, so it brought that one every time. The mix is now solved rather than sampled, so its small shares mean more.
- **Charizard + Venusaur stays its top pair** against that team: it beats the Primarina and Farigiraf pairs in real games. So the test
  asks that it sees Blaziken + Latios winning and doesn't always bring the same two, not that it drops the pair.
- **Four a side is unchanged:** 32,400 pairings are too many to search.
- **Two-a-side games saved before this** are reported as drifted when replayed.

## 072 · A switch lets MCTS know my two

Asked for by the owner, 2027-01-01: "let's assume the MCTS opponent knows my pair, or toggle this on when I test the play bring two".

- **Two a side only, and off by default.** In a real game both sides choose blind, and off it still does. `play-bring-two` turns it on.
- **Told my two, it searches only its 15 pairs** against them, five rounds up to 30,000 iterations, about 8 to 11 s.
- **It then has one best answer,** so the same two usually get the same pair. It draws only when two are level.
- **The saved game keeps what it was told** (`known`), so it replays.

## 073 · play-bring-two starts each run on new dice

Decided by the owner, 2027-01-01, after Garchomp's Draco Meteor missed on turn 1 every time.

- **What was wrong.** The case had seed 1, so every run rolled the same dice and the same moves gave the same turn. The move itself is right:
  one recorded turn on 3,000 seeds missed 11%.
- **The rule now:** a case may say `"seed": "random"`, and `play-bring-two` does. Other cases keep their fixed seed, which their look-for
  lines depend on.
- **Saved games still replay,** since each keeps its seed. Going back to a turn keeps its dice, so two moves compare under the same luck.

## 074 · The turn log says Hit for a move that could have missed

Asked for by the owner, 2027-01-01. A target of a move that rolled for accuracy reads "Hit" with what it did, beside the "Missed" there
already was. A move that can't miss says nothing. The recorder marks the roll, so the page needs no rule of its own.

## 075 · Reroll rolls new dice too

Decided by the owner, 2027-01-01: "a reroll should affect miss hit". Replaces 050's "the dice stay".

- **A reroll is MCTS's choice drawn again, and new dice** for hits, crits and damage. What I chose and what it thought stay.
- **It is never greyed out** for want of a second choice: with one, the dice still change.
- **Under the draws it counts the dice:** for each move that can miss, how often it hit, of the times it was used on that target. A move not
  used (its user fainted or flinched, or MCTS chose another) isn't counted.
- **Back keeps the turn's first dice,** so two of my moves still compare under the same luck.
- **The last turn rerolled is replaced,** not set aside, or the log would gain a line each press. What came after an earlier turn is set
  aside as before, and so is the turn that ended a game.
- **Saved games replay from each turn's own seed,** which every saved game already holds.
- **The draw is fair:** a 56% choice came up 7 times running (about 1 in 60), and over 5,000 games it came up 56.1% of the time. The log now
  says when it is the same choice again.

## 076 · The closed sheet's Best four judges by short real searches, and shows from 15 seconds

Decided by the owner, 2027-01-01: bring 071's judging to ★ Best four (035), "15 s minimum and keep going if we have more time".

- **What was wrong.** As in 071, quick games mostly use each Pokémon's strongest attack. On `play-closed-leads` they said +0.54 for me;
  short searches say about +0.15.
- **The rule now** (`preview.rs`, `grow`): 32,400 pairings are too many, so 40,000 quick games choose 10 brings a side, and their pairings get
  1,000 iterations. Then every other bring gets 300 against the other side's likeliest three, and up to five a side that do better join. It goes
  round again, with the likeliest six a side searched for 3,000 iterations, then 10,000 and 30,000.
- **Results show from 15 s,** once every bring has been tried, and go on improving to 90 s.
- **Is the choice better?** Six matchups, new (1,250 searches, about 15 s) against old (30 s), seats swapped, each bring drawn from its mix:
  - games by 1,000-iteration searches: new 645, old 552;
  - games by 4,000-iteration searches, two runs: new 978, old 932, which could be luck.

  So it is ahead, but by little: about 51% to 54%. Two a side the same change won 58%.
- **MCTS's own four vs Engine is unchanged,** and so are its saved games.

## 077 · A watched game knows my four, and its matrix squares open too

Asked for by the owner, 2027-01-01: "MCTS from my perspective should know my team and my moves, the switches should be to specific
Pokémon", and a click on a square "I was expecting a pop up".

- **What was wrong.** The four I picked at team preview set only my leads. MCTS played my team file's order for the back two, and showed
  them as "?", so it could weigh a switch to one I hadn't brought.
- **The rule now:** my four go with the leads, and their back ones are never guesses. Picking them is still optional; Start says
  what it gives. If I lead with one that isn't in my four, who stayed home isn't known, so both are "?" again.
- **Their back two stay "?"** until seen, in the matrix as before.
- **The squares open** (049 had left watched games out, as their sets are guesses). Each game draws their sets, as the search does, and the
  pop-up names the Pokémon that are guesses.

## 078 · Recoil doesn't knock out one of theirs until I say so

- **What went wrong.** The owner's Skarmory was at 13% and used Brave Bird. The logger fainted it from recoil; in the real game it lived.
  Its HP on a closed sheet is a guess (142, where it could be 140 to 172), and 13% is rounded, so the HP it had left was off by a few
  points. Recoil came to about the same few points.
- **The rule now:** when a move of theirs would leave its own user at 0 (recoil, Life Orb, Rough Skin), the line doesn't log yet. Its name goes
  in the box, and I type what % it has left, or `ko`.
- **Or say it up front:** who moved, named again after its targets, takes an HP of its own: `skarmory brave bird kingambit 147 skarmory 1`.
  This works for mine too, in exact HP.
- **Mine is never asked about:** its HP is known exactly.
- **It asks for every such faint,** also one no HP in range could survive; then the answer is `ko`. A line already logged isn't asked
  about again when the lines change order.

## 079 · The closed sheet's Best four starts by itself

Asked for by the owner, 2027-01-01: "the best four should start as soon as I am done with inputting opp team".

- **The rule now:** the search starts when all six of theirs are in: the sixth is picked, a saved team is loaded, or the page opens with six.
  Changing one of theirs stops it, and it starts again when the sixth is back.
- **The button stays** for searching with only four or five in, and for a new game against the same six, where it doesn't start by itself: I'm
  usually about to put in another team.

## 080 · Good as Gold, Cursed Body and Body Slam do what they say

Approved by the owner, 2027-01-01, as the first step of 051.

- **What was wrong.** Good as Gold and Cursed Body were on the list of abilities with no effect, a list written when the engine had few
  status moves, and Body Slam had no paralysis. Nothing refused them, so MCTS taunted and paralyzed Gholdengo.
- **Good as Gold is one rule,** `decisions.good_as_gold`, asked at the immunity stage, and by Perish Song and Heal Bell, which reach Pokémon
  they aren't aimed at. As in Showdown it keeps off an ally's help too.
- **Cursed Body draws its 30% for each hit** until a move is disabled, and not when the attacker has fainted or already has one disabled.
- **The list of abilities with no effect still holds four that have one:** Pressure, Quick Feet, Merciless and Anger Point. The table says so now.

## 081 · 88 more moves, and powder does nothing to a Grass type

The second step of 051, approved by the owner, 2027-01-01.

- **The entries come from Showdown's own definitions,** by script, so no chance or stage is typed by hand.
- **What was wrong:** nothing kept powder off Grass types or Overcoat. Sleep Powder put Rillaboom (47.5% of teams) to sleep 81 times in 100.
- **Also wrong:** a Substitute swallowed the user's own boost (Meteor Mash, Fiery Dance, now Flame Charge). Showdown lets it happen.
- **A test now holds the table to each move's description,** so a move can't sit there without the chance it promises, as Body Slam did.

## 082 · Moves that knock out their user, and no more draws

The third step of 051, approved by the owner, 2027-01-01.

- **Added:** Final Gambit, Explosion, Self-Destruct, Misty Explosion, Memento and Healing Wish, in both engines. Damp now works.
- **If both sides' last Pokémon faint, the side whose Pokémon fainted last wins.** That is Showdown's rule; the engine called it a draw.
  So Explosion loses that trade, and Brave Bird's recoil wins it.
- **This reaches older moves too:** recoil, Life Orb, Rocky Helmet, sandstorm and Perish Song can all end a game this way.

## 083 · Moves one Pokémon is built on, and borrowed abilities are given back

The last step of 051, approved by the owner, 2027-01-01.

- **Added:** 27 moves, among them Glaive Rush, Double Shock, Gigaton Hammer, Revival Blessing and Doodle, and Morpeko's Hunger
  Switch, in both engines. The spec lists them all.
- **An ability taken by Trace, Skill Swap or Doodle goes when its holder leaves the field.** The engine had kept it for the whole
  game, so Trace copied only once.
- **Who comes in is always offered.** Shed Tail, Baton Pass and Chilly Reception had offered only the first on the bench, to the
  player and to the search.

## 084 · What the engine doesn't have is logged as doing nothing, plus what I saw

Asked for by the owner, 2027-01-01.

- **The rule now:** a move the engine doesn't have, or one I say failed, does nothing in the engine; the HP, status, item and field I type
  after it are what happened. Before, the line was refused, and I logged some other move in its place.
- **Any item can be typed for any Pokémon,** and a word that can't be read is a warning, not a stop.
- **The teams I enter are kept in `teams/regmd/entered/` and committed.** They stay out of vs Engine and the usage data, since their sets
  are only what was seen.

## 085 · Moves that read the situation, and what happened this turn

The first of three steps of 053, approved by the owner, 2027-01-01.

- **Added:** 44 moves, among them Counter, Curse, Round, Electro Ball and Avalanche, and the abilities Cloud Nine, Soundproof,
  Plus and Minus, in both engines. The spec lists them all.
- **Each Pokémon now carries what happened to it this turn:** who hit it and how hard, and whether its stages rose or fell. It is
  forgotten as the turn ends, so neither a saved game nor the search's memory holds it.
- **Under Cloud Nine the weather counts down but does nothing.**

## 086 · A real game's log takes a move aimed at its user's own ally

The owner lost to a Whimsicott that used Beat Up on its own Armarouge for Weak Armor, and couldn't log it, 2027-01-01.

- **Any single-target move can be logged at anyone else on the field.** The option list had offered foes only, or only the ally
  for moves like Heal Pulse.
- **MCTS doesn't weigh these plays** unless the ally gains from the hit (087). They would add a target to nearly every move.

## 087 · MCTS weighs hitting its own ally when the ally gains from it

Approved by the owner, 2027-01-01, after losing to that Beat Up.

- **Offered when** the hit raises the ally's stat (Weak Armor, Justified, Stamina, Thermal Exchange, Water Compaction) or sets off
  its Weakness Policy, and costs it no more than half the HP it has. Both sides get it, in play against the engine too.
- **Measured:** with Whimsicott and a Weakness Policy Armarouge in front of Charizard and Farigiraf, MCTS expects Beat Up on
  Armarouge 85 to 89% of the time (three seeds, 40,000 iterations); with a Sitrus Berry instead, under 1%. Random games run about
  2% slower.
- **Left out:** hitting an ally to feed Lightning Rod, Sap Sipper and the like, or to wake it up.

## 088 · Only a button goes back, and a Pokémon with no action isn't waited for

Asked for by the owner, 2027-01-01.

- **The rule now:** the Back button alone takes back a line, and a finished turn is asked about first. Before, Esc and ⌫ on an empty box did
  both, and Shift ← too: 35 of the 37 things taken back in the logs typed by hand came from Esc or ⌫. This replaces that part of 040 and 043.
- **A turn that closed itself opens from Add a line,** not from any letter (052).
- **A Tatsugiri that was inside Dondozo has no action that turn,** even once Dondozo is knocked out, so the log doesn't wait for it. What I type
  for it is kept as a note, and the engine never plays it.
- **One that has moved can still show an item or an ability.**

## 089 · Abilities, types, items and the field

The second of three steps of 053, approved by the owner, 2027-01-01.

- **Added:** 50 moves, among them Gravity, Sticky Web, Defog, Rapid Spin, Wish, Fling, Destiny Bond and Worry Seed, and the
  abilities Insomnia and Simple, in both engines. The spec lists them all.
- **Gravity, Magic Room and Wonder Room mark each Pokémon on the field.** A rule about one Pokémon then needs only that Pokémon.
- **Attract works unless the species rule it out.** A team doesn't give genders, so only species with one gender, or none, can fail it.
- **Pollen Puff is offered at an ally,** to the player and to MCTS, since healing one is half of what it is for.

## 090 · New turn rules, and every move a Pokémon can learn is modeled

The last of three steps of 053, approved by the owner, 2027-01-01.

- **Added:** 21 moves, among them Outrage, Fly, Future Sight, Focus Punch, Sleep Talk, Transform and Fissure, in both engines. The
  spec lists them all. No learnable move is refused any more.
- **PP now runs out.** A move with none left can't be chosen; the engine had let it go on. With nothing to choose a Pokémon uses
  Struggle.
- **Outrage and its like ask for no target.** The engine picks a foe at random. In a real game's log you say whom it hit.
- **A game that reaches the 100-turn limit is saved, as a draw.** It had been refused for having no winner.

## 091 · Ditto's Imposter

Asked for by the owner, 2027-01-01: "Next let's model ditto".

- **Added:** Imposter, in both engines. Ditto comes in as the foe across from it, which here is the one drawn in the same column.
- **On a closed sheet:** my Ditto shows me what theirs knows. So any move that one could learn can be logged for my Ditto, and it
  goes on that one's sheet. Their Ditto is offered my own Pokémon's moves. Neither one's Speed or damage is used as a clue, since
  they aren't Ditto's.

## 092 · An item shown after its hit is heard, and the board says what lasts on each Pokémon

The owner, 2027-01-02: "I don't think we've modeled red card?" It was; the log couldn't be told of it in time.

- **Red Card or Eject Button typed on a line of its own plays the hit again with it,** and asks who came in. Before, a Pokémon nobody had
  named took the place of the one sent out, and the log never asked.
- **The HP typed for one that the hit sent out is its own** (Eject Button, Dragon Tail). It had gone to whoever came in.
- **What lasts on a Pokémon is a tag on the board:** Taunt, Encore, confusion and the rest, from the one list `labels.EFFECT_NAMES`. Turns left
  show only where both players can count them, so confusion has no number.
- **One the engine had fainted but I say survived keeps what lasted on it** (`told.keep_lasting`). The faint had cleared it for good.
- **Red Card works on an ally too,** and a hit boosted by Sheer Force sets off neither item, as in Showdown.

## 093 · Their six are picked from the whole list, and turns alternate in shade

Asked for by the owner, 2027-01-02: "sometimes I don't know the Pokémon but only the typing, and I want to scroll the list".

- **The picker lists everyone who fits,** and scrolls. It had shown twelve at most, and nothing until twelve or fewer fit.
- **Both sixes show only picture, name and types while I enter theirs,** to make room. Items, abilities and moves show once the sixth is in.
- **The whole screen alternates a darker and a lighter background,** by the open turn's number, and so does each turn in the log, so a turn keeps its shade when it closes.
- **Who came in for a knocked-out Pokémon is shown with the next turn,** in the log, the question and a replay. Saved games keep it where it was.
