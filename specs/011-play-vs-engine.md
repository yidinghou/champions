# 011 Play against the engine

Depends on 003, 004 and 009. It lets me play a whole game against the engine's search:
- load my team of 6 from a file and edit its moves;
- bring 4 at team preview;
- play each turn on the explorer's own field.

The engine thinks for exactly as long as I do. Spec 010's saved games are not needed. The battle screen was picked
from static mock-ups: `tools/play_poc/play.html`, picked on 2026-11-30.

## Why

**I want to know whether the search plays well, and the explorer can't tell me.** The explorer studies one position
with both sides searched. The tournament (010) pits the search against itself. Neither lets a person push on the
engine turn after turn, with the moves a person would actually pick, and see where it breaks.

**The engine expects only part of my menu, and nothing shows which part.**
- At the root, the search keeps for each Pokémon only its top 2 attacks, Protect and its switches, and no status
  moves (the explorer's root filter).
- In this spec's case `play-tour`, at turn 1:
  - **Player 1:** I have 158 legal joint picks, and the engine's search covers 18 of them. Grimmsnarl's Light
    Screen, Reflect and Parting Shot are outside the shortlist, and so are Charizard's Weather Ball and Solar Beam.
  - **Player 2:** the engine's own side keeps 23 options.
- A pick outside the shortlist is one the engine never searched. More thinking time can't fix that. Showing it is
  the point.

**The engine can think while I choose, but the search can't be stopped.**
- Both sides choose at the same time, so the engine never needs my pick, and its mix is valid whenever the search
  stops: the regret-matching average is kept up to date at every root visit.
- But a search today is one process that runs to its budget and reports only at the end. Nothing can stop it early,
  and killing it loses the result.

**The tree grows without limit.** Measured on the POC's position, on one thread:

| Iterations | Search time | Peak memory |
|---|---|---|
| 16,000 | 1.7 s | 315 MB |
| 64,000 | 6.9–7.2 s | 1,206 MB |

That is about 9,300 iterations per second and about 19 KB per iteration. A 60-second think would need about 10 GB,
and every extra worker grows its own tree.

**What the POC taught us** (owner's picks, 2026-11-30):
- **Of three mock-ups the owner picked B, a battle screen.** The other two were a play mode inside the explorer and a
  turn sheet with a coach.
- **Reuse the animation we already have.** The first B drew a stand-in field. It must be the explorer's own field and
  turn player (003).
- **No running counter while I choose.** A ticking "MCTS thinking · 9.8 s · 64k iterations · 1.21 GB" was
  distracting. The engine's time, iterations and memory appear once, after lock-in.
- **The labels can't say whether a choice Mega Evolves.** Two options that differ only by Mega Evolution look the
  same: "Charizard flamethrower->Grimmsnarl + Farigiraf switch to Garchomp" is both 5.5% and 1.3% of the engine's mix
  in `play-tour`. B had no Mega control at all, because its snapshot came from after both Megas.

## Behaviour

**My team**
- I start the game with my team file. A Team step shows my 6 as the explorer's board cards: ability, item, types,
  and a 2×2 grid of moves.
- I click a move, the sprite or the ability, and the set editor (004) opens on that slot. Done puts the change in a
  draft, and the changed parts get a dashed outline, as in 004.
- **Save to FILE** writes my 6 sets back into the file. **Discard** drops the draft. The file's other fields
  (name, bring, notes) are kept.
- A set the engine can't play blocks the next step, in 004's words ("ability not modeled: roughskin", "Garchomp
  can't learn Surf"). I can fix it in the editor without restarting.

**Team preview: bring 4 of 6**
- The Preview step shows both teams side by side. Mine is on the left; Player 2's is on the right, tagged MCTS,
  with its full sets, since nothing is hidden.
- I click my Pokémon in order: 1 and 2 lead, 3 and 4 wait. A number appears on each card. Clicking a numbered card
  takes its number away and renumbers the rest. The two I don't bring dim, with "not bringing".
- My file's `bring` list, if it has one, pre-fills the order.
- Player 2 brings the 4 its file lists, leads first, shown as "MCTS brings: …".
- **Start** is enabled at exactly 4. It plays the opening on the field.

**A turn**
- The field is the explorer's field. While I choose, it is parked at the current position, and ▶ replays the turn
  that got me here. It shows the position even when nothing happened on the way: a quiet opening has no steps.
- The command panel asks each of my active Pokémon in turn: "What will Grimmsnarl do?".
  - **Fight** has a button per move: name, type, PHY/SPE/STA and base power, and PP.
  - **Switch** has a button per bench Pokémon, with its HP.
  - A move that needs a target outlines the foes it can hit, on the field, and I click one. A U-turn-style move then
    asks "Then send in:".
  - **Mega Evolve** is a toggle on the panel, shown only for a Pokémon that can Mega Evolve this turn. Arming it marks
    my pick "(Mega)".
- **Not expected.** A move, target or switch that the engine's shortlist for me leaves out carries a dashed
  "not expected" tag. A move button has it when every option it leads to is left out, with the Mega Evolve toggle
  as it is set.
- My picks fold into a line under the panel, each with "change". **Lock in** is enabled when the picks are a legal
  pair. If they aren't, the panel says why in the engine's words ("Both can't switch to Archaludon").
- **While I choose, the engine shows nothing:** no clock, no counter, no mix. It started searching the moment the
  turn opened.

**Lock in**
- **The search stops** when I lock in. If that is under the floor (1 s), it runs on until the floor.
- **The engine draws its choice from its mix,** seeded, and the turn plays on the field with its step list, as in
  the explorer.
- **A card says what happened:**
  - "You:" and my picks; "MCTS:" and its picks, "drawn from its mix (60.7%)";
  - one line: "MCTS thought for 9.8 s · 91k iterations · 1.7 GB of tree", or "… stopped at its 2 GB cap after
    11.9 s" if it hit the cap first.
- **"What MCTS was thinking"** is a drawer, closed by default. It holds:
  - its value from my side;
  - its top 4 options as bars, with the one it played starred (added if it isn't in the top 4);
  - and one line: "Your pick scores +0.35 against its mix; the best reply it found for you, …, scores +0.40", or
    "Your pick wasn't on its shortlist for you, so it never searched it."
- **The battle log** keeps every turn folded to one line, which opens to its log.
- **The next turn's panel** comes up as soon as the turn is played, while the field may still be animating. The
  engine's next search starts then too.

**Fainting and the end**
- **When one of my Pokémon faints,** the first of my waiting Pokémon in bring order comes in: my number 3, then 4.
  The engine does the same. The Preview step says so under the numbers ("3 and 4 come in in this order"). Spec 013
  replaces this for my side: I choose.
- **When the game ends,** the card says "Player 1 wins" or "Player 2 wins". **Play again** goes back to Preview
  with the same teams and the next seed.

## Acceptance

### Cases

Both cases are play cases. They open with `python3 -m champions play --case NAME`, not the explorer.
- Each fixes the engine's thinking at 4,000 iterations, so every number is exact. The lock-in line then reads
  "MCTS thought for 4,000 iterations (this case fixes it)".
- Saving writes `.tmp/play/NAME.json`, never the case file.
- The walk used the seed rule under Contracts, the explorer's root filter and search seed, the Python engine for the
  turn, and the Rust search.

**`play-tour`**, seed 1:
- Player 1's team is LexiconVGC's six (`teams/meta/01-lexiconvgc.json`), in file order:

| Species | Ability | Item | Moves |
|---|---|---|---|
| Charizard | Blaze | Charizardite Y | Flamethrower, Protect, Weather Ball, Solar Beam |
| Grimmsnarl | Prankster | Light Clay | Light Screen, Reflect, Parting Shot, Fake Out |
| Pelipper | Drizzle | Focus Sash | Hurricane, Weather Ball, Tailwind, Wide Guard |
| Archaludon | Stalwart | Leftovers | Electro Shot, Protect, Draco Meteor, Snarl |
| Basculegion Male | Adaptability | Choice Scarf | Flip Turn, Protect, Psychic Fangs, Head Smash |
| Venusaur | Chlorophyll | Life Orb | Sludge Bomb, Protect, Sleep Powder, Giga Drain |

- Player 2 is JoeUX9 (`teams/meta/02-joeux9.json`), which brings Charizard, Farigiraf, Garchomp and Incineroar.

1. The Team step reads "Player 1 · LexiconVGC" over the six cards above, in that order.
2. Click "Head Smash" on Basculegion Male's card. The editor opens on Move 4.
   - Its browser lists moves the engine plays, most used first.
   - Last Respects, Wave Crash and Aqua Jet are behind "Show the N moves the engine can't simulate yet". They are
     its three most used moves (99.5%, 94% and 91%), and none is simulated.
   - Pick Double-Edge, then Done. The bar shows "Basculegion Male: Head Smash → Double-Edge", then Discard, then
     "Save to .tmp/play/play-tour.json".
   - Press Save. The bar reads "Saved to .tmp/play/play-tour.json". Reload the page: the card shows Double-Edge.
3. Next → Preview. Click Grimmsnarl, Charizard, Archaludon, Basculegion Male, in that order. They read 1–4.
   - Pelipper and Venusaur dim, reading "not bringing".
   - The right side reads "MCTS brings: Charizard and Farigiraf to lead, then Garchomp and Incineroar".
   - Start is enabled. Click Venusaur: Start stays enabled and nothing changes, since 4 are already numbered.
4. Start. The field shows Grimmsnarl and Charizard against Charizard and Farigiraf, with Archaludon, Basculegion Male,
   Garchomp and Incineroar on the benches. Nothing happens in the opening, and the field still shows the position.
5. The panel asks "What will Grimmsnarl do?".
   - Fight shows Light Screen, Reflect, Parting Shot and Fake Out. Light Screen, Reflect and Parting Shot carry
     "not expected"; Fake Out doesn't.
   - Switch shows Archaludon and Basculegion Male, neither tagged.
   - Click Fake Out: both foes are outlined on the field. Click Player 2's Charizard.
6. The panel asks "What will Charizard do?", with a Mega Evolve toggle.
   - Weather Ball and Solar Beam carry "not expected"; Flamethrower and Protect don't.
   - Arm Mega Evolve. Protect now carries "not expected" too, because the only Mega option the engine searched is
     Flamethrower → Farigiraf.
   - Click Flamethrower. The foes are outlined, and aiming at Charizard carries "not expected". Click Farigiraf.
   - The line reads "Grimmsnarl Fake Out → Charizard" and "Charizard (Mega) Flamethrower → Farigiraf", with no tag.
     Lock in.
7. The card reads:
   - "MCTS: Charizard (Mega) Flamethrower → Grimmsnarl + Farigiraf ⇄ Incineroar, drawn from its mix (60.7%)";
   - "MCTS thought for 4,000 iterations (this case fixes it)".

   The field plays these steps, in this order:
   - Incineroar comes in, and Intimidate lowers Grimmsnarl's and Charizard's Attack by 1;
   - Player 1's Charizard Mega Evolves into Charizard Mega Y, and harsh sunlight starts (5 turns);
   - Player 2's Charizard Mega Evolves;
   - Fake Out: Player 2's Charizard takes 16 (139/155) and flinches, then "can't use Flamethrower: flinch";
   - Flamethrower hits Incineroar for 69 (133/202).
8. Open "What MCTS was thinking". It shows:
   - value +0.32;
   - the bars 60.7% (starred), 26.9% "Charizard Flamethrower → Grimmsnarl + Farigiraf Protect", 5.5% and 1.3%. The
     last two both read "Flamethrower → Grimmsnarl + Farigiraf ⇄ Garchomp", one with "(Mega)";
   - "Your pick scores +0.35 against its mix; the best reply it found for you, Grimmsnarl ⇄ Basculegion Male +
     Charizard ⇄ Archaludon, scores +0.40."
9. The panel for turn 2 asks for Grimmsnarl, and Charizard no longer has a Mega Evolve toggle. The battle log reads
   "Turn 1 · Grimmsnarl Fake Out → Charizard + Charizard (Mega) Flamethrower → Farigiraf · vs · …".

**`play-back-order`**, seed 1:
- The teams are the same as `play-tour`'s, without the edit.
- Grimmsnarl starts at 1 HP. That uses a case-only `hp` field; a team file never has one.

1. Preview: bring Grimmsnarl, Charizard, Archaludon, Basculegion Male. Under the numbers it reads "3 and 4 come in
   in this order".
2. Turn 1: pick Grimmsnarl Light Screen (carrying "not expected") and Charizard Protect, without Mega. Lock in.
   - The card reads "MCTS: Charizard (Mega) Flamethrower → Grimmsnarl + Farigiraf Thunderbolt → Grimmsnarl, drawn
     from its mix (39.8%)".
   - The field plays:
     - Player 2's Charizard Mega Evolves, and harsh sunlight starts;
     - Charizard braces behind Protect;
     - Light Screen goes up on Player 1's side for 8 turns;
     - Flamethrower: Grimmsnarl takes 1 (0/202) and faints;
     - Thunderbolt turns to Charizard, which protects itself;
     - Archaludon is sent out, the number 3, not Basculegion Male.
3. "What MCTS was thinking" ends with "Your pick wasn't on its shortlist for you, so it never searched it." Its top
   bar is 39.8%, starred, and the value is +0.15.
4. Play again → Preview. Swap 3 and 4, and replay the same picks. Basculegion Male comes in instead.
   - The engine's draw may differ, because the team order changes the position.
   - The builder walks this line and writes the exact text.

How these were walked:
- Through the explorer's own step call (the Python engine) and the Rust search at 4,000 iterations, with search
  seed 1 and the explorer's root.
- The engine's draw, the turn's luck seed and the shortlist tags are as defined under Contracts.
- The labels above are the page's (species names, "(Mega)", ⇄ for a switch), not the solver's text labels.

### Automated

The gate runs these.
- **The stop is exact.** A one-worker search stopped after it reports N iterations gives exactly what a fixed
  N-iteration search gives: the same rows, columns, mixes and matrix. Check several N and positions.
- **The floor and the cap:**
  - a lock-in at 0 s still searches for at least the floor;
  - a search left running stops itself at the node cap, and its process memory stays under the cap plus a small
    margin;
  - a lock-in after the cap answers at once.
- **The engine never sees my pick.** For one stopped search, locking in two different picks gives the same engine
  choice and the same mix.
- **The draw follows the seed rule.** A known mix and seed give a known column. Seed 1, turn 1 draws 0.5812.
- **Legality comes from the engine:**
  - the menu the page gets equals the solver's per-slot choices;
  - the legal pairs equal the engine's joint actions;
  - Mega Evolve is offered exactly when the engine allows it, and the pair rule allows only one per side per turn;
  - a pick outside them is refused with 400.
- **Shortlist tags:** "expected" is true exactly for the choices that appear in the search's rows for Player 1.
- **Save:**
  - round-trips;
  - keeps every other field and the key order;
  - refuses with 004's messages;
  - writes only the file named on the command line, or the case's `.tmp/play/` file, and never a path from the
    request;
  - leaves the file whole if writing fails.
- **Bring:**
  - exactly 4 distinct Pokémon from the 6, leads first;
  - a team file with fewer than 4 Pokémon, or more than 6, is refused when the command starts, naming the file.
- **Replays.** A finished game's record (seed, both teams and brings, per turn: both sides' choices and the
  iterations each search reached) replays to the same turns, and reruns each search to the same mix.
- **Errors (§7):**
  - an unknown species or move in the team file opens the Team step with the problem shown, not a crash;
  - `--vs` naming no team lists the teams there are;
  - `explore --case play-tour` says "play-tour is a play case: open it with champions play --case play-tour".

## Contracts

### Commands

- `python3 -m champions play TEAM.json [--vs NAME|FILE] [--seed N] [--floor SECONDS] [--cap-mb MB] [--workers N]
  [--port N] [--no-open]` builds the Rust binary, as the explorer does, then serves the play page and opens it.
  - `--vs` takes a team in `teams/meta/` by file stem, with or without its number (`02-joeux9`, `joeux9`), or a
    path. Without it, the seed draws one from `teams/meta/`.
  - The defaults are seed 1, floor 1 s, cap 2,000 MB per worker, 1 worker, and port 8003.
- `python3 -m champions play --case NAME` opens a play case.
- **One server (§8):** the play page is a route on the explorer's server, `/play`. It is not a second server.

### The team file

The team file has the same shape as `teams/meta/*.json` (010):
- `name`;
- `team`: 4 to 6 sets, each {`species`, `ability`, `item`, `nature`, `sp`, `moves`}, as in 004;
- `bring`, optional: 4 species, leads first;
- any other fields, which play ignores and keeps.

Save rewrites `team` only.

### The play case (`cases/NAME.json`)

A play case holds:
- `mode`: "play";
- `title`, `look_for`, `seed`;
- `team`: inline sets, which may carry a case-only `hp`;
- `vs`: a team name;
- `think_iterations`: the engine's fixed iteration count, which replaces the floor and the cap.

### Seeds, defined once

- **Turn t of a game with seed S uses seed `S × 100 + t`.** That seed drives the turn's luck and the engine's draw.
- **The draw** is the first random number of Python's `random.Random` seeded with it. The engine plays the first of
  its columns whose running total of the mix passes that number, in the search's column order.
- **The search's own seed** is the explorer's Analyze seed.

### Endpoints (on the explorer's server)

- **`GET /play`** serves the page, with its start-up data:
  - the team (`path`, `name`, `sets`, `bring`);
  - `vs` (`name`, `sets`, `bring`);
  - `seed`;
  - `think` (`floor`, `cap_mb`, `workers`, `iterations` or null);
  - the catalog, sprites, type icons and stat labels, as the explorer's page has them.
- **`POST /api/play/check`** {`sets`} replies {`problems`}, in 004's words. The Team step and Save use it.
- **`POST /api/play/save`** {`sets`} writes the file and replies {`saved`: path}, or 400 with the problem.
- **`POST /api/play/start`** {`bring`: 4 indexes into my sets, leads first} returns State 0 in 002's shape, with the
  opening's steps (003). The engine's 4 are its `bring`.
- **`POST /api/play/think`** {`state`} starts the engine's search on that state and replies at once with:
  - `search`, an id;
  - `menu`: per active slot of mine, its options, each {`choice`, `view` (002's slot view, plus `pivot` and `mega`),
    `expected`};
  - `pairs`: the legal joint picks, as option indexes per slot.
- **`POST /api/play/lock`** {`search`, `state`, `row`: my choices} first refuses a pick not in `pairs`. It then
  stops the search (after the floor), draws the engine's choice and plays the turn with the turn's seed. It replies
  with 002's step reply plus:
  - `engine` {`choices`, `view`, `p`};
  - `thought` {`seconds`, `iterations`, `tree_mb`, `stopped_by`}, where `stopped_by` is "you", "cap" or "fixed";
  - `reveal` {`value`, `options` (the top 4 by share, plus the one played, each with `p`), `yours` ({`score`} or
    null if not expected), `best` {`choices`, `view`, `score`}}.
- **A search's life:** the server holds running searches by id and nothing else. A search is dropped when it is
  locked, when the page starts another, or 10 minutes after it stopped.

### The Rust search's stop mode (an addition to 009's `mcts` command)

- **An input item may set `until_stopped`, with `max_nodes`.**
  - The search starts as soon as the item's line is read. It ends at the next iteration after stdin gives a line
    "stop" or reaches EOF, or when a worker reaches `max_nodes`, or when the time `budget` (120 s at most here) runs
    out.
- **The reply** is today's result object, plus `stopped_by`: "stop", "nodes" or "budget".
- **Without `until_stopped`,** nothing changes: it reads stdin to EOF and replies as today.
- **`max_nodes`** comes from the cap and the measured bytes per node. The builder measures the bytes per node and
  writes the number down.

### The game record (held by the page)

The page holds the game record as data: seed, both teams and brings, and per turn both sides' choices, the
iterations each search reached, and the turn's seed. It is what the replay check uses.

## Constraints

- **One copy of every rule (§1).** The page works out no battle rule. Legal choices, legal pairs, Mega Evolution,
  the shortlist tags, set legality and who comes in after a faint all come from the server, which asks the engine.
- **The engine never sees my pick.** Its mix is final before the lock request's `row` is read. The draw uses only
  its mix and the turn's seed.
- **Deterministic (§3).** A real game's searches stop on my clock, so the record keeps the iterations each one
  reached, and a replay reruns them at that count, which is exact (009). A case fixes the count.
- **Python is the reference (§2).** The turn plays through the explorer's step (the Python engine and its recorder).
  The stop mode is a new Rust path, and its exactness is a gate check.
- **The server holds running searches, and only those.** This is the one exception to "the explorer's server is
  stateless" (§8). The page still holds every state. Record it as a numbered decision in `docs/DECISIONS.md`.
- **Reuse, don't redraw.**
  - The field and turn player are 003's.
  - The cards and the set editor are 004's.
  - The chips and move drawing are 002's.
  - The battle screen is POC B's layout: field, command panel, battle log, and a drawer closed by default.
- **No running numbers while I choose** (owner, 2026-11-30). The engine's time, iterations and memory appear once,
  after lock-in.
- **New UI from static mock-ups first (§8).** The battle screen is picked. The Team step and the Preview step get 2–3
  static mock-ups each, on this spec's teams, for the owner to pick from before they're wired. Bring-4 should start
  from the live page's "click to number" (decision 029).
- **The field always shows the position.** The explorer's turn player prints "Nothing happened this turn." when a
  turn has no steps. Play must still draw the field: `play-tour`'s opening has none.
- **Save is safe.** It writes atomically, only to the one allowed path, and keeps the file's other fields.
- **Player 1 and Player 2 (§8).** I am Player 1, with the side tag "you". The engine is Player 2, tagged MCTS.

## Non-goals

- **Choosing who comes in after a faint.** The engine sends in the first waiting Pokémon, so in play that's bring
  order. A real choice needs an engine decision point with Rust parity, which is a later spec (my side: spec 013).
  The same goes for Eject Button (first bench); Red Card and Dragon Tail stay random.
- **The engine's own team preview.** It brings the 4 its file lists.
- **Hidden information.** The engine sees my sets and I see its, as in the explorer.
- **Undo, taking a turn back, branching.** That's the explorer's job.
- **A turn timer, two people playing, Showdown paste import.**
- **Opening a played game in the explorer.** That needs 010's saved-game file. See Open questions.
- **Exactness with more than one worker.** Each worker stops at its own count. The gate checks one worker only.

## Measures

| Measure | Expect about |
|---|---|
| Search rate, 1 worker | 9,300 iterations/s (64,000 in 6.9–7.2 s) |
| Tree memory | 19 KB per iteration; 315 MB at 16k, 1,206 MB at 64k (process peak) |
| Iterations at the 2,000 MB cap, 1 worker | about 105,000, reached after about 11–12 s |
| Lock-in to the turn's reply, after the floor | under 50 ms beyond the turn itself |
| A recorded turn through the explorer's step | about 1 ms (the POC played 704 in 0.8 s) |
| `play-tour` turn 1: my joint picks / on the engine's shortlist / the engine's options | 158 / 18 / 23 |
| `play-tour` turn 1: engine's top option's share at 4k vs 64k iterations | 60.7% at 4k; record the rest |
| Picks the engine never searched, over a few games I play | record it; it says how often the shortlist misses |

## Open questions

- **The command.** Default: `champions play`, serving the explorer's server. The alternative is a flag on
  `champions explore`.
- **The floor and the cap.** Default: 1 s and 2,000 MB per worker. Workers default to 1, so games replay exactly.
- **Draw or argmax.** Default: draw from the mix. A pure top pick can be exploited when both sides move at once.
- **The root filter.** Default: the explorer's, with no status moves at the root, so play and Analyze agree. The
  "not expected" tags make the gap visible. Widening the root, for example to the tournament's one status move, is
  a measured follow-up (§5).
- **The Team step editor.** Default: the full 004 editor, species included. The owner asked for moves; the
  alternative is moves only.
- **Remembering the last bring.** Default: no. The file's `bring` pre-fills the preview, and Save writes only `team`.
- **Downloading a game.** Default: once 010 is built, "Download game" writes 010's saved-game file, so the explorer
  can open it.
