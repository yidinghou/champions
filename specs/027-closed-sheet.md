# 027 A closed-sheet game: my sets are known, the opponent's are guessed, and what they show is logged as it happens

Depends on 024 and 025, and adds a path beside the watched game. The owner, 2026-12-08: "I want closed team sheet, this
is more similar to the online play", "when we log moves we should show likelihood of that set, and we should be able to
search for any move", "same with life orb or moves, I guess we should have an easy way to log it". Asked whose sets are
hidden: "only the opponent". After a mock-up and an overlay on the real page: "the turn 1 place should allow me to
search every possible move, maybe listing the top 6 or anything above 5%", "the guess button is too much", and "this
should be a separate path called the closed-sheet path".

## What

- **The closed-sheet path, `/closed-sheet`:** the same play page and logger as the watched game, started differently. My
  team comes from its file. Of the opponent I pick the six species (033), as team preview shows them, and may type a
  name, kept in the saved game's title; on screen the players are Me and Opp (019). Start then asks for both sides'
  leads, as in 024.
- **"What did X use?", for theirs, lists the guess:** its likeliest moves, the top 6 and any other at 5% or more, each
  with its chance of being in the set. The type search reaches **every move the species can learn**: the others stay
  hidden until a typed name matches. Picking a move its stand-in lacks puts it in, and the turn goes on. A move the
  engine can't play yet is marked; picked, it goes on the sheet, and I pick what it plays as.
- **A card with one of theirs in it** (its own move, or one of mine that hit it) **ends with an "Item or ability"
  step:** an Item row and an Ability row of chips, each with its chance (the likely few; any other item by name).
  Clicking one logs it; clicking it again takes it back. Nothing showed: Shift Enter goes on.
- **Their plate on the field opens the same rows, any time;** what is confirmed shows on the plate. Items show as
  their icons, named on hover.
- **The plate's panel also shows stats as the game's training screen does:** a bar a stat for the likeliest whole
  set (its points add up to 66), each stat's range still likely beside it, and the likeliest natures. These are shown,
  never clicked: they move only with the clues in 028.
- **My own plates open my set:** item, ability, nature and each stat, which are fixed.
- **The abilities offered are the ones the species can have before it Mega Evolves,** weighted by its sets that
  don't: usage data gives a Mega's sets the Mega's ability (Drought for Charizard Y), which shows only when it
  evolves, and that is logged as the Mega.
- **The start screen shows each of their six** with its icon, its likeliest moves and items (six and three, with item
  icons, 033), and its usual ability and nature.
- **A note under the log line that taught something**, in the turn it happened: "↳ Earthquake: was 27% likely",
  "↳ Life Orb: was 33% likely", "↳ Dragon Tail: not in the usage data".
- **Each of their bench icons carries the sheet so far** on hover: moves seen, the likeliest others, item and ability
  (seen, or the likeliest with a "?"), nature, Speed range, and what the engine plays.
- **The engine plays a stand-in for each:** what has been seen, then what the stand-in already had, then the guess's
  likeliest, among moves it can play. An item is held only once seen, except a Mega Stone at 10% or more, so a Mega
  Evolution can be logged. Whenever a stand-in changes, the game is played again from the opening with it.
- **A saved closed-sheet game keeps what was seen**, with the turn each was logged in. Going back to a turn drops what
  was seen in the turns after it.

## Why

- Online, the opponent's sets are hidden. The real-game modes so far assume both teams are known, as on an open sheet.
- Usage data alone leaves a set uncertain. Over 283 species on Reg M-D usage, the likeliest item and ability is right
  67% of the time at the median, the likeliest spread 32%, and the likeliest nature and spread together 18%. The
  likeliest whole set is about 2%, so the guess is shown a field at a time, never as whole sets. (Measured first on
  Reg M-C's MunchStats data, 260 species: 41%, 32%, 17% and 1%.)
- A seen move the usage data never lists used to collapse the guess onto the few sets that could hold it (Garchomp's
  Dragon Tail left Protect at 100% and Earthquake near 0). Now it is known, and the other moves share the slots left.

## Default

- **The move list shows the top 6, and any other move at 5% or more.** The owner, 2026-12-08.
- **A stand-in holds no item until one is seen**, except a Mega Stone at 10% or more. An item it doesn't have can't
  make the replay show recoil or healing nobody saw.

## Case

`play-real` at the closed-sheet path: `python3 -m champions play --case play-real --closed-sheet`. Start with the six
filled in, Garchomp and Incineroar against Charizard and Grimmsnarl. Watch:
- Garchomp's list: Dragon Claw 68% first, ten moves shown; "eart" finds Earth Power and Earthquake, both shown.
- Enter on Earthquake: it plays; the checklist ends with "Item or ability"; Life Orb there raises the damage and adds
  recoil, and the bench icon reads "Item: Life Orb (seen)".
- Finalize the turn: the log's notes are under Garchomp's and Incineroar's lines.

## Contracts

- `GET /closed-sheet`: the play page, opening as a closed-sheet game. `champions play --closed-sheet` opens it.
- `POST /api/play/start` takes `closed`: {`name`, `species`: four to six names}. Its reply adds `vs`, the six as cards.
- `POST /api/play/seen`: {`species`, one of `move`, `item` or `ability`, and `remove`}. Replies with the game and
  `playable` (false for a move the engine can't play yet).
- `POST /api/play/species` {`name`}: one species' start-screen tile from usage alone, {`species`, `types`, `moves`
  (six, as in the game's list), `items` (three: `id`, `name`, `p`), `abilities` and `natures` (the likeliest one each,
  with `p`)}. An unknown name is an error that suggests close ones.
- `GET /itemicon/ID.png`: an item's icon (`sources/itemicons/`), 404 when there is none; the page falls back to its name.
- **The page data** carries `closed` (the name typed, or null) and, at `/closed-sheet`, `closed_page`: {`species`: the
  picker's list, 033}.
- **The game** carries `closed`: {`who`, `species`: per species {`moves` (every move it can learn: `id`, `name`,
  `type`, `cat`, `bp`, `p`, `seen`, `engine`), `items`, `abilities`, `natures`, `nature_ids` (the likeliest two),
  `speed` [low, high], `stats` (per stat {`lo`, `hi`, `likely`, `sp`: {`lo`, `hi`, `likely`}}), `seen`, `seen_names`,
  `playing`, `notes`: [{`turn`, `move`, `move_name`, `text`, `speed`}]}, `mine`: per species of mine, its fixed `stats`,
  `natures`, `nature_ids`, `item`, `item_name` and `ability`}.
- **A saved game** may carry `closed`: {`who`, `six`, `seen`: [{`turn`, `species`, `kind`, `value`}]}. Nothing reads it
  back yet: a saved closed-sheet game isn't reopened as one.

## Non-goals

- Damage as a clue: that is 028's second half. The order I enter is already a clue (028).
- The engine's search drawing from the guess: that is 029. Until then, MCTS searches the stand-ins.
- Hiding my own sets from anyone, or a closed sheet in the watched game, where both sides would be guessed.
- Matching a typed name inside a word ("tan" for Stomping Tantrum): the type search matches from the start, as it does
  everywhere on the page.
