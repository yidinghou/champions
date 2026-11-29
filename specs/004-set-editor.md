# 004 Set editor and usage-drawn sets

Depends on 002. It lets me change any Pokémon's set at any state, or draw common sets and whole teams from usage
data, and apply the change as a new state. It defines what `POST /api/edit` does. Spec 002 only declares it.

## Why

**"What if Garchomp ran Earthquake?" needs an edit, not a new case file.** Testing a set idea, or a mechanic on
another Pokémon, used to mean writing teams JSON and restarting the explorer. The owner also asked for teams
"randomized, drawn from common Pokémon and their common moves", so positions look like real play rather than
hand-made dummies.

**Most of what a Pokémon can learn, the engine can't play yet.**

| | The data lists | The engine simulates |
|---|---|---|
| Moves in the catalog | 510 | 96 |
| Abilities | 216 | 95 |
| Items | 165 | 81 (Mega Stones go by species) |

- Garchomp learns 59 of those moves, of which the engine plays 21. Dragonite learns 83 and the engine plays 35.
- Garchomp's most used ability, Rough Skin (97% of sets), isn't modelled.
- An editor that offered everything would build sets that `/api/edit` refuses ("ability not modeled: roughskin").

**A first draw left empty move slots.** It drew moves only from MunchStats' top 10. Today 30 of the 95 species a
random team draws from have fewer than 4 common moves the engine plays. Topping up from Pikalytics' longer list, then
from anything the species learns, fixed it.

**The audit found:**
- **The page re-implements the server's edit rules for its draft:** max HP from base HP plus HP stat points; the HP
  share and its rounding; a kept move keeping its PP; and a new species starting with no status or stat changes.
  `/api/edit` applies the same rules again.
- **Only the page checks learnsets.** `/api/edit` accepts a move the species can't learn: Garchomp with Sleep Powder
  is accepted today.
- **Random team's tooltip says "4 common Pokémon, each with a common set"** whatever the team's size. The tour case
  brings 2 a side.
- **The browser's hidden-count line says "Show the 1 abilities …"** for one.

## Behaviour

**Editing a set**
- I click a Pokémon's card on the board, and a window opens on the part I clicked: the sprite or name opens its
  species, and the ability, item or a move opens that slot.
- On the left are its slots: Pokémon, Ability, Item, Nature · stat points, and Moves 1–4.
- On the right is a browser of what the selected slot can take, most used first. I can search, sort A–Z, and filter
  moves by category and type.
- Only what the engine simulates can be picked. The rest is counted, and hidden behind "Show the N moves the engine
  can't simulate yet". Even shown, it can't be picked.
- After I pick a move or a species, the window moves on to the next empty move slot, or the next move the new species
  can't learn.
- **Done** writes my changes into a draft. Nothing reaches the battle yet.
- I can't edit a Pokémon that has Mega Evolved (a tooltip says why), or any set once the game is over.

**The draft**
- A bar above the boards lists each changed Pokémon as a chip; × undoes that Pokémon. The first blocker shows in red
  ("Garchomp can't learn Surf", "Garchomp has no moves").
- Changed parts of each card get a dashed outline, and a new species says "was Garchomp".
- **Discard** drops the draft. **Apply as State 1′ →** makes it a new state, named with a prime. The state I edited
  stays as it was and keeps its tile on the Path.
- If I move to another state, the boards show that state as it is. Coming back brings my draft back, unless I
  started editing somewhere else.

**What an edit does to the battle**
- **At the start (turn 0),** the game starts over with the new sets, same seed, so lead abilities like Intimidate
  happen again. The new state plays its opening (spec 003, decision 033) with the new sets, once, under "How we got
  here · the leads".
- **Later,** only the Pokémon I changed are rebuilt in place, and nothing happens on the field.
- **A changed Pokémon** keeps its slot and its share of HP. If it is still the same species, it also keeps its
  status, stat changes and effects, and the PP of the moves it kept.

**Drawing from usage**
- **A die on every slot** draws a value for that slot by usage. The species die draws another common Pokémon, with a
  common set.
- **Common set** keeps the Pokémon and draws its whole set.
- **Random team,** a button on each side of the board, draws a common Pokémon for each team slot, each with a common
  set. A new team is a new game, so it always lands at the start. Pressed later, it first goes back to the latest
  State 0 on my path, and asks before dropping changes I haven't applied.
- **Every draw lands in the draft,** for me to look at before I Apply.

## Acceptance

### Cases

**`explorer-tour`** (spec 002 gives the teams, seed 1 and lines 1–9). This spec makes lines 10–12 true. They follow
line 9, at State 1, after one turn of Earthquake + Dragon Claw at Rillaboom against both Snarls.

10. Click 'Earthquake' on Garchomp's card. The editor opens on Move 1: 'Player 1's Garchomp · State 1 · N/183 HP · on
    the field'.
    - The browser reads 'Move 1: replacing Earthquake' and '20 it can learn, most used first', then the usage source
      ('Usage: in-game Battle Data via MunchStats, …').
    - Its first rows: Protect 88% (greyed, 'in the set'), Rock Slide 42%, Dragon Claw 41%, Earthquake 40% (the
      current pick).
    - Pick Rock Slide, then Done. The bar above the boards turns yellow with a chip 'Garchomp: Earthquake → Rock
      Slide', Discard and 'Apply as State 1′ →'. The Analyze bar reads 'You have changes that aren't applied: this is
      still State 1 as it was.'
    - Press Apply: 'State 1′ · before turn 2 · edited from State 1', with the same HP, no PP on Rock Slide and no
      How-we-got-here card. A third Path tile, '1′', reads on hover '✎ Garchomp: Earthquake → Rock Slide · edited from
      State 1'.
    - Analyze: still 6 options. Rock Slide's label reads '→ both', and its popup forks to the two foes only, with no
      U-turn.
11. Click Dragonite's sprite: the editor opens on its Pokémon slot. Press 'Common set' (top right): its ability, item,
    nature · stat points and moves are redrawn from Dragonite's usage. All four move slots hold a move (none reads
    'empty: pick a move'), changed slots get a dashed outline, and the footer lists each change. Press Done: the bar
    shows one chip for Dragonite and 'Apply as State 1″ →'. Press Discard: the bar reads 'Click a card to edit its
    set, or draw a random team. Changes wait here until you apply them.'
12. Press 'Random team (from State 0)' on Player 2's side.
    - The page goes back to State 0 and drafts two different common Pokémon with common sets for Player 2: a chip per
      Pokémon (usually 'Rillaboom → …' and 'Pangoro → …') and 'Apply as State 0′ →'.
    - Press Apply: 'State 0′ · before turn 1 · edited from State 0', the Path reads 0, 0′, and State 0′ plays its
      opening with the new team.
    - Analyze: Player 1 still has its 6 options, since its sets didn't change. The new team isn't a dummy, so the
      cells usually show red as well as green.

How these were walked:
- **Line 10:** the edit went through the explorer's own edit call on a State 1 from that turn. HP and slots were kept,
  Rock Slide came back at 12/12 PP, and Analyze gave 6 rows.
- **The counts and shares** are today's catalog: Garchomp's 21 playable moves less Protect, already in the set.
- **Line 12:** Random team was rebuilt in Python from the same catalog rules, six times. Each draw was applied at
  State 0 and analyzed. Player 1 had 6 options every time, no drawn set had an empty slot, and the values ran from
  −0.89 to +0.96.
- **Line 11's draw** is random by design. Its checks hold for any draw.
- **The '1′' tile and its hover** need spec 003's Path.

### Automated

The gate runs these. Today's `SetEditor` checks stay; the rest are added.
- **The catalog:**
  - Garchomp learns Earthquake, and its Mega Stone is offered;
  - its most used move is Protect;
  - Sand Veil and "No ability" can be picked, but Rough Skin can't;
  - no Mega Stone is in the general item list;
  - everything pickable is a known move.
- **An edit at turn 0 starts the game over.** Swapping Incineroar for Dragonite at State 0 leaves turn 0, puts
  Dragonite in the slot, and clears the Intimidate drop it caused.
- **An edit later keeps what it should:**
  - one turn in, Garchomp gets Earthquake beside Rock Slide and Incineroar becomes Salamence;
  - the turn is the same, and Garchomp keeps its HP, stat stages and Rock Slide's PP;
  - Earthquake starts at full PP;
  - Salamence takes the slot at the same HP share (within 1 HP), with no stat changes;
  - the next turn plays.
- **Refused edits (400 / the engine's error):**
  - the same species twice on a side;
  - an unmodelled ability;
  - no moves;
  - a missing set;
  - a Mega Evolved Pokémon's set changed (an unchanged one passes);
  - a move the species can't learn ("Garchomp can't learn Sleep Powder"). This one is new.
- **The server:**
  - serves `/icon/garchomp.png` as `image/png`, and 404s `/icon/nope.png` and `/icon/../server.py`;
  - an edit with unchanged sets returns the same board.
- **A draft preview** returns, for any draft, the same board the real edit makes. A draft with an empty slot or an
  unlearnable move gets its problems listed instead of a refusal.
- **Every species Random team can draw** has at least 4 moves the engine plays across its three pools, so a drawn set
  never has an empty slot. Today the smallest has 11.

## Contracts

### `POST /api/edit`

**Request:** {`state`, `teams`: [[set, …], [set, …]], `preview` (optional)}. There is one set per Pokémon, both sides,
in team order. A set is {`species`, `ability` (id), `item` (id or null), `nature`, `sp` ("hp/atk/def/spa/spd/spe"
stat points), `moves`: 1–4 move ids}.

**Without `preview`,** the reply is the new state, in 002's shape. Later than turn 0 it has `before` null and no steps.
At turn 0 it carries the new game's opening, as the start does: `before` (the empty field), `arena_before` and `steps`.
- **At turn 0,** the game starts over with the new sets: same seed, same format. A Pokémon below full HP keeps its
  share of HP, and its status if the species is unchanged.
- **Later,** each Pokémon whose set changed is rebuilt in place. Unchanged ones are left alone, and nothing happens
  on the field.
  - It keeps its slot and its share of HP: at least 1 unless it had fainted.
  - If it is the same species, it also keeps its status and status turns, types, stat stages, effects, turns out,
    last move (if it kept that move) and the PP of every move it kept. Its effects drop a Choice lock on a move it no
    longer has or when its item changed, and an Encore or Disable on a move it no longer has.
  - A new species starts fresh in everything but HP share and slot.
  - The engine then checks both teams.
- **Refused with 400**, in these words:
  - "each Pokémon needs a set with 1 to 4 moves";
  - "a set's species, ability, nature, sp and moves are strings";
  - "Garchomp has the same move twice";
  - "unknown move: x";
  - "unknown species: x";
  - "Garchomp can't learn Sleep Powder" (new: today only the page checks);
  - "send one set per Pokémon, both sides, in team order";
  - "a side can't have the same species twice";
  - the engine's own "ability not modeled: x" (and likewise for items);
  - "Garchomp has Mega Evolved, so its set can't change now";
  - a finished game's "the game is over".

**With `preview: true`,** nothing is made. The reply is {`board`, `field`, `problems`}.
- `board` is exactly what the real edit would give: HP, max HP, PP, status, stat changes and effects.
- A set may hold 4 slots, each a move id or null. The board keeps the slots in place: an empty one is null, and a move
  the species can't learn is marked so the card can say "can't learn".
- `problems` lists, in board order, what would make the real edit refuse: "Garchomp can't learn Surf", "Garchomp has
  no moves", or any refusal above. It is empty when Apply would succeed.
- The page draws its draft only from this reply.

### The catalog (the page's start-up data `catalog`)

- **`species`:** [{`id`, `name`, `types`, `abilities` (ids), `hp` (level-50 max HP with no stat points), `icon`
  (whether an icon file exists), `stones` {stone: whether the engine takes it}, `learn` (move ids the move data
  knows)}]. Megas aren't listed: they come from their stones. A stone counts only if the Mega form's ability is
  modelled.
- **`usage`:** {species: {`rank`, `use`, `src`, `as_of`, `moves`, `tail`, `items`, `abilities`, `natures`,
  `spreads`}}. All shares run 0 to 1.
  - `rank`: the in-game usage rank (MunchStats).
  - `use`: the % of tournament teams (Pikalytics).
  - `src` and `as_of`: which site the shares came from, and its date.
  - `moves`: the share of sets running each move.
  - `tail`: Pikalytics' longer list of moves past MunchStats' top 10 that the species learns and the engine plays.
    Its weights rank only.
  - Shares under 0.5% are dropped. Natures keep their top 6 and spreads their top 10.
- **`warnings`:** a usage source's warnings, such as its data being over 30 days old.
- **`moves`:** {id: {`move`, `type`, `cat`, `bp`, `pp`, `acc` (or always-hits), `desc`}}.
- **`abilities`** and **`items`:** {id: {`name`, `desc`}}. Abilities include "No ability", which stands in for one
  the engine doesn't simulate.
- **`can`:** what the engine simulates: `moves`, `abilities` (with "No ability") and `items` (no Mega Stones).
- **`natures`:** {nature: [raised stat index, lowered stat index]}, with HP as index 0.

### Where usage comes from

- **The sites:** MunchStats doubles (in-game Battle Data) first, and Pikalytics doubles for a species MunchStats
  lacks. Both are read through the belief prior the solver already uses, from the snapshots committed under
  `sources/snapshots/`, so a fresh clone has them.
- **The breakdown:** moves are summed from the prior's move sets; items, natures and spreads come from the prior.
- **Abilities** come from the site's own entry.

### The drawing rules

- **The species Random team draws from:**
  - on at least 1% of tournament teams;
  - with at least 2 common moves that the engine plays and the species learns.

  It draws them distinct, weighted by their share of teams: 95 species today.
- **A common set's moves:** 4 moves drawn without replacement, by share. Each draw takes the first pool that still
  has something: its common moves the engine plays; then the `tail`; then any move it learns that the engine plays.
  So no slot is ever empty.
- **A common set's ability and item:**
  - the ability is drawn by usage from those the engine plays, else the species' first modelled ability, else "No
    ability";
  - the item is drawn by usage from those the engine plays that are the species' own (a Mega Stone only for its own
    species), else none.
- **A common set's nature and spread:**
  - they are drawn separately, because the data lists them apart;
  - a pair that clashes is drawn again, up to 40 times. It clashes when the nature lowers a stat holding 20 or more
    points, or raises one attacking stat that has 0 while the other has 20 or more (Modest on 32 Atk and no SpA);
  - with no spread data the set is Hardy with no stat points.
- **The dice:**
  - the species die draws a common Pokémon not already on that side, with a common set;
  - a move die draws one move for that slot from the same pools, leaving out the set's other moves;
  - the ability, item and spread dice draw that slot alone.
- **A species swap in the draft:**
  - it keeps the ability if the new species has it and it is modelled, else takes the new species' best;
  - it drops another species' Mega Stone;
  - it keeps every move in its slot, marking the ones the new species can't learn.

  The HP, PP, status and stat changes it shows come from the server's preview.

### Page text, exact

- **Card:**
  - "✎ edit" after the HP;
  - in a draft, a dashed warn-yellow outline on each changed part;
  - a new species gets a dashed card border and "was Garchomp";
  - "can't learn" in red;
  - an empty slot reads "empty";
  - a Mega Evolved card's tooltip: "It has Mega Evolved, so its set can't change now."
- **Pending bar** (always at least 36px tall):
  - empty: "Click a card to edit its set, or draw a random team. Changes wait here until you apply them.";
  - game over: "The game is over. A random team starts a new game from State 0.";
  - with edits, it is tinted warn-yellow: "✎", one chip per changed Pokémon with × (its tooltip lists every change),
    the first blocker in red ("(+N more)" when there are others), Discard, and "Apply as State 2′ →".
- **A chip's text:**
  - one change: "Garchomp: Earthquake → Rock Slide", "Garchomp → Salamence", "Garchomp: Sand Veil → Rough Skin",
    "Garchomp: no item → Life Orb", "Garchomp: Jolly, 2 HP / 32 Atk / 32 Spe";
  - several: "Garchomp: 3 moves, ability, item, spread". A single move among them is written as its change
    ("Earthquake → Rock Slide").
- **The Analyze bar while drafting:** "You have changes that aren't applied: this is still State 2 as it was."
- **Random team:**
  - "Random team", or "Random team (from State 0)" after turn 0;
  - its tooltip: "a common Pokémon for each slot, each with a common set", or "a new team is a new game: this goes back
    to State 0 and draws it there";
  - when changes would be lost: "Drop the changes you haven't applied to State 2?".
- **Editor header:** "Player 1's Garchomp" with "State 1 · 120/183 HP · on the field", a "Common set" button with a
  die (tooltip "keep the Pokémon; draw its moves, ability, item, nature and spread by usage"), and ×.
- **Slot labels:** "Pokémon", "Ability", "Item", "Nature · stat points", "Moves".
  - Empty: "no item", "no stat points", "empty: pick a move".
  - A spread reads "Jolly · 2 HP / 32 Atk / 32 Spe".
  - Die tooltips: "a common Pokémon, with a common set", "draw an ability by usage", "draw an item by usage", "draw a
    nature and spread by usage", "draw a common move for this slot".
- **Browser heads:**
  - "Move 2: replacing Rock Slide", or "Move 3: empty", with "N it can learn, most used first";
  - "Swap Garchomp for…" with "it takes the slot at 74% HP and keeps the moves it can learn · bar: share of
    tournament teams, #: in-game usage rank";
  - "Garchomp's ability";
  - "Garchomp's item" with "N items";
  - "Garchomp's nature and stat points" with "its most used spreads".
- **The usage source line:**
  - "Usage: in-game Battle Data via MunchStats, October 06, 2026 (54 days old).", where the age shows once the data is
    over 30 days old;
  - or "Usage: tournament teams via Pikalytics (MunchStats lacks this Pokémon); its move shares rank moves but run
    low.";
  - or "No usage data for this Pokémon.".
- **Filters:**
  - "Search…";
  - "Most used" / "A–Z", for all but abilities;
  - for moves, "PHY" / "SPE" / "STA" and a disc per type it can learn that the engine plays;
  - for spreads, a "Nature" select listing its used natures first with their shares ("Modest (41%)"), then the rest
    A–Z.
- **Rows:**
  - Moves: the move as everywhere, a usage bar with its %, accuracy ("—" for never misses), "N PP" and the
    description. They are tagged "in the set" or "not in the engine".
  - Species: the sprite, name, type chips, a usage bar of team share, "#rank" and its abilities. They are tagged "on
    the team".
  - Abilities and items: the name, a usage bar and the description. "No item" comes first.
  - Spreads: "2 HP / 32 Atk / 32 Spe", a usage bar, and "clashes with Modest" when it does.
  - An empty list reads "Nothing matches.".
- **Hidden entries:** "Show the N moves the engine can't simulate yet" or "Hide the N …" ("ability" when N is 1).
- **Footer:** the change chips or "No changes yet", the first blocker in red, Cancel, and Done.

## Constraints

- **The page doesn't re-implement the server's edit rules (§1).**
  - Max HP, the HP share and its rounding, kept PP, and what a new species clears all come from `/api/edit`'s
    preview.
  - Learnset legality is checked by the server, and the preview reports it.
- **Offer only what the engine can play.** The browser and every draw use `can`. Unsupported entries can be shown but
  never picked. A Mega Stone is offered only to its own species, and only if its Mega form's ability is modelled.
- **Edits wait in a draft until Apply (decided).** Apply makes a new state, primed. The edited state never changes,
  and a draft belongs to the board it edits.
- **A random team is a new game,** so it is always drawn at the start state, the latest State 0 on the path.
  Species on a side are distinct.
- **A drawn set never has an empty move slot.**
- **Lists sort by usage first.** Species sort by team share, then by in-game rank.
- **The window's layout** (decided, "B, a window"):
  - a modal up to 1040 × 680px;
  - the 300px slot column on the left, the browser on the right;
  - the selected slot has a 2px border, and a changed slot a dashed warn-yellow outline;
  - each list row has a usage bar with its %;
  - ↑ / ↓ move the highlight, Enter picks it, and Esc or Cancel closes it with nothing changed;
  - Done is disabled while something blocks it or nothing has changed.
- **Weather and terrain on a case come from a lead's ability (§4),** so an edit at State 0 brings them back when the
  game starts over.
- **The sides are "Player 1" and "Player 2" (§8),** and moves are drawn as in 002 everywhere in the editor.
- **New look needs mock-ups first (§8).** The design above was picked from static mock-ups.

## Non-goals

- Saving, loading or importing teams (files, Showdown pastes).
- Levels, IVs, or anything beyond the 6 stat points and the nature.
- Editing a Pokémon after it has Mega Evolved, or any set once the game is over (Random team from State 0 still
  works).
- Seeding the dice. A draw is a proposal I see before Apply, and the state Apply makes is seeded like any other.
- Fetching fresh usage data. The `sources` scripts refresh the snapshots; the explorer only reads them.
- Hidden information. Both sides' sets are visible and editable, as everywhere in the explorer.

## Measures

| Measure | Expect about |
|---|---|
| The catalog | about 683 KB in the page; built in 0.25 s, once per process; 298 species, 260 with usage (all from MunchStats on this snapshot) |
| Moves / abilities / items the engine simulates | 96 / 95 (plus "No ability") / 81 of 510 / 216 / 165 |
| Garchomp and Dragonite: playable moves of those learned | 21 of 59; 35 of 83 |
| Random team pool | 95 species; 30 of them need the fallback pools for a fourth move; the smallest has 11 playable moves |
| `/api/edit` | about 0.2 ms at turn 0 and at turn 1, so a preview on every draft change costs nothing a person notices |
| Random team on explorer-tour's Player 2 (6 draws) | Player 1 kept 6 options every time; the State 0′ value ran from −0.89 to +0.96 |

## Open questions

- **How the preview is asked for.** Default: a `preview` flag on `/api/edit`, as above. The alternative is a
  separate endpoint.
- **Where the draws run.** Default: on the page, from the catalog. They use usage data and the clash rule, and no
  battle rule. Their results go through the preview like any hand edit.
- **The pool's threshold.** Default: 1% of tournament teams and 2 common moves the engine plays.
- **Should the editor offer the Mega form's set?** Default: no. Mega Evolution happens in battle, from the stone.
