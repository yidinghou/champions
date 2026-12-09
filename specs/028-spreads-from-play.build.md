# 028 The guess at a spread learns from turn order and damage: build file

## Plan

Turn order was built with 027. This builds damage:
- `engine/pipeline/hit.py`: `roll_damage` (the one copy of a hit's damage) and `last_stand` (Focus Sash, Focus Band and
  Endure) come out of the hit loop, and the loop tells an optional `battle.hit_seen` of each hit before it lands. The
  recorder carries the observer onto the copy it plays.
- `explore/closed.py`: each recorded turn is played again from its snapshot with an observer. Each hit between one of
  theirs and one of mine whose HP I set on its card becomes a clue: for every nature and spread, the share of their
  item and ability chances whose 85–100 roll range, ±1%, holds the HP I entered.
- The notes name the nature moved most and the stats whose range moved. A hit theirs took is drawn under my move's line
  (`steplist.js`, `closed.js`). Screenshot to take: `specs/img/028-notes.png` ([docs/FOLLOW_ME_016.md](../docs/FOLLOW_ME_016.md),
  Screenshots).

## Choices

- **Only an HP I set is a clue.** An HP left as the card had it is the stand-in's own roll: reading it would pull the
  guess toward the stand-in, and each new stand-in would roll a new HP to read.
- **The battle at the hit comes from the engine's own replay**, with what I told (dice, order, corrections), so earlier
  actions that turn (a boost, Intimidate, a screen) count, and no rule is copied into the clue.
- **Their HP I entered stays the share I saw.** A fix is raw HP of the stand-in it was set on. When a clue changes the
  stand-in's HP stat, `_keep_shares` rescales each of that Pokémon's fixes in the record, so the page's 70% stays 70%.
  Before this, a speed clue that changed a stand-in's HP points would have changed the shares I had entered.
- **A Mega's ability counts only once it has evolved.** A set holding a stone, read before evolving, uses the stand-in's
  ability.
- **Item and ability don't move.** The hit weighs them at their chances; only nature and spread take the clue, as with
  turn order (Non-goals).
- **Each turn's clues are kept** until its snapshot, its record or what was seen changes: every record reads the whole
  game again, and an unchanged turn costs nothing.

## Tasks

1. Engine: `roll_damage`, `last_stand`, `hit_seen`. 2. Clues, notes, `_keep_shares`. 3. Page: notes under my move.
4. Case `play-closed-clues`, tests, decision 053.

## Measures

- A hit's clue: 37–62 ms (300 natures and spreads, up to 28 items and abilities, two rolls each). The case's turn, with
  both hits read: 100 ms to read, 0.2 s to record in all. A turn already read: nothing, from the cache.
- In the case, first on Reg M-C (MunchStats): Charizard at 19% after Rock Slide left Attack 135 only (0 points),
  Modest 42% → 77%; Garchomp at 70% after Flamethrower, Naive 1.1% → 58%; Charizard at 77%, no set fits, nothing moves.
- Walked again on Reg M-D (Pikalytics), after 034, 2026-12-09:
  - Charizard at 19% after Rock Slide: Modest 9.4% → 75%, likeliest Attack 182 → 135. The range stays 135–200,
    since the ruled-out sets keep 0.5%.
  - Garchomp at 70% after Flamethrower: Naive 0.1% → 7.0%, Sp. Def 105–107 → 94–107. Charizard has to move first now:
    the stand-in became Jolly or Adamant with Attack 182, and its Rock Slide knocks Charizard out first.
  - Charizard at 77%: no change.
  - The case's lines were rewritten to match.

## Rebuilt on 2026-12-09 (this line)

Built again from this file on `spec/028-spreads-from-play`, after Reg M-D was merged (b91cf8e):
- `hit.py`: `roll_damage` and `last_stand`, and `battle.hit_seen`, called after the crit roll and before the damage
  roll. The recorder copies it onto the battle it plays. `MoveContext.spread`, unused before, now holds the hit loop's
  spread for `roll_damage`.
- `closed.py`: `_damage_clues`, `_read_hits` and `_hit_fits`, cached per turn on its snapshot, record, what was seen and
  the stand-ins; `_keep_shares` in `_closed_apply`. The notes add the stats a hit bears on whose range moved.
- The page: `hitNoteFor` in `closed.js` draws a note on a hit theirs took under my move's line; `noteFor` leaves those
  notes out of the turn's other notes.
- Measured again, through the server and in a browser (Playwright, 1920 wide):
  - Charizard at 19% after Rock Slide: "Rock Slide took Charizard from 100% to 19% · Modest 9.4% → 75%"; likeliest
    Attack 182 → 135, range 135–200.
  - Garchomp at 70% after Flamethrower, Charizard first: "Flamethrower took Garchomp from 100% to 70% · Naive 0.1% →
    7.0% · Sp. Def 105–107 → 94–107", and "moved after Charizard (152): Speed 151 or less · Adamant 38% → 51%".
  - Charizard at 77%: "· no change".
  - A record with both hits read: 0.08 s in all.
- `tests/test_closed.py`: `DamageClueTest`, 5 tests, including one that a watched hit plays to the same state.
- `specs/img/028-notes.png` taken (the turn 1 log replayed from the arc), from the browser walk.

## Gaps

- An HP entered while the open turn's stand-in changes (a move logged mid-turn) is the page's raw number for the old
  stand-in: `_keep_shares` rescales only recorded turns.
- A Sitrus Berry the stand-in doesn't hold but theirs ate shows as less damage than any set does. Logging the berry
  makes the stand-in hold it, and the hit is then skipped as healed.
- The page lines of `play-closed-clues` were walked through the server's endpoints, not clicked in a browser.
- **A speed note can claim more than the range shows.** The Speed note reads "Speed 153 or more" for "moved before
  Charizard (152)". But a tie keeps both orders, so the bench icon's range can still start at 152 (it does after the
  case's Rock Slide clue moves weight to Modest).
- **The case's numbers depend on the usage snapshot and on the engine.** The Reg M-D merge and then 034 each moved them.
  Walk the case again after either changes (`docs/FOLLOW_ME_016.md`, Lessons).
- **Why the notes didn't show in the owner's walk (found 2026-12-09, in a browser):** in a watched game, Finalize turn
  opens the next turn at once, and the log panel shows only the turn being entered, so a finished turn's log, notes
  and all, is gone from view. Its notes show when the turn is replayed from its mark on the arc in the top bar. Fixed on the owner's
  word (2026-12-09): the log keeps each finished turn, under a "Turn N" heading with its notes, above the turn being
  entered (`pastLog` in `new.js`). `specs/img/028-notes.png` is now that log at turn 2.
- **Shift Enter didn't go on from the Damage step** after typing an HP in the browser walk; the Next button did. Not
  looked into: it may be the HP box keeping the key.
- **A note on a hit theirs took is matched by my move's name.** If both of mine use the same move that turn, both lines
  show the note.
- (Earlier.) **The notes under a log line didn't show in the owner's browser walk (2026-12-09).** The owner: "028 notes isn't
  built, but that's okay, let's just note that". So `specs/img/028-notes.png` wasn't taken. That walk also skipped
  setting Charizard to 19% on Damage, and the damage note needs that entry; the speed note needs no entry. Check it
  again when 028 is next walked.
