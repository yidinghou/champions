# Specs

Each spec says **what** the work delivers and **why**, and how a person can watch it work. It does not say how to
build it. For each spec `NNN-name.md`, the builder writes a companion `NNN-name.build.md` beside it, holding the plan,
the tasks, the measures and any gaps, then builds; `docs/FOLLOW_ME.md` is the
loop for 001–010, and [docs/FOLLOW_ME_016.md](../docs/FOLLOW_ME_016.md) for 016–034, with the lessons learned and the
screenshots to take. Every spec obeys [constitution.md](constitution.md).

Specs contain no code. Contracts are described as data shapes and roles: which fields a request carries, what a
command-line flag does, what a file holds. Function and module names are the builder's choice, except where a spec
names a command, flag, endpoint, file or field, because other specs or the user depend on it.

"Today", "the original build" and "the audit" refer to the branch these specs were written from
(`explore/rust-engine` at `39bf69c`), never to your clone. A problem described as "today" is one the spec asks you
not to repeat.

**From 016 on, the specs build the MVP:** play against MCTS, and a real game, on one page at `/` (first built at `/new`). They start
from 015 and describe the final shape, folding in what a first build of the same work learned (`mvp/trim`), so
nothing is built only to be removed.

## Defaults

Every setting a person meets, what it is unless they change it, and why. A spec that adds or changes a default
updates its row here. The spec itself keeps the one sentence that says why.

| Setting | Default | Why | Spec |
|---|---|---|---|
| The engine, playing against you | The per-slot search, over every legal option, for both sides. It is the only engine in play. | Two 40-game screens against the joint search, at 20,000 iterations a decision, didn't show it losing. With seats swapped it was even, per-slot 19 and joint 20. With one team on both sides, per-slot won 26–12. | [016](016-one-engine.md) |
| What the engine plays | Its top pair. When other pairs have at least half its share, it draws among those, by share, with the turn's seed. | Drawing from the whole mix played pairs under 2% of it on 5 of 8 seeds. Solving the table exactly gave a pure answer in 1 of 24 runs, and chased noise in thin cells. | [016](016-one-engine.md) |
| A play case's search | 20,000 iterations a turn, fixed, so its look-for lines hold. | At 4,000 the per-slot search drew among its top 5 to 13 pairs. | [016](016-one-engine.md) |
| How long the engine thinks | At least 1 s (the floor), then until you lock in. Its search tree is capped at 2,000 MB, more than 30 s. It runs one tree. | A search stopped at N iterations is exactly an N-iteration search, so the record replays whenever you lock in. The floor gives a turn locked in at once a real search. | [011](011-play-vs-engine.md), [016](016-one-engine.md) |
| The hint | None on the page since c9f1e03: the Hint button and card went, and the live Matrix panel below the field shows that table (019). `POST /api/play/hint` still answers. | The owner, 2026-11-30: nothing unasked while I choose; then 2026-12-04, overriding it for the Matrix: "I can't see the MCTS matrix". | [015](015-hint-while-choosing.md), [016](016-one-engine.md), [019](019-play-page-new.md) |
| The engine's bring | A 30-second search at team preview, hidden from you until Start (`--preview 30`). Start stops it early and uses what it has. `--preview 0` brings the team file's four, shown. | In a 40-game screen, with seats swapped and both sides using the same search for their turns, the searched bring beat the team file's bring 26–14. | [017](017-preview-bring.md) |
| The live evaluation and the live Matrix | On. After the floor, the top bar and the turn's Matrix read the running search once a second, and the thinking line ticks the time and iterations. | The owner, 2026-12-02 and 2026-12-04, overriding "no running numbers" for these. A read costs 0.6 ms and changes nothing the engine does. | [019](019-play-page-new.md) |
| Saving a game | Every finished game, to `runs/play/`, which git ignores. | The owner, 2026-12-02: "when I beat the computer we should write the history". | [020](020-saved-games.md) |
| A surprise, in `champions games` | The value moved toward you by 0.3 or more over one turn. | The report's one flag. | [020](020-saved-games.md) |
| The mode | vs MCTS; the browser keeps the last choice. A real game is one I watch; a closed-sheet game is one I play. | Play as before unless I say it's a real game. | [021](021-real-game.md), [024](024-watched-game.md), [027](027-closed-sheet.md) |
| What a real game's record assumes | A chance I don't tell goes its likely way (50% or more happens), a damage roll is 93 and a 2–5 hit move hits 3 times. | The owner, 2026-12-04, chose the engine replaying the record, with anything not entered going the likely way. | [021](021-real-game.md) |
| Where a charge pending at the search's root is aimed | Drawn at random among the foes' slots, each iteration, when two foes stand. | The aim was chosen by the other side, unseen; there's nothing better to go on. | [022](022-hidden-charge-aim.md) |
| A set that misses a spread clue | Kept at 0.5% of its weight, not dropped. | A mistyped entry mustn't wipe out the guess for good; 0.5% is the weight an unlisted move already gets. | [028](028-spreads-from-play.md) |
| How MCTS sees the opponent's sets in a closed-sheet game | Each iteration draws them from the guess (pending the owner). | The owner, 2026-12-08, over the likeliest set only. In a 40-game screen at 10,000 iterations, seats swapped, every set hidden and drawn from usage, the draw lost 18–22 to the likeliest set, within noise; by the spec, that stops for the owner. | [029](029-search-draws-sets.md) |
| What a real game's card starts with | The engine's own outcome; anything on it can be set. | The owner, 2026-12-07: "set anything". | [023](023-real-game-cards.md) |
| Which usage source the engine's guesses use | Pikalytics, then MunchStats | MunchStats still showed Reg M-C on 2026-12-07. | [030](030-reg-md-data.md) |
| The move list for one of theirs, in a closed-sheet game | The top 6, and any other move at 5% or more; the rest by typing. | The owner, 2026-12-08: "maybe listing the top 6 or anything above 5%". | [027](027-closed-sheet.md) |
| A closed-sheet stand-in's item | None until one is seen, except a Mega Stone at 10% or more. | An item it doesn't have can't make the replay show recoil or healing nobody saw; the stone lets a Mega Evolution be logged. | [027](027-closed-sheet.md) |
| Their six at /closed-sheet | Empty (a case may fill them in), with the picker's list sorted by share of tournament teams. | The owner, 2026-12-08: "we don't know the opponent's pokemon ahead of time". | [033](033-closed-sheet-picker.md) |
| A closed sheet's lead search: their sets | Each one's likeliest set, the stand-in Start makes. | The owner, 2026-12-09, over drawing sets each iteration, which the preview search doesn't do. | [035](035-lead-search.md) |
| A closed sheet's lead search: how long | Shown from 15 seconds, then improving up to 90. | The owner, 2027-01-01: "15 s minimum and keep going if we have more time". | [035](035-lead-search.md) |
| The page's Look | Dusk; the browser keeps the last one picked. | The owner played every logged game on Dusk and made it the default on the 2026-12-29 walk. | [040](040-look-sheets-keylog.md) |
| The key and click log | On, to `runs/keys/`, one file per game. | What's never clicked is how later cuts are chosen. | [040](040-look-sheets-keylog.md) |

## Order

The explorer comes first, so every spec up to 015 has a place to be watched. From 016 on, the play page is that
place, and 019 removes the explorer.

| Spec | Title | Depends on |
|---|---|---|
| [001](001-tidy-base.md) | Tidy the base | — |
| [002](002-explorer-core.md) | Explorer core: study a position by hand | 001 |
| [003](003-how-we-got-here.md) | How we got here: Field animation, Path, weather and terrain | 002 |
| [004](004-set-editor.md) | Set editor and usage-drawn sets | 002 |
| [005](005-blocked-moves.md) | The solver knows which moves are blocked | 002 |
| [006](006-charge-moves.md) | Charge moves | 002, 003 |
| [007](007-fake-out-rule.md) | No Fake Out that can only fail | 002 |
| [008](008-rust-engine.md) | Rust engine, matching Python draw for draw | 006, 007 |
| [009](009-rust-search.md) | Rust search behind the explorer's Analyze | 008 |
| [010](010-tournaments-saved-games.md) | Tournaments and saved games in the explorer | 009 |
| [011](011-play-vs-engine.md) | Play against the engine | 003, 004, 009 |
| [012](012-common-sets.md) | Flare Blitz, Rough Skin and the common moves the engine already knows | 004, 008 |
| [013](013-choose-replacement.md) | I choose who comes in after a faint; the turn panel over the field | 011 |
| [014](014-knock-off-trick-unburden.md) | Knock Off, Trick, Unburden and the rest of the owner's sand team | 008, 012 |
| [015](015-hint-while-choosing.md) | A hint while I choose: MCTS's best play for me, and its score on each of my moves | 011, 013 |
| [016](016-one-engine.md) | One engine in play: it searches every move, slot by slot, and plays its top pair unless its search can't tell | 011, 015 |
| [017](017-preview-bring.md) | Team preview: the engine's bring stays hidden, and a minute of search chooses it | 011, 016 |
| [018](018-server-holds-the-game.md) | The server holds the game: a page only draws it and sends my picks | 011, 013, 016, 017 |
| [019](019-play-page-new.md) | The play page at /new, and the only page: the explorer, the old play page and the live tracker go | 011, 013, 016–018 |
| [020](020-saved-games.md) | Every game I play is saved, and a report lists where MCTS was surprised | 016–018 |
| [021](021-real-game.md) | A real game: after I lock in, I say what happened, in the order it happened | 013, 018–020 |
| [022](022-hidden-charge-aim.md) | Nobody sees where a charge is aimed: not MCTS, and not my record of a real game | 006, 016, 019, 021 |
| [023](023-real-game-cards.md) | A real game, one move at a time: who moved, what it used, and what I saw | 021 |
| [024](024-watched-game.md) | A real game is one I watch: two other players, no lock-in, HP in percent | 021, 023 |
| [025](025-turn-tabs.md) | A watched turn is logged in three tabs, and picked by typing a name | 023, 024 |
| [027](027-closed-sheet.md) | A closed-sheet game: my sets are known, the opponent's are guessed, and what they show is logged as it happens | 024, 025 |
| [028](028-spreads-from-play.md) | The guess at a spread learns from turn order and damage, and says why | 027 |
| [029](029-search-draws-sets.md) | In a closed-sheet game, MCTS draws the opponent's sets from the guess | 016, 027, 028 |
| [030](030-reg-md-data.md) | Regulation M-D: the data and the balance changes | 012, 021 |
| [031](031-reg-md-items.md) | Regulation M-D's held items | 014, 030 |
| [032](032-reg-md-meta.md) | Regulation M-D's common moves and abilities | 030, 031 |
| [033](033-closed-sheet-picker.md) | A closed sheet's opponent is picked by one search, by name or by the types I can see | 027 |
| [034](034-more-moves.md) | Stomping Tantrum, Triple Axel and the cheap moves left | 032 |
| [035](035-lead-search.md) | A closed sheet's start screen searches my best bring against their six | 017, 027, 033 |
| [036](036-commander.md) | Commander: Tatsugiri inside Dondozo, and Order Up | 032 |
| [037](037-backlog-moves.md) | The M-D moves and abilities left: Emergency Exit to Super Fang | 034, 036 |
| [038](038-entry-hazards.md) | Entry hazards: Toxic Debris, Toxic Spikes, Stealth Rock, Spikes and Mortal Spin | 037 |
| [040](040-look-sheets-keylog.md) | Looks (Dusk default), the sheet switch, saved teams, the key log, the new team preview and turn screen | 033, 035 |
| [041](041-play-animation.md) | How a played turn looks: attacks, Protect, statuses, weather and screens with their turns left; choosing by typing | 040 |
| [042](042-mechanics.md) | Mechanics I and II: Disguise, Aegislash, Ally Switch, Limber, Upper Hand, Psych Up, Illusion, the spread cut, a Mega's picture | 037, 038, 041 |
| [043](043-going-back.md) | Going back: a wrong lead, a wrong send-in, whose ability Trace copied; the game so far as a file | 024, 040, 042 |
| [044](044-line-order.md) | Lines in the order they happened: a late line finds its place, and I drag the rest | 024, 040, 043 |
| [045](045-simpler-turn-log.md) | A simpler turn log: who, the move, each target in a box of its side's colour | 041, 044 |
| [046](046-matrix-overlay.md) | The matrix over the whole screen | 040, 045 |
| [047](047-alphazero.md) | AlphaZero: a net trained by self-play guides the search | 016, 029 |
| [048](048-two-a-side.md) | Two against two, and a matrix I can page through | 016, 017, 046 |
| [049](049-play-on.md) | Click a square, and watch what tends to follow | 041, 046, 048 |
| [050](050-go-back.md) | Go back to a turn, or let MCTS choose again | 020, 040, 045 |
| [051](051-moves-not-modeled.md) | The moves and abilities still missing, and three that were wrong (Good as Gold, Cursed Body, Body Slam) | 037, 042 |
| [052](052-log-anything.md) | Log anything I saw, save their teams, and learn from the log | 027, 040, 044 |
| [053](053-the-rest-of-the-moves.md) | The rest of the moves | 051 |
| [054](054-entry-fixes.md) | Typing a turn: no turn for Tatsugiri, an item after its move, and only a button goes back | 036, 043, 044, 052 |
| [055](055-red-card-and-confusion.md) | Red Card said after its hit, and what lasts on a Pokémon on the board | 044, 054 |
| [056](056-their-six-list.md) | Their six from a list: everyone who fits a type, and it scrolls; turns told apart in the log | 033, 040 |

## Template

From spec 016 on, a spec fits on one page, about 60 lines. It has these sections, in this order. Leave a section out
only by writing "None".

1. **What.** What a person can do or see when it's done, in a few bullets.
2. **Why.** The problem, with the one or two numbers that show it.
3. **Default.** When the spec adds or changes a setting: the default, and the screen that chose it, in one sentence.
   The spec also updates the Defaults table above.
4. **Case.** The case's name and the command that opens it, and in a few bullets what to watch. The exact look-for
   lines, with their numbers, live in `cases/NAME.json`, not in the spec. The builder walks them before hand-off.
5. **Contracts.** Only what another spec or the user depends on: commands and flags, endpoints with their fields,
   and file formats.
6. **Non-goals.** What this spec deliberately leaves out.

Some things don't go in the spec:
- **Open questions** are asked of the owner before the spec is written. The spec records the answer.
- **Measures, the builder's automated checks and the plan** go in the build file.
- **Rules from the constitution** aren't repeated. Only an exception to one is written, under Why.

Specs 001–015 follow the longer template they were written with: Why, Behaviour, Acceptance, Contracts, Constraints,
Non-goals, Measures and Open questions.
