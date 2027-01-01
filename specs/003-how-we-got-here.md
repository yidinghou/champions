# 003 How we got here: Field animation, Path, weather and terrain

Depends on 002. It turns `/api/step`'s turn into a battle-screen animation and gives the page its Path. It draws
weather and terrain on the field. It also fixes where the turn recorder lives and what it sends. Spec 006 uses the
Field to show charge turns, and spec 010 replays whole saved games with it.

## Why

**A list of steps hides order and timing.** Reading "Garchomp used Earthquake … Rillaboom used Snarl" doesn't show
who moved first, who an Earthquake hit, or where the HP went. Playing the turn on a battle field shows all three. The
owner checks new mechanics by watching them, not by reading logs.

**The Path was too long.** The first Path was a continuous score line over a row of "State N" crumbs, with each
turn's pair written between them. A 20-turn saved game's Path ran to three lines. The owner wanted each state as one
discrete tile.

**Weather and terrain were invisible.** On 2026-11-27 the explorer showed no weather, terrain, Trick Room, Tailwind
or screens anywhere. The board's chips (002) fixed the list. The Field still drew a rainy turn the same as a clear
one, so a move that fails "since it is already raining" had nothing on screen to explain it.

**The audit found:**
- **The turn recorder lives in `engine/viewer/`,** a package named for the replay viewer it was extracted from. That
  viewer is gone.
- **It records fields nobody reads:**
  - on every frame: `raw` (the pending raw events), `mtype`, `category` and `spread`;
  - in every snapshot: `item_name`, `volatiles`, `stats` and `mega_used`.

  One turn of the tour case records 17 frames, about 40 KB.
- **It rereads `data/moves.json` from disk on every recorded turn.** That costs about 1.0 ms, more than half of a
  whole `/api/step` (about 1.8 ms).
- **The frames-to-steps conversion lives in the explorer's server:** about 120 lines of nested closures. That keeps
  an engine concern (which event belongs to which step) away from the engine, and saved games (010) need it too.
- **A known bug:** reopening the preview of a cell already played from this state drops the arena before the turn.
  No weather shows until step 1 is half done. The page rebuilds the turn from the stored state but leaves out
  `arena_before`, so the first frame has no arena to draw.
- **The weather-terrain case can't be walked through the Matrix.** Its lines 2 and 4–6 open cells where Electric
  Terrain, Sunny Day, Snowscape, Sandstorm or Rain Dance is used. Those moves are status moves, and the root filter
  keeps no status move except Protect. So State 0's Matrix has only 3 rows (Protect, or Dragon Claw at either foe,
  with Incineroar's Protect) and 2 columns (Pelipper's Surf or Protect, with Gyarados' Protect). The case's lines
  were true of `/api/step` called directly, which is how they were walked. See Open questions.

## Behaviour

**Arriving at a state by a turn**
- Above the board a card reads "How we got here · turn 2 from State 1". Under the title sit the pair that was played,
  "roll seed N" and **Re-roll this turn**, and at the bottom a collapsed "raw battle log".
- The card holds a battle field on the left and a list of the turn's steps on the right. They stack under 900px.
- A turn just played or re-rolled plays once by itself. Going back to that state later shows where the turn ended.
  A state I reached with "Go to" from the preview doesn't replay the roll I just watched.
- **Re-roll this turn** replays the same pair from the parent with a new seed. The state's analysis and children go,
  since they belonged to the old roll.
- A state reached by an edit has no card.

**The opening** (added 2026-11-29, decision 033)
- State 0 is reached the way every other state is: by something I can watch. Its card reads "How we got here · the
  leads", with the player and the raw battle log. It has no pair, no roll seed and no Re-roll.
- It starts on an empty field: no weather, every slot vacant (only its shadow shows) and every Pokémon on its bench.
- The first step brings all the leads of both sides in together, because the engine puts them all on the field before
  any ability starts. Then what their arrival sets off plays one step at a time, in the engine's order: abilities such
  as Intimidate and Drizzle, then the items they trigger. When two leads set the weather, the slower one acts last,
  so its weather stays.
- It plays once by itself when the page opens. Going back to State 0 shows where it ended. Its ends are named "Leads"
  and "State 0".
- It is not a state: there is nothing to choose before it, so the Path gets no tile for it.

**Watching the turn**
- The actives stand on the field: Player 2's on top, Player 1's below. The bench sits in the corners as mini sprites
  with HP strips: Player 2's top right, Player 1's bottom left.
- A move: its user glows and hops, then a comet in the move's type colour flies to each target and draws the wire
  behind it. The targets shake and flash, and numbers pop up over them ("−42", "−42 crit!", "Protected", "Immune",
  "+12"). HP bars drain, with a red lag bar trailing behind.
- A text box under the field narrates like the game: "3/7 Garchomp used Earthquake", "Player 2 withdrew Gyarados and
  sent in Salamence", "Venusaur is hurt by burn".
- Controls: ⏮ ◀◀ ▶/❚❚ ▶▶ ⏭, a scrub bar I can drag, "step k of n", and 0.5× / 1× / 2×. Space plays or pauses, ←
  steps back and → plays the next step. Clicking a step row plays only that step. The speed is remembered.
- The preview window (002) holds the same player. While it's open, the keys drive its player.

**Weather and terrain**
- **Rain:** the whole field takes an even blue tint, with faint raindrops in staggered rows over all of it.
- **Other weather:** harsh sunlight is red-orange suns, sandstorm burnt-orange wind lines, and snow icy-blue
  snowflakes.
- **Terrain:** a border pulses round the field.
- **Badges** on the left edge, halfway down, name each one with its turns left: "Rain · 5 left", "Electric Terrain ·
  5 left".
- **Changes:** a change shows on the step that makes it. On the last step, the end-of-turn countdown shows ("Harsh
  sunlight · 4 left").

**The Path**
- Across the top of the page, one tile per state on the line I'm on. Each tile is coloured by its score on the
  Matrix's red-to-green scale, with the score written in ("+.53", "−1"), and its name under it ("0", "1", "1′").
- The gap before a tile shows that turn's swing: a green ▲ toward Player 1 or a red ▼ toward Player 2, sized by how
  far it moved.
- Hovering a tile floats the state, its score and swing, and the pair (or the edit) that led to it, wired like a
  Matrix option. Clicking a tile goes there. Shift+← and Shift+→ go to the previous and next state; going forward
  plays its turn.

## Acceptance

### Cases

**`explorer-tour`** (spec 002 gives the teams and every line). This spec makes these lines true:
5. The preview's turn plays on the Field in 4 steps. (1) Earthquake: Dragonite 'Immune', Rillaboom −29 to −34, Pangoro
   −64 to −76. (2) Rillaboom's Snarl: Garchomp −12 to −15, Dragonite −11 to −13, with the note 'Garchomp (P1)'s Sp. Atk
   fell by 1 (stage -1)'. (3) Dragon Claw: Rillaboom −64 to −76. (4) Pangoro's Snarl: Garchomp −19 to −24, Dragonite
   −16 to −21. A crit is marked 'crit'. A missed target shows 'Missed'.
7. (its How-we-got-here sentence) Above the board: 'How we got here · turn 1 from State 0', the pair, the same 'roll
   seed' as the window, and 'Re-roll this turn'. The field shows where the turn ended; it doesn't replay the roll you
   just watched.
8. The Path has two tiles: '0', green with '+1', and '1', hatched with '?'. Under them: 'At State 1 · not analysed
   yet'. Hover tile 1: 'State 1', 'not analysed yet', 'How we got here · turn 1', each side's pair wired as in the
   Matrix popup, and 'you are here'. Hover tile 0: 'The start · leads', Garchomp and Dragonite vs Rillaboom and
   Pangoro. Press Analyze: tile 1 turns green with '+1', a small '·' sits in the gap before it (no swing), the line
   reads 'At State 1 · score for Player 1 +1.00 · no change on its turn', and Player 1 has 6 options again.
9. On State 1's field press ⏮, then ▶ (or Space).
   - Player 2 is on top (Rillaboom left, Pangoro right) and Player 1 below. The bench corners hold only their 'bench'
     labels.
   - The banner reads '1/4 Garchomp used Earthquake': Garchomp glows and hops, and a comet draws Earthquake to both
     foes and an arc to Dragonite. '−N' pops over each foe and 'Immune' over Dragonite. HP bars drain with a red lag
     bar.
   - After Rillaboom's Snarl, Player 1's plates show 'SpA −1'; after Pangoro's, 'SpA −2'. The last step's banner ends
     with 'STATE 1'.
   - The scrub bar has 4 equal segments: purple, red, purple, red. ← and → step back and forward, a step row plays
     only that step, and 0.5× / 1× / 2× change the speed.

How the tour's numbers were found: 400 rolls of that pair through the explorer's own step call. Every roll gave the
same 4 move steps, in the same speed order (Garchomp 102, Rillaboom 85, Dragonite 80, Pangoro 58), and nothing
fainted. Spec 004's line 10 adds a third Path tile, '1′', with its hover.

**`weather-terrain`**: "Weather and terrain on the field". Seed 1, no pre-played turns. These are its teams and lines
as the original branch had them; the builder writes the case from them, then rewrites it as below.

| Side | Species | Ability | Item | Moves |
|---|---|---|---|---|
| Player 1 | Garchomp | Sand Veil | — | Electric Terrain, Dragon Claw, Protect |
| Player 1 | Incineroar | Blaze | — | Sunny Day, Sandstorm, Snowscape, Protect |
| Player 2 | Pelipper | Drizzle | — | Protect, Surf |
| Player 2 | Gyarados | Intimidate | — | Rain Dance, Protect |

1. State 0: the opponent's Pelipper leads with Drizzle, so it is raining. Garchomp has Electric Terrain; Incineroar
   has Sunny Day, Sandstorm and Snowscape. Analyze.
2. Open a cell where Garchomp uses Electric Terrain and Incineroar uses Sunny Day. Before you press play, the field is
   tinted blue with faint raindrops, and the badge on its left edge says 'Rain · 5 left'.
3. Play it. On Electric Terrain's step a yellow border starts pulsing round the field and a second badge reads
   'Electric Terrain · 5 left'.
4. On Sunny Day's step the tint and icons turn to red-orange suns, and the badge reads 'Harsh sunlight'. Sunny Day is
   the turn's last step, so both badges count down on it: 'Harsh sunlight · 4 left' and 'Electric Terrain · 4 left'.
5. Try Snowscape (icy blue, snowflakes) and Sandstorm (burnt orange, wind lines) the same way. In the same turn a Rain
   Dance from Gyarados goes first and fails, since it is already raining.
6. Go to State 1 (sun, Electric Terrain) and open a cell where Gyarados uses Rain Dance: on its step the field turns
   back to rain, and the terrain border keeps pulsing ('3 left').

**What a walk through `/api/step` confirms.** Every arena in lines 2–6 is what the step reply carries, called
directly:
- the rain before the turn has 5 left;
- Electric Terrain's step has the terrain with 5 left;
- the last step has sun and the terrain at 4 left;
- Gyarados' Rain Dance fails with "can't use Rain Dance: already rain";
- from State 1, Rain Dance gives rain 4 left and the terrain 3 left;
- Sandstorm and Snowscape end the turn as "Sandstorm" and "Snow", 4 left.

**Two corrections:**
- **Line 5:** Rain Dance doesn't go first. It goes after Garchomp's Electric Terrain (speed 102 against Gyarados' 81)
  and before Incineroar's move.
- **Lines 2 and 4–6 ask for cells the Matrix doesn't have,** as Why explains. Only line 1 can be walked through the
  page today.

The builder rewrites the case (see Open questions) and walks it. It must still show each weather's look and the
terrain border, all reachable from Matrix cells.

Two lines this spec adds to `weather-terrain`. Both are reachable today and were walked through the step call:
7. State 0: open the cell where Garchomp uses Dragon Claw at Pelipper and Incineroar Protects, against Pelipper's Surf
   and Gyarados' Protect.
   - Before you press play, the whole field is tinted blue with faint raindrops, and the badge reads 'Rain · 5 left'.
   - The turn is 4 steps: Gyarados' and Incineroar's Protects, then Dragon Claw for 39–46 to Pelipper (of 135), then
     the rain-boosted Surf for 84–100 to Garchomp (of 183), 'Protected' on Incineroar and Gyarados.
   - On that last step the badge counts down to 'Rain · 4 left'.
8. Go to State 1 from that cell, click tile 0 on the Path, and open the same cell again. The window shows that roll
   with no new request. Before you press play, the field is already tinted blue and reads 'Rain · 5 left'. Today it
   shows no weather until step 1 is half done.

**`opening`**: "The opening: two Intimidates and two weather setters". Seed 1. Player 1 leads Arcanine and Gyarados,
both with Intimidate. Player 2 leads Pelipper (Drizzle) and Torkoal (Drought).
1. When the page opens, the card reads "How we got here · the leads" and plays by itself on an empty field, with all
   four Pokémon on the benches until they come in together.
2. Then, in order: Arcanine's Intimidate (Pelipper and Torkoal "Atk −1"), Gyarados' own Intimidate step (both
   "Atk −2"), the rain from Pelipper, and the sun from Torkoal, the slowest, which stays.
3. State 0 reads "Harsh sunlight 5 left" on the board, and Player 2's Pokémon show Atk −2. Play a cell and go back to
   tile 0: the card shows where the opening ended, and ▶ plays it again.

### Automated

The gate runs these. `TurnSteps` and the recorder's tests exist today; the rest are added.
- **The opening:** recording it gives the same battle and events as the engine's start; its first step is `leads`, from
  an empty field; two Intimidates, on one side or on both, are two steps with their own holders; of two weather leads
  the slower one's weather stays; and over 30 seeds its last step's board is State 0's.
- **A spread move** is one step naming every target and its outcome, the partner included: Surf into a Protecting
  Garchomp reads `protected` there and damage on the other two.
- **Burn** is its own `residual` step after the last move, for max HP ÷ 16, with `why` "burn".
- **Recoil:** Double-Edge's recoil goes in its move's `self` ("recoil"), not in a hit.
- **A KO:** the hit has `ko`, the next step is the `faint`, and the replacement's `switch` (with `replace`) comes
  later.
- **Intimidate after a switch-in** is one `ability` step right after the switch, naming its holder and both drops.
- **Fake Out's flinch** is a `cant` step ("flinch"), and the flinched Pokémon's move never appears.
- **Weather and terrain** show from the step that sets them, and both count down on the last step. Electric Terrain,
  Sandstorm, Dragon Claw and Rain Dance in one turn read (no weather, terrain 5), (sand, 5), (sand, 5), (rain, 4).
  `arena_before` is {weather: null, terrain: null} in clear weather.
- **Random games:** 30 seeds of the built-in teams, up to 10 turns each, random and greedy players, over 100 turns.
  In every turn each step changes HP only on Pokémon it names, and the last step's board equals `after` (less what
  only the card reads).
- **The recorder's frames:**
  - each turn ends on the engine's state;
  - a move frame names its targets and outcomes;
  - an action's events start on its move;
  - a crit shares its move's action;
  - a frame and a snapshot carry exactly the fields in Contracts, and no others.
- **The move data** is read from disk at most once per process, however many turns are recorded.

## Contracts

### The step contract (`steps` and `arena_before` in `/api/step`)

`steps` is the turn's animation steps, in order. Pokémon are [side, team index]. Every step has:
- `k`: its kind;
- `board`: the board right after the step, in 002's board shape, less `set`, `mega` and `effects` (only the card and
  the editor read them);
- `arena`: the weather and terrain at that moment.

| `k` | Also carries |
|---|---|
| `move` | `user`; `move` {`move` name, `type`, `cat`, `bp`}; `hits` [{`mon`, `out`: hit / protected / immune / missed / blocked / failed, `dmg`, and `heal`, `crit`, `ko`, `why` when they apply}]; `self` [{`dmg` or `heal`, `why`}] for recoil, an item or ability such as Life Orb, or drain; `notes` [text] |
| `leads` | `mons` (every lead of both sides, coming in together). It is the first step of the opening, and of nothing else |
| `switch` | `side`, `slot`, `out` (team index, or null when filling an empty slot), `in`, `replace` (it fills a fainted Pokémon's slot) |
| `ability` | `mon` (its holder), `ability`, `boosts` [[mon, stat, change]], `blocked` [mon] |
| `faint` | `mon` |
| `cant` | `mon`, `why` (flinch, asleep, frozen, paralyzed, …) |
| `residual` | `mon`, `dmg` or `heal`, `why` (burn, poison, the weather, an item, confusion) |
| `note` | `mon` or null, `text` (anything else: Mega Evolution, status, field effects, items) |

The rules the page relies on:
- **One step is one action.** A move gathers its damage, crits, KOs, recoil and notes. The faints it causes play as
  their own steps right after it.
- **HP lost or gained by a move's user** goes to `self` when a cause is pending (recoil, or an item or ability logged
  just before), or when the user isn't one of the hits. A heal with no cause is "drain".
- **An ability step names its holder,** the Pokémon the engine records as the source of the stat change (`by` on a
  switch-in ability's `boost` and `blocked` events). One holder's boosts and blocks merge into one step, which is how
  Intimidate draws one grey wire to both foes. Two holders make two steps, even with the same ability.
- **Outside a move,** a failure in an action is a `cant`. Damage or healing is a `residual`, and its `why` is, in
  order: the pending cause, the status (burn, or poison for both poison kinds), the weather, or "confusion".
- **Changes the turn's last event didn't show** (the end-of-turn countdown, for example) land on the last step.
  The last step's board is the turn's `after`.
- **An arena** is {`weather`: {`id`, `name`, `left`} or null, `terrain`: {`id`, `name`, `left`} or null}. `id` is the
  engine's (sun, rain, sand, snow; electric, grassy, misty, psychic). `name` comes from the engine's table ("Harsh
  sunlight", "Rain", "Sandstorm", "Snow", "Electric Terrain"). `left` is the turns left.
- **The state at the start of a battle** carries the opening as its `steps` and `arena_before`, with `before` the
  empty field.
- **`arena_before`** is the arena before the turn's first step. Every state the page keeps after a turn keeps it too,
  and every rebuild of that turn (a reopened preview, a revisit, a saved game's line) uses it.
- **The page computes no battle rule.** It tweens between the boards the server sent: the board before the turn,
  then each step's board.

### The turn recorder (by role)

It lives beside the engine, is named as a recorder, and is the one way to record a turn or a battle's opening.
- **It records the opening** of a battle from its teams and seed. The battle it returns is the one the engine's own
  start gives, event for event. The state before it is that battle's with every slot empty and no weather or terrain.
  Its first frame is the `start` event, with the leads on the field.
- **It plays one turn** of the given choices on a recording copy of the battle. The luck comes from a given seed,
  else a copy of the battle's own. It returns the battle after the turn, the frames, and each group's kind.
- **Groups:**
  - `start`;
  - `action`: a move and everything it causes, a Mega Evolution sharing its move's action;
  - `residual`: the end-of-turn effects;
  - `replace`: the replacements after a faint.
- **A frame** is {`kind`, `text` (the engine's own description of the event), `data`, `group`, `state`}. A move
  frame adds `targets` [{`mon`, `outcome`}] and `rolled`, whether it rolled for accuracy (074). A closing `turn_end` frame is added only when the turn changed something
  no event showed.
- **A frame's state:**
  - each side's active slots and team;
  - per Pokémon: `ref`, `species`, `types`, `ability`, `item`, `moves` [{`id`, `pp`}], `hp`, `max_hp`, `status`,
    `stages` (non-zero), `slot`, `fainted`;
  - the arena's weather and terrain with their turns left.

  It carries nothing else.
- **The frames-to-steps conversion** sits beside the recorder, not in the explorer. The explorer and spec 010's
  saved games both call it.

### The Path

- **Its tiles** are the line you're on: back to the start, then the line ahead (each state's last-gone-to child).
- **A state's score:** its latest Analyze, else a saved game's own search (010), else the result once the game is
  over (+1, −1, 0). A state with none is hatched, with a dashed border and "?".
- **The score on a tile** is written short: "+.53", "−.27", "+1", "−1", "0". Tiles under 30px wide (a 40-turn game)
  hide it.
- **The swing in the gap** is a ▲ in green when the turn moved the score toward Player 1, a ▼ in red toward Player 2,
  or a "·" under 0.03. It is drawn 8–16px tall by its size, full size at 0.3, and left out when either score is
  unknown.
- **Where you are:**
  - the current tile has a 2px ink outline, and its name is bold on the track colour;
  - tiles later on the line are at 0.5 opacity;
  - with a saved game (010), the game's states are the top row and your branch forks onto a row below.
- **The line under the tiles:**
  - "At State 6 · score for Player 1 +0.67 · ▲ +0.05 on its turn" (or "not analysed yet", or "no change on its turn");
  - then the legend: "−1 Player 2 [scale] +1 Player 1 · ▲ / ▼ the turn's swing · hover a state for how it got there,
    click to go there".
- **The hover window** (480px, under the tile or above it if there's no room):
  - the head: the state's name, "score for Player 1" with its chip (or "not analysed yet"), and "▲ +0.05 this turn"
    or "no change this turn";
  - then one of: "The start · leads" with both sides' leads; "✎ <the changes> · edited from State 1"; or "How we got
    here · turn 2" with each side's pair wired on the parent's board, under its side title, or "had nothing to
    choose";
  - on a finished game's last state, who won and "The game ends here.";
  - then "you are here" or "click to go there", with "Shift+← / Shift+→: the previous / next state".

### Saved on the page

Only the animation speed is saved, in browser storage, under `exploreAnimSpeed`.

### Docs

`docs/ENGINE.md`'s layout lists the recorder under its new name, in place of the `viewer/` line. It says the
recorder captures the engine state after every event of a turn and turns the frames into the explorer's steps.

## Constraints

- **The recorder's home and contents:**
  - it moves out of `engine/viewer/`, beside the engine, named as a recorder;
  - it records only the fields above;
  - it reads the move data once and keeps it;
  - the frames-to-steps conversion moves beside it.
- **One copy of every rule (§1).**
  - Weather and terrain names come from the engine's tables, and the server keeps no `WEATHER_NAMES`.
  - Status reasons come from the engine, with no `STATUS_WHY`.
  - The page tweens only between boards the server sent.
- **Fix the arena-before bug:** every way of showing a turn starts from that turn's `arena_before`.
- **Field-wide effects cover the whole field evenly (§8).**
  - Weather is one even tint over the whole field (opacity 0.14) plus faint icons over all of it (opacity 0.22). Never
    split the field top and bottom: that reads as one side's.
  - Animations change only opacity where they can, so the first and last frames of a loop match: the terrain pulses
    its border's opacity, and the icons fade in.
  - With reduced motion on, the border holds steady and the icons don't fade.
- **Weather colours:**
  - harsh sunlight red-orange `#e5482a`;
  - rain `#3b7dd1`;
  - sandstorm burnt orange `#bf5f16`;
  - snow: icons `#4fa6c9`, with an icier tint `#8fd3e6` so it doesn't read as rain.
- **The weather icons:** 72 of them, 18px, in 6 staggered rows of 12, every other row shifted half a column. Sun is a
  sun, rain a drop, sand wind lines, snow a snowflake. A badge carries the same icon, on a white pill with a 1px line.
- **Terrain:** a 3px border inset 4px with a soft inner glow, pulsing between 0.35 and 1 over 2.4 s. Electric is
  `#e8c547`, grassy `#6fae4e`, misty `#e6a7c9` and psychic `#b07cc6`.
- **The badges** sit on the left edge, halfway down, in the strip between the two rows, clear of the plates even on a
  narrow field.
- **When weather changes on screen:** each step draws the arena of its own moment, switching at the step's midpoint,
  like the boards. Before the first step, it draws `arena_before`.
- **The Field's layout** (decided, "B · Field"):
  - the field is 390px tall, tinted toward Player 2's colour at its top and Player 1's at its bottom, beside a 340px
    step list;
  - a slot is a plate (name, status, boost chips like "Atk −1", `hp/max`, an HP bar with a red lag bar) and an 88px
    sprite on a shadow in its side's colour. Player 2's plates sit above their sprites and Player 1's below;
  - the bench is 28px mini sprites with 4px HP strips;
  - the banner is a one-line text box under the field.
- **Timing, in ms at 1×:** move 1500 (950 when it draws no wire), switch 1100, ability 1300, faint 900, cant 950,
  residual 1050, note 1000. HP drains over 42–72% of a move step, 30–65% of a residual and 30–70% otherwise, and the
  lag bar trails about 15–20% behind. Boosts and status on the plates change at 45% of a step.
- **What each step plays:**
  - **Move:** the user glows and hops. The comet draws the wire over 10–40% of the step: a 7.5px halo, a 3.5px stroke
    in the type colour, a glowing dot at the tip, the arrowhead last. A wire to the partner is an arc bowing toward
    the middle. Targets shake and flash at 40%, and the user's own change pops at 62% ("−18 recoil").
  - **Ability:** a grey wire from the holder, the ability's name popped on it, then each stat change ("Atk −1") or
    "Blocked" on its target.
  - **Switch:** the old Pokémon shrinks out over the first 45%, and the new one grows in from 55%.
  - **Faint:** it greys and sinks, with "fainted".
  - **Cant:** it glows and shakes in place, with its reason ("flinch").
  - **Residual:** a shake and "−12 burn", or "+6 leftovers".
- **The step list** stays in sync with the field. The current row is outlined, later rows fade, and a row plays only
  its step.
  - **Its row texts:**
    - move: the user, the move on its arrow, then per target its mini chip, "−42" with the share of its max HP and a
      mini HP bar, or "+12", and badges ("Protected · reason", "crit", "KO"); then the `self` and `notes` tags;
    - switch: "X ⇄ Y switched in" (or "replaces the fainted Pokémon"), or "Y sent in";
    - ability: the holder, the ability, → each target's change;
    - faint: "fainted";
    - cant: "couldn't move · flinch";
    - residual: "−12" and its reason;
    - note: its text, muted.
  - **The scrub bar** has one segment per step, sized by duration and filled in the colour of the step's side, with
    the two states' numbers at its ends.
  - **The position text** reads "step k of n", or the state's name at either end.
  - **The banner:**
    - "k/n" and the step's text, with the ending state's name in capitals at the right once the turn is done;
    - before play, the starting state's name and "press play to watch the turn";
    - a turn with no steps reads "Nothing happened this turn.".
- **Frames are cheap:** each frame sets styles and rewrites text only when it changes, so a 60 fps tick never rebuilds
  the plates.
- **A re-render never restarts an animation.** The card and its player are rebuilt only when the state shown or its
  roll changes. Analyze, hover and pin all re-render the page.
- **The Path's look** (decided, "C · score tiles + swings", picked from three static mock-ups on three saved games):
  the pair is shown on hover only, never written between tiles.
- **Keys:** they are ignored while you type in a field or while the editor is open, and while the preview is open
  they drive its player. Shift+arrows stop a playing saved game (010).

## Non-goals

- **Team preview:** choosing which Pokémon lead or come, and analyzing that choice. It is planned for later. The
  opening is recorded now so that a team preview can lead into it.

- **What the field doesn't draw:**
  - Trick Room, side conditions, screens and effects, which are chips on the board card (002);
  - the Field draws only weather and terrain.
- **Brought over from nothing:**
  - the old replay page's whole-game log;
  - stats after stat changes on the card;
  - crossed-out used items;
  - an exact-HP / percent toggle;
  - a raw-events toggle;
  - sticky Missed / Protected labels.

  None was picked on 2026-11-27.
- **Covered by spec 010:**
  - playing a whole saved game through;
  - a saved game's own luck on the card ("the game's own luck", with no Re-roll);
  - the game-state rows of the Path.
- **Sound, sprite sheets or move-specific animations.** Every move is a comet in its type colour.

## Measures

| Measure | Expect about |
|---|---|
| `/api/step`, tour turn 1 | 1.8 ms today, about 1.0 ms of it rereading `moves.json`. Record it after the cache |
| Recorder output, tour turn 1 | 17 frames, about 40 KB, today. Record it with the unused fields gone |
| `/api/step` reply, tour turn 1 | about 27 KB (4 steps, each with a board) |
| A 4-move turn at 1× | 6.0 s |
| Random-game step check | over 100 turns in 30 seeds, 0 failures |
| A 20-turn saved game's Path | 1 row of 21 tiles (the old Path took 3 lines) |

## Open questions

- **Making `weather-terrain` walkable through the Matrix.**
  - Default: rewrite it so each weather and terrain change comes from an action the root filter keeps.
  - That means a switch-in of an ability holder. The engine models Drizzle, Drought, Sand Stream, Snow Warning and
    Electric, Grassy, Misty and Psychic Surge.
  - Give the switching to Player 2, whose option count isn't capped, and keep Player 1 at 6 or fewer.
  - Keep today's lines 1, 7 and 8. Walk every line through the page's own analyze and step calls.
  - The other way, letting the explorer's root offer status moves, is a solver decision shared with the tournament.
    The owner would have to choose it.
- **Branches without a saved game.** Today the Path shows only the line you're on, so a branch you left is reached
  again through its cell in the Matrix. Default: keep it so. The second row is for a saved game's branches (010).
- **Whether the recorder keeps wrapping engine functions.** Today it patches module globals while it records, which
  is why a recording can't overlap a Python search. Default: keep it. The wrapping lives only in the recorder, and
  the lock's comment says what it guards. Revisit if the engine grows its own event hooks.
