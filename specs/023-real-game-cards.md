# 023 A real game, one move at a time: who moved, what it used, and what I saw

Depends on 021. The owner's ask, 2026-12-07: "when I log the order it should log the entire move at the same time …
if Incineroar clicks Fake Out, it should allow me to edit the health bar and any other status", and, asked how far
editing goes: "set anything, but the UI should help me and we should be able to use keys or hot keys".

## What

- **One Pokémon at a time.** "Who moved first?", then (for theirs) "What did it use?", then its card, then "Who moved
  next?". When only one can be next it is placed by itself. The turn ends with an "End of turn" card.
- **What theirs used is asked in two steps:** the move, then at whom when it could be more than one.
- **The order is suggested:** the engine's own, by priority and Speed (an unsaid move of theirs counts as normal
  priority). The buttons stand in that order, the first marked, and Enter takes it.
- **Asleep, frozen, paralyzed or confused,** a Pokémon is first asked "Able to move?", before what it used; yes wakes or
  thaws it, no from confusion alone is its self-hit. This replaces those dice.
- **Effects fill themselves in:** what a hit always or likely does is already on. That holds for a Pokémon the engine
  had faint and I say survived.
- **A card is up to three panes,** Enter moving through them, each holding only what this move can have done; an empty
  pane is skipped:
  - "Did it happen?": hit (when it can miss), full paralysis, hit count, a release's aim, a row per Pokémon each is
    about, with its picture and each roll's chance: a spread move asks "Hit?" of each target on its own. A number
    changes a line;
  - "Damage": the HP left of each Pokémon hurt, with its crit (k). Type it, or ←→ ±1, Shift ±10, or drag;
  - "After effects": the move's own status, stat changes, confusion, flinch or item loss, plus whatever else changed. A
    number turns one on or off.
- **"Something else" (a) sets anything** on any of the four: HP, any status, confusion, item gone, any stat stage.
- What I set replaces what the engine had, from that card on. A Pokémon I say fainted doesn't move; one I say survived
  does.
- **HP reads as the game shows it:** mine in HP, theirs in percent.
- **The owner, 2026-12-07,** on a first build that showed everything at once: "this is too complicated … 3 panes … only
  show whatever applies".
- **The turn so far is listed,** a line per action; clicking one reopens its card.

## Why

- The whole order was asked before any result, so I had to remember each move's outcome until the end.
- Their sets are a guess, so the engine's 16 rolls often can't make the HP on the real screen.

## Default

| Setting | Default | Why |
|---|---|---|
| What a card starts with | The engine's own outcome (021's likely way) | Enter alone accepts a move that went as expected. |

## Case

`play-real` (024 folded this spec's case into it): `python3 -m champions play --case play-real`.

## Contracts

- **`expect`** and **`record`** also take `fixes`: {action: {"SIDE:INDEX": {`hp`, `status`, `boosts` {stat: stage},
  `item` (only false), `confused`}}}. An action is "SIDE,SLOT" or "end". Anything else is refused in words.
- **`expect`** also replies `cards`, one per action that resolved and one for the end: {`key`, `draws`, `lines`,
  `mons`: each on the field with `ref`, `side`, `slot`, its values, `was` (before), `engine` (before my fixes), `hurt` and
  `can` {`status`, `stats`, `confused`, `item`}: what this action can have done to it}.
- **A saved real turn's `real`** keeps `fixes`.

## Non-goals

- Setting field effects (weather, terrain, screens, Tailwind, Trick Room) or volatiles other than confusion.
- Giving a Pokémon an item or ability it doesn't have, or learning their sets from what I set.
