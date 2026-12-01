# 013 I choose who comes in after a faint, and the turn panel sits over the field: build file

## Plan

**Approach.** One code path handles both "nobody waits" (today) and "my side waits": `request_replacements` takes
an optional `hold`, and with `hold=None` it is byte-for-byte what it was before. The server's play endpoint always
plays my turn with `hold=0`; a turn with nothing to hold is simply unaffected, so there's no branch between "a
replacement might be needed" and "it never is." Rust is untouched — a held state is never sent to a search.

**Modules.**
- `engine/game.py`: `waiting_options(battle, side)` (the real choices, or None), `request_replacements(battle,
  hold=None)` (now skips the held side's own real choice), `finish_replacement(battle, side, pick)` (sends it in).
- `engine/recorder.py`: `record_turn` takes `hold` and passes it to `play_turn`. A new `record_replace` plays
  `finish_replacement` as its own `replace` group, reusing `_Tape` exactly as `record_turn` does.
- `explore/api.py`: `play` takes `hold` and adds `replace` to its reply (`replace_view`, built from `slot_view` so
  the page draws it like any other switch pick). A new `replace(battle, side, pick)` wraps `record_replace`.
- `explore/play.py`: `Game.think` refuses a waiting state; `Game.lock_in` always holds side 0; a new `Game.replace`
  takes my pick. `replay()` applies a turn's saved `replace` pick, if the turn needed one.
- `explore/server.py`: `/api/play/replace` in `PLAY_POSTS`.
- `explore/static/player.js`: `Player` takes an `onEnd` callback, fired once when a turn's animation reaches its
  end (by playing there or by skipping to it), and once immediately for a turn with nothing to show.
- `explore/static/play.js`: the turn panel moves into `#panelbox`, created fresh inside the field's own `.fd` box
  every turn (since `Player` rebuilds `#turnbox` wholesale each time) so it overlays the field art without ever
  touching the page's layout. A `replace` question reuses the Switch stage's buttons and `slotHTML`'s view shape.
- `explore/static/play.css`: `#panelbox` docks absolute over the bottom of `.fd`; `.card.compact` is the slim aiming
  variant; a Hide/Show pill toggles it.
- `cases/play-back-order.json`, `tests/test_engine_state.py`, `tests/test_play.py`, `tests/test_play_server.py`:
  below.

**Contracts and constraints.**
- `waiting_options` is the one place "a real choice" is defined (§1): `itertools.permutations(bench, len(slots))`,
  a real choice whenever there's more than one. The page never computes this; it only draws the server's options.
- The engine never sees my pick (038): lock-in's mix and draw are unaffected by whether a replacement follows.
- Rust parity (§2) isn't touched, since the held path never reaches a search.

## Choices

- **Nothing comes in unseen (owner, after the first build).** The first build asked only when there was a real
  choice. In a 4-Pokémon game, though, that's usually just the first faint. Replaying `mine.json` against AyushXD
  30 times, a question came up 30 times and a silent switch-in happened 28 times, each with only one Pokémon
  waiting. To the owner that looked like the old automatic bug. Now a faint with anyone waiting always asks, even
  with one button. The same run then asked 60 times, with 0 silent switch-ins. Pivot moves follow the same rule
  through their label (decision 040), so the engine's choice list and Rust parity don't change. The same walk
  found that the aiming panel listed each foe once per Pokémon that could come in after a pivot move. Each foe
  now shows once.
- **Both the merged `play-back-order` walkthrough and the engine-bring-order invariant turned out not to need two
  browser cases.** The case schema (`cases.py`) lets `team` (mine) carry a per-mon `hp` override inline, but `vs` is
  only ever a team name or a file path — there's no way to start the engine's own lead low on HP from inside a play
  case without a second fixture file. Since nothing is visibly different about the engine's own replacement (it
  looks exactly like it always has), that half moved to an automated test
  (`test_request_replacements_holds_only_the_held_side`) instead of a second case, and 013's Acceptance was edited
  to match before this was built. The two-empty-slots scenario moved to automated tests the same way, for the same
  reason: reaching it needs two precise KOs in one turn, which a unit test pins exactly and a browser walk can't.
- **Static mock-ups of the panel's dock, called for under New UI (§8), were skipped.** The user asked to move
  straight to implementation; the real panel was built directly and is there to react to. Flagged here rather than
  silently dropped.
- **The replace click narrows exactly like a move pick already does** (`pickMove`'s `narrow`): clicking a bench
  Pokémon for a slot filters the remaining options to ones that agree, and sends the pick the moment only one is
  left. With exactly 2 bench Pokémon for 2 empty slots, that means one click decides both slots — the first pick
  already rules out every other assignment. The spec's "asks left then right" framing was the idea going in; the
  single-click result is what the existing narrowing pattern actually gives, and it's consistent with how a move's
  target and pivot already resolve, so the behaviour text wasn't forced to match the original wording.
- **No `arena` state for "waiting.**" Whether a side is waiting is read straight off `battle.sides[side].active`
  (an active slot still pointing at a fainted mon) — nothing new to snapshot or restore.
- **The last-turn card's "X comes in for Y" line** is built on the page from the `replace` option's own view, not
  echoed back by `/api/play/replace` — the page already has it from the moment I click.

## Tasks

1. **Engine:** `waiting_options`, `request_replacements(hold=)`, `finish_replacement`, `play_turn(hold=)`. Unit
   tests in `tests/test_engine_state.py`.
2. **Recorder:** `record_turn(hold=)`, `record_replace`.
3. **Server:** `api.py`'s `replace_view`/`replace`, `play.py`'s guarded `think`, held `lock_in`, new `replace`,
   `replay()`'s applied pick. `server.py`'s route.
4. **Page:** `player.js`'s `onEnd`; `play.js`'s `#panelbox`, `replacePanel`, `panelBody`, the Hide/Show toggle, the
   compact aiming panel, `pickReplace`/`sendReplace`; `play.css`'s dock and compact styles.
5. **Case and tests.** `play-back-order.json` rewritten; `tests/test_play.py`'s `test_play_back_order` walks the
   held state through `Game.replace` and the two refusals; `tests/test_play_server.py`'s `ReplaceServer` walks the
   same turn over real HTTP.
6. **Docs.** Decision 040, this file.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| Rust parity, explorer, replay, existing play tests | unchanged | unchanged: `tests.test_rust`, `tests.test_explore`, `tests.test_replay` all pass; every `test_play.py`/`test_play_server.py` test but the one rewritten passes with no other edit |
| Gate | — | 655 → 664 tests, all passing |
| `play-back-order`, turn 1 | Grimmsnarl faints and waits (2 real choices) instead of auto-filling | confirmed by `turn_one`/`ReplaceServer`: engine draw 76.2%, value +0.17, options Archaludon/Basculegion Male (197/197 each) |

**Walked** (through `play.Game` and the real HTTP endpoints, not yet a browser): the exact numbers above, plus that
`/api/play/think` refuses a waiting state ("choose who comes in first") and `/api/play/replace` refuses a pick
that isn't offered ("not a legal replacement").

**The page, driven headless.** The owner's first walk froze on "Sending in…" after a replacement pick. The switch-in
was pushed as its own game node, with no `reply`, and the battle log reads `reply` from every node, so `render()`
threw before the switch-in played or the next search started. Now the switch-in folds into its turn's node (its log
lines join that turn's), and the pick goes into the game record. Checked by running the real `play.js` in node
against a real play server, with a stub DOM and a stand-in field player: the old page froze in 4 of 4 low-HP games.
The fixed page finished 100 low-HP games with my team against 4 meta teams, with 94 replacement questions (4 of
them two-slot) and no freezes. Two of the 100 reached the 40-turn cap.

**Not checkable without a browser:** the panel's dock, the Hide/Show toggle, the compact aiming view, and the
field's switch-in animation after a pick. These need the owner's walk of `champions play --case play-back-order`.

## Gaps

1. **Static mock-ups weren't made** (see Choices). If the dock position (bottom vs. side vs. floating) doesn't read
   well in the browser, that's the first thing to revisit, and it's a CSS-only change (`#panelbox` in `play.css`).
2. **The browser walk is outstanding.** Everything server-side and the panel's own logic are tested; the visual
   result (does it actually sit "over the field" without crowding the sprites, does Hide/Show feel right) wants the
   owner's eyes before this is called done.
3. **Two-empty-slots case** has no seeded browser walk (see Choices) — only the unit test
   `test_two_slots_is_a_choice_of_who_goes_where`. If a person needs to see it happen, it needs a new case (and the
   vs-side HP limitation would need a small fixture team file).

## Rebuild notes (second build, from the spec)

- Built as described above: `waiting_options`, `request_replacements(hold=)`, `finish_replacement`, `record_replace`,
  `api.replace`, `Play.replace`, the panel inside the field's `.fd`, the Player's `onEnd`.
- **Order of the engine's own replacements:** with `hold` and a waiting side, neither side's replacement happens in the
  turn; `finish_replacement` sends in my pick then the engine's next in bring order, so a pick equal to bring order gives
  the exact game of a turn with no hold (a test pins it).
- `play-back-order`'s next panel asks Archaludon (now in slot 0) and then Charizard; the case text says so.
- The page was driven in a real browser (Playwright) through `play-back-order`: Hide/Show leaves the field's box
  unchanged, the replacement question appears after the replay, picking Archaludon puts it in Grimmsnarl's slot, the card
  and log add "Archaludon comes in for Grimmsnarl".
- The two-empty-slots question and the "asked left, then right" flow are covered by unit tests only.
