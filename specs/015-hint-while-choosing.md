# 015 A hint while I choose: MCTS's best play for me, and its score on each of my moves

Depends on 011 (play against the engine) and 013 (the turn panel over the field). Playing against the engine, I can
ask for a **hint** at any point while I choose a turn. The hint reads the engine's running search without stopping or
changing it, and shows:
- what MCTS would play in my seat: its mix for my side;
- the best reply it found to its own mix;
- a share and a score on each of my move, target and switch buttons.

It shows nothing until I ask, never ticks, and never shows the engine's own options. The owner's picks, 2026-12-01:
- **when:** on demand while choosing, not only after lock-in;
- **what "best" means:** both kinds (below);
- **unsearched moves:** marked as such, not searched.

## Why

**The search already rates my side, but I only see it after it's too late to use.**
- Both sides choose at once, so the engine's search keeps a mix for Player 1 as well as for itself. It also scores
  each of my pairs against its own mix.
- Today, all of that shows only after lock-in, as one line in "What MCTS was thinking": "Your pick scores +0.37
  against its mix; the best reply it found for you, …, scores +0.37."
- One line after the fact can't show how MCTS rates each of my moves, or what it would do in my seat, while I can
  still act on it.

**I can't judge the engine's evaluation without seeing it on my own moves.**
- I beat the engine in most games (measured 2026-11-30). When I win, I want to know which it was: MCTS rated my move
  highly and misplayed, or it never rated my move at all.
- Its scores on my own options, on the turn, are the most direct check a person has of "does the search understand
  this position?". That is the point of the browser tools (constitution, "What the project is for").

**"Best" means two things when both sides move at once, and they differ.** Measured at 4,000 iterations in this
spec's case `play-hint`:

| | Turn 1 | Turn 2 |
|---|---|---|
| MCTS's top pick for me (its mix for my side) | Fake Out → Charizard + Protect, 37% | ⇄ Basculegion Male + Weather Ball → Farigiraf, 43% |
| That pick's score against its mix | +0.37 | +0.03 |
| The best reply to its mix | the same pair, +0.37 | ⇄ Basculegion Male + ⇄ Archaludon, +0.15, at 14% of its mix for me |

- **Its mix for me** is what it would play in my seat. It is hard to exploit, because the engine draws its own play
  from a mix too.
- **The best reply** is what scores most against what the engine might do this turn.
- Showing only one hides the other.

**Most of my menu isn't searched, and the hint must say so rather than guess.**
- In `play-hint`, the search scores 18 of my 158 legal pairs at turn 1 and 8 of 126 at turn 2. At the root it keeps
  only the top 2 attacks, Protect and the switches, and no status moves (011).
- At turn 1, Grimmsnarl's Light Screen, Reflect and Parting Shot, and Charizard's Weather Ball and Solar Beam, have
  no score. They already carry "not expected" (011), and they keep it.
- Searching them would change how the engine plays, which needs measuring first (§5). This spec doesn't search them.

**The search can be stopped, but it can't be read while it runs.** Its stop mode (decision 038) answers once, at the
end. A hint needs the result as it stands, with the search left running exactly as it was.

## Behaviour

**Asking for a hint**
- The turn panel (013) has a **Hint** button. Until I press it, the panel is as it is today, with no numbers.
- **Pressing Hint reads the engine's running search at that moment.** If the turn opened less than the floor (1 s)
  ago, the hint waits for the floor, as lock-in does.
- **The hint is a snapshot.** It doesn't update by itself. Pressing Hint again takes a newer one. It says once what
  it rests on: "as of 39k iterations · 4.2 s".
- **The search runs on after a hint.** The engine's thinking, its draw and its choice are exactly what they would
  have been without it.
- **Each turn starts without a hint.**

**What the hint shows**
- **"MCTS would play for you":** its top 3 pairs for my side as bars, each with its share of the mix and its score
  against the engine's mix. The bars use the explorer Matrix's compact labels, with Mega Evolution and a pivot's
  switch-in marked, so the panel stays inside the field.
- **The best reply to its mix** is the pair with the highest score. Its bar is tagged "★ best reply to its mix". If
  it isn't one of the top 3, it gets its own bar below them.
- **The value** of the position from my side, as the drawer gives it.
- **A share and a score on every button in the panel:**
  - **A move button:** its share is the total over every option it leads to (each target, each "Then send in"), with
    the Mega Evolve toggle as set. Its score is the best of them.
  - **A target button, a "Then send in" button and a switch button** each show their own option's numbers.
  - **An option the search didn't score** keeps its "not expected" tag and shows no numbers.
- **Once I've picked for one Pokémon,** the other one's numbers are for pairing with that pick. Its shares are taken
  only over the pairs that contain that pick, and its scores are the pairs'. "change" on the pick brings back the
  numbers for any pairing.
- **Once both are picked,** the summary line shows the pair's share and score, or "never searched".
- **Clicking a pair** under "MCTS would play for you" or "Best reply" fills in both picks, Mega Evolve included.
  Lock in stays mine to press.
- **The hint never shows the engine's own options or its mix.** Those stay hidden until lock-in (011).

**After lock-in**
- "What MCTS was thinking" is as in 011. Its "Your pick scores …" line uses the search's final numbers. These can
  differ from the hint's if the search ran on after the hint.
- **A turn where I used a hint** carries a "hint" tag on its line in the battle log, so a game says whether I had
  help.

**In a case,** where the iterations are fixed, the hint runs the case's fixed search. It reads "as of 4,000
iterations (this case fixes it)", and its numbers equal those the drawer shows after lock-in.

## Acceptance

### Cases

**`play-hint`**, a play case. It opens with `python3 -m champions play --case play-hint`. Seed 1, with the engine
fixed at 4,000 iterations.
- Player 1's team is `play-tour`'s six, without its edit, so Basculegion Male keeps Head Smash:

| Species | Ability | Item | Moves |
|---|---|---|---|
| Charizard | Blaze | Charizardite Y | Flamethrower, Protect, Weather Ball, Solar Beam |
| Grimmsnarl | Prankster | Light Clay | Light Screen, Reflect, Parting Shot, Fake Out |
| Pelipper | Drizzle | Focus Sash | Hurricane, Weather Ball, Tailwind, Wide Guard |
| Archaludon | Stalwart | Leftovers | Electro Shot, Protect, Draco Meteor, Snarl |
| Basculegion Male | Adaptability | Choice Scarf | Flip Turn, Protect, Psychic Fangs, Head Smash |
| Venusaur | Chlorophyll | Life Orb | Sludge Bomb, Protect, Sleep Powder, Giga Drain |

- Player 2 is JoeUX9 (`teams/meta/02-joeux9.json`). It brings Charizard and Farigiraf to lead, then Garchomp and
  Incineroar.
- **How the numbers were walked** (2026-12-01): the explorer's step (the Python engine) and the Rust search at
  4,000 iterations, with the explorer's root and search seed. Shares and scores are in the page's formats: a share
  under 10% to one decimal, scores to two decimals. The wording may follow the picked mock-up; the numbers may not.

1. Preview: bring Grimmsnarl, Charizard, Archaludon and Basculegion Male, in that order. Start.
   - The panel asks "What will Grimmsnarl do?" and has a Hint button.
   - No button shows a number.
2. Press Hint. It reads:
   - "as of 4,000 iterations (this case fixes it)", and value +0.32 from your side;
   - **MCTS would play for you:**
     - 37%, Grimmsnarl Fake Out → Charizard + Charizard Protect, +0.37, tagged "★ best reply to its mix";
     - 36%, Grimmsnarl Fake Out → Charizard + Charizard ⇄ Basculegion Male, +0.32;
     - 7.8%, Grimmsnarl Fake Out → Charizard + Charizard ⇄ Archaludon, +0.29.
3. Grimmsnarl's buttons:
   - **Fight:** Fake Out reads 90% · +0.37. Light Screen, Reflect and Parting Shot carry "not expected" and show no
     numbers.
   - **Switch:** Basculegion Male reads 9.4% · +0.33, and Archaludon 0.5% · −0.15.
   - Click Fake Out. The targets read → Charizard 88% · +0.37 and → Farigiraf 2.4% · +0.34. Click Charizard.
4. The panel asks "What will Charizard do?". Its numbers are now for pairing with Fake Out → Charizard:
   - **Fight:** Protect 42% · +0.37 and Flamethrower 1.9% · +0.21. Weather Ball and Solar Beam carry "not expected".
   - **Switch:** Basculegion Male 41% · +0.32, and Archaludon 8.9% · +0.29.
   - **Arm Mega Evolve:** Flamethrower reads 6.1% · +0.26, and Protect now carries "not expected".
   - Disarm Mega Evolve and click Protect.
5. The summary line reads "Grimmsnarl Fake Out → Charizard + Charizard Protect · 37% · +0.37". Lock in.
6. The card reads "MCTS: Charizard MEGA Flamethrower → Grimmsnarl + Farigiraf Thunderbolt → Charizard, drawn from
   its mix (79%)", the same as with no hint. The field plays these steps, in this order:
   - Player 2's Charizard Mega Evolves, and harsh sunlight starts (5 turns);
   - Charizard braces behind Protect;
   - Fake Out: Player 2's Charizard takes 24 (131/155) and flinches, then "can't use Flamethrower: flinch";
   - Thunderbolt turns to Charizard, which protects itself.

   "What MCTS was thinking" ends with "Your pick scores +0.37 against its mix; the best reply it found for you,
   Grimmsnarl Fake Out → Charizard + Charizard Protect, scores +0.37." The battle log's turn 1 carries "hint".
7. Turn 2: the panel shows no numbers. Press Hint:
   - value +0.06;
   - **MCTS would play for you:**
     - 43%, Grimmsnarl ⇄ Basculegion Male + Charizard Weather Ball → Farigiraf, +0.03;
     - 32%, Grimmsnarl ⇄ Basculegion Male + Charizard Protect, +0.05;
     - 14%, Grimmsnarl ⇄ Basculegion Male + Charizard ⇄ Archaludon, +0.15, tagged "★ best reply to its mix". This
       time the best reply isn't the top pick.
8. Turn 2's buttons:
   - **Grimmsnarl, Fight:** Light Screen, Reflect and Parting Shot, all "not expected". Fake Out isn't offered after
     the first turn (007).
   - **Grimmsnarl, Switch:** Basculegion Male 100% · +0.15, and Archaludon 0.2% · −0.27. Click Basculegion Male.
   - **Charizard, Fight,** now for pairing with it: Weather Ball 44% · +0.03 and Protect 32% · +0.05. Armed, Mega
     Weather Ball reads 10% · +0.12.
9. Disarm Mega Evolve and click "change" on Grimmsnarl's pick. Click the best-reply pair. The picks fill in:
   Grimmsnarl ⇄ Basculegion Male and Charizard ⇄ Archaludon, without Mega, and the summary reads "14% · +0.15".
   Nothing locks in until I press Lock in.

**A real game** (not a case: the numbers move with the clock).
- `python3 -m champions play mine.json --vs ayushxd`, using the owner's team (014). Bring any 4 and Start.
- Wait about 5 s and press Hint. It reads "as of" about 45k iterations and 5 s.
- Press Hint again a few seconds later: more iterations, and the shares may move.
- Lock in. The lock-in line reports more iterations than either hint: the search ran on.

### Automated

The gate runs these.
1. **A peek is exact.** A one-worker search peeked when it has done N iterations reports exactly what a fixed
   N-iteration search gives: the same rows, columns, mixes and matrix. Check several N and positions.
2. **A peek changes nothing.** A search peeked k times and then stopped at M iterations gives exactly what an
   unpeeked search stopped at M gives. Check k = 0, 1 and 5.
3. **The engine never sees the hint.** For one position and seed, lock-in gives the same mix, draw and choice with
   and without hints.
4. **The floor and the cap:**
   - a hint at 0 s waits for the floor;
   - a hint after the search stopped at its cap answers at once, with the final result, and lock-in then uses that
     same result;
   - a hint on a search that has been dropped is refused in 011's words ("that search has gone: open the turn
     again").
5. **The numbers follow the definitions** under Contracts:
   - an option has numbers exactly when it appears in one of the search's rows;
   - each option's share and score, before and after a partner pick;
   - the best reply, including a tie.
6. **In a case, the hint's numbers equal the lock-in drawer's.**
7. **The game record** keeps, for each turn, the iterations at which each hint was read. A record with hints still
   replays exactly (011's replay check).
8. **More than one worker:** a peek works and its numbers are well formed. Its exactness isn't checked, as in 011.

## Contracts

### Endpoint (on the explorer's server)

- **`POST /api/play/hint`** {`search`, `state`} reads the running search and leaves it running. It refuses a gone
  search or another position as `/api/play/lock` does. It replies with:
  - `iterations` and `seconds`: what the snapshot rests on;
  - `stopped_by`: "peek" for a running search, "cap" for one that already stopped at its cap, or "fixed" in a case;
  - `value`, from Player 1's side;
  - `rows`: every pair the search scored for me, each {`pick` (one option index per slot, into the turn's `menu`
    from `/api/play/think`), `p`, `score`}.

  The page works out the top 3, the best reply and every button's numbers from `rows`, as defined below.

### Definitions, given once

- **A pair's share** is its share of MCTS's mix for Player 1 (the search's row mix).
- **A pair's score** is its expected result against the engine's mix, from Player 1's side. It is the sum, over the
  engine's columns, of each column's share times that cell's mean. This is the explorer's Analyze score for a row.
- **An option's share** is the total share of the pairs it's in. After a partner pick, it is the total over the pairs
  that also hold that pick, divided by those pairs' total share.
- **An option's score** is the best score among those same pairs.
- **The best reply** is the pair with the highest score. A tie goes to the higher share, then to the search's row
  order.

### The Rust search's peek (an addition to 011's stop mode)

- **In stop mode, a line "peek" on standard input** makes the search write its result line at the next iteration
  boundary, then carry on. The line is today's result object, with `stopped_by` "peek".
- **With more than one worker,** each worker contributes its root at its own next boundary. The roots are summed in
  worker order, as for the final reply.
- **"stop" and the end of input** work as before, and the final reply is always the last line.
- **A peek after the search has ended** gets no new line. The caller reads the final reply instead.

### The game record (held by the page)

Each turn gains `hints`: the iterations at which each hint was read, or empty. Replay ignores it, because a hint
changes nothing.

### Docs

`docs/DECISIONS.md` gains entry 042, recording:
- the peek and its exactness;
- the two kinds of "best";
- the definitions above;
- that a hint is a snapshot, on request;
- that the engine's own options stay hidden until lock-in.

## Constraints

- **The engine never sees my pick or my hint (011).** A peek only reads. The engine's mix, draw and choice don't
  depend on whether, or when, I asked.
- **One copy of every rule (§1).** The scored options, the "not expected" tags and the legal pairs come from the
  server, which asks the engine. The page only adds up and compares numbers, as defined once under Contracts.
- **Deterministic (§3).** Hints don't change a game's record of choices and iterations, so a game with hints replays
  exactly.
- **Python is the reference (§2).** The peek is a new path in the Rust stop mode, as the stop is (011). Its exactness
  is a gate check.
- **No running numbers (owner, 2026-11-30).** A hint is a snapshot, taken only when I press Hint. It states its
  iterations and time once, and never ticks.
- **Design from static mock-ups first (§8).**
  - Make 2 or 3 static mock-ups of the turn panel with a hint, on `play-hint`'s turn-1 numbers, for the owner to pick
    from before anything is wired.
  - Build them from the real play page's modules, using the module bundle trick in `tools/play_poc/snapshot_play.py`,
    not re-drawn look-alikes.
  - The panel sits over the field (013), so a mock-up must leave the foes visible and clickable while aiming.
  - **The panel never outgrows the field.** It stays inside the field's box, which is a fixed height. In the rare case
    the hint still doesn't fit, the panel scrolls inside itself rather than being cut off at the top.
- **Reuse, don't redraw.**
  - The bars are the drawer's mix bars, and the pairs are drawn as the drawer and the log draw them.
  - Numbers use the explorer's share, score and value formats.
- **Never hide a number behind hover (§8).** Once a hint is shown, every number on a button is on the button.
- **Player 1 and Player 2 (§8).** "You" is Player 1, and the engine is Player 2, tagged MCTS.
- **The per-slot spike.** If the builder's branch has `--engine per-slot` (a Rust-only experiment, 2026-12-01), the
  hint must read it without error. No case checks its numbers. Under it, every move is searched, so nothing is "not
  expected", but a pair its root never tried has no score of its own. Record what the hint shows there under Gaps.

## Non-goals

- **Searching the moves the search leaves out,** for me or for the engine. The owner chose "not expected" over
  widening (2026-12-01). Widening my side changes the engine's play and is a measured follow-up (§5).
- **A second search just for me,** with every move, run beside the engine's.
- **Showing the engine's own options, mix or draw before lock-in.**
- **A hint for who comes in after a faint (013).** No search covers that choice.
- **A hint that updates by itself, or a "Hints on" setting for every turn.** See Open questions.
- **Explaining a score:** damage rolls, or which of the engine's columns a pair does well or badly against.
- **Hints in the explorer.** Its Analyze already shows both sides.

## Measures

| Measure | How | Expect about |
|---|---|---|
| Hint to reply, after the floor | press to reply, real game, 1 worker | under 50 ms (a stop takes 16 ms median, decision 038) |
| Search rate with a hint every second | iterations per second, against no hints | unchanged within noise, about 9,300/s |
| Pairs the hint scores out of my legal pairs | `play-hint` turns 1 and 2 | 18 of 158, then 8 of 126 |
| Turns where the best reply isn't the top pick | `play-hint`; a few games the owner plays | 1 of 2 in `play-hint`; record the games |
| The hint's top pick at 4k against 64k iterations | `play-hint` turn 1 | 37% Fake Out → Charizard + Protect at 4k; record 64k |
| The owner's results with and without hints | games played | record them; hint turns are tagged |

## Open questions

- **An option's score.** Default: the best of its pairs. The alternative is the share-weighted average of its pairs,
  which is steadier where a pair is rarely played.
  - At turn 1, Fake Out → Farigiraf's +0.34 comes from a pair MCTS plays 0.2% of the time. Its weighted average is
    +0.12.
  - For Fake Out → Charizard, the two read +0.37 and +0.33.
- **Numbers after a partner pick.** Default: for pairing with that pick, as under Behaviour. The alternative is to
  keep the numbers for any pairing.
- **Clicking a pair to fill in the picks.** Default: yes, and Lock in stays manual. The alternative is that the hint
  only shows the pair.
- **A hint every turn without pressing.** Default: no, I press Hint each turn. The alternative is a "Hints on" toggle
  that shows one at the floor every turn.
- **Where Hint lives in the panel.** Default: left to the mock-ups. One option is a third tab beside Fight and
  Switch; another is a button by Lock in.
- **Tagging the last-turn card too.** Default: the battle log only, one element per idea. The alternative is "You
  (with a hint)" on the card.
- **A hint before the floor.** Default: it waits for the floor (1 s). The alternative is to answer at once, with
  however few iterations the search has.
