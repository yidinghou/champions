# 033 A closed sheet's opponent is picked by one search, by name or by the types I can see

Depends on 027. The owner, 2026-12-08: "we don't know the opponent's pokemon ahead of time, so the 'Opponent · closed
sheet' should be a UI which searches. We should also be able to search by type since I don't know all the pokemon and
their names don't appear, but their symbols do." Of three mock-ups (a sprite wall, a dropdown on each slot, browse by
type) they picked the dropdown, then asked for:
- "1 search bar at the top, and when we click enter that should put it in the team roster";
- "a X remove option", and "that should not make other slots move up";
- the type icons "with a colour background … faded more by default".

Asked whether their six start empty: "empty, cases fill in".

Then "this doesn't fit on one vh". From fit mock-ups they settled on:
- mine at 30%, "1 col of 6";
- theirs at 70%, with the search on top, "wider rather than blockier", "maybe 10% of the height", showing "top 4 pokemon
  … 1 row by 4";
- their six as "3 rows 2 cols", drawn "similar to mine … the use of icons to save space", with "top 6 moves" and "more
  items … with percentages";
- dropping the heading and its sentence;
- leaving a Pokémon already in my lineup out of the search.

## What

- **The start screen fits one window.**
  - Mine take 30%, as one column of six small team tiles.
  - Theirs take 70%: a short search bar on top, then their six in three rows of two.
  - The heading and its sentence are gone. "Say who each side led with once it starts" moves to the start bar.
- **Their six start empty** at `/closed-sheet`. A seeded case still fills them in from its opponent file, unless the
  case says `blank`.
- **The search bar** has two lines:
  - the name box with all 18 type icons beside it. Each icon sits on its type's colour, faded; a picked one is solid
    with a ring. Two types at most, and a third replaces the oldest. A type that would leave nothing is dimmed;
  - the top four matches in one row, with ↑↓ or the wheel for the next four.
- **The list** is every species with usage data, most used first, leaving out any already in a slot. Each match has its
  icon, name, types and share of tournament teams. A typed word matches the start of any part of a name ("wash" finds
  Rotom Wash), and every picked type must be one of its types.
- **Adding:** Enter or a click puts the highlighted match in the next empty slot, outlined "next", and the search and
  types clear. Until something is typed, a type picked or ↑↓ pressed, nothing is highlighted and Enter adds nothing. Esc
  clears.
- **Removing:** ✕ on a slot empties it where it stands. No other slot moves, and that slot is next. A click on any empty
  slot makes it next.
- **A filled slot is drawn like my tiles,** from usage data, each figure with its chance:
  - name and type icons;
  - its usual ability (before any Mega Evolution) and nature;
  - its six likeliest moves, two a row, with their type icons;
  - its sprite;
  - its three likeliest items, with their icons.
- **With the sixth in, the search lets go of focus,** so Enter starts the game, as before.

## Why

- At team preview the game shows their six as icons, with no names. I know some by sight but not by name, and a type
  narrows 283 species to a handful.
- Slots that stay where they are keep the order I entered, which is the order Start sends.
- Everything I need before Start, on one screen: my six, theirs, and what each of theirs usually carries.

## Default

- **Their six: empty, the list sorted by share of tournament teams.** The owner, 2026-12-08: we don't know their
  Pokémon ahead of time.

## Case

`play-closed-pick`: `python3 -m champions play --case play-closed-pick --closed-sheet`. Watch for:
- the six start empty;
- "gar" and Enter puts Garchomp in slot 1, with six moves and three items;
- Fire and Flying leave Charizard and Talonflame;
- ✕ on slot 2 leaves slot 3 where it is.

The look-for lines walk the rest.

## Contracts

- **The closed-sheet page's start data:** `closed_page.species` is `[{id, name, types, use}]`, sorted by `use`, most
  used first. It was a list of names.
- **`POST /api/play/species`** replies with:
  - `types`;
  - six `moves`;
  - three `items`, each `{id, name, p}`;
  - `abilities` weighted by the sets that don't Mega Evolve. They were the marginals, which gave Charizard Mega Y's
    Drought.
- **A play case** may carry `blank: true`. The page data's `case` carries `blank`.
- `POST /api/play/start` is unchanged: `closed.species` takes the names, in slot order.

## Non-goals

- Picking by the icon alone, from a wall of sprites. The matches' icons are enough to recognise one.
- Matching inside a word ("chomp" for Garchomp), as in 027.
- Megas in the list: team preview shows the base form.
- Fitting a narrow window: below about 1,250 px the two sides still share one row.
