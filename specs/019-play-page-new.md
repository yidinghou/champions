# 019 The play page at /new, and the only page: the explorer, the old play page and the live tracker go

Depends on 011 (play), 013 (who comes in), 016 (the hint and the Matrix), 017 (team preview) and 018 (the server
holds the game). The owner, 2026-12-04: "I want to work on the UI from scratch … ignore past specs on UI, but take the
required ones"; of a design form, "this is too many decisions … maybe we build first then infer", with a 👍 or 👎 and
a why on each part. Then, 2026-12-05: "We eventually want to just use new", and the MVP is play against MCTS and a
real game (021).

## What

- **`champions play TEAM.json`, or `--case NAME`, opens `/new`.** `/` and `/play` lead there.
- **The team screen:** my six as team-sheet cards (types, ability, nature, four typed moves, the item), brought in
  order by click or number key, beside the engine's six with their full sets. Enter starts.
- **The battle screen:**
  - **The top bar:** "You vs MCTS", the game's arc (one mark per state, with MCTS's value from my side), and a
    thinking line ("MCTS thinking · 5 s · 45,000 iterations · reads +0.61"), which says so in a case with fixed
    iterations and doesn't tick.
  - **The field:** their two on top, mine below, each a sprite that acts out each step (a lunge, a hit, a shield, a
    faint), with its plate beside it. Each side's four stand in a column at the field's left, the two out bright with
    their HP. Under it, the step's narration and a turn player (Space, ← →, R replays, ½× to 2×).
  - **An evaluation bar beside the field,** like a chess engine's: green fills by my share of the value. After the
    floor (1 s) it reads the running search once a second, settles at lock-in, and reads +1 or −1 at the end.
  - **Choosing, one Pokémon at a time,** in a window at the field's bottom right that covers none of the Pokémon:
    Battle or Switch, its four moves stacked, then a target or who a pivot sends in; Mega is a toggle, and the other
    Pokémon opens after a pick. Each move shows its category, power, PP and how effective it is as a multiplier, one
    label when both foes take the same, else one per foe. A move it can't choose stays greyed, with the engine's
    reason (Encore, Disable, Taunt, a Choice lock, a charge). Keys: a number presses what shows it; Esc or Backspace
    goes back; Tab, the other Pokémon; Enter locks in; F, S, M and H press Fight, Switch, Mega and Hint.
  - **The side column:** the hint (016's rows), the last turn's card (both sides' picks, and the engine's "its top
    pick (42%)" or "drawn from its top 4 (14%)"), and the battle log.
  - **The Matrix panel** (016): while I choose, the turn's table as MCTS has it ("What MCTS thinks · turn 3
    (searching)"), refreshed with the bar; after lock-in, that turn's own. A state's mark on the arc shows its turn's.
  - Who comes in after a faint (013), and the end with Play again: the same teams, the next seed.
- **Any part can be rated:** hover it, press 👍 or 👎, and say why. "Copy as Markdown" gathers every rating, and the
  server keeps them where Claude reads them.
- **One page, and only what the MVP uses.** The old play page, the explorer (`champions explore`, its Analyze, Step
  and set editor), team Save, the live-game tracker (`champions live`) and the static play mock-ups in `tools/` go.

## Why

- **The old page was the explorer's board, editor and field, reused (decision 038),** and the owner wanted the
  battle redrawn from scratch. Its turn panel docked over my side, so choosing hid my own Pokémon, and nothing said
  how effective a move was.
- **The evaluation showed only after lock-in,** so the game's arc was invisible while I played. A read takes 0.6 ms
  and changes nothing the engine does.
- **Two pages meant every play change twice.** No MVP path reaches the explorer, the old page, the live tracker or the
  mock-ups: about 7,600 lines, and a third of the test suite's time (117 s before, 78 s after).

## Default

The live evaluation and the live Matrix are on. The owner, 2026-12-02: "on the top of the UI I want to have a live
MCTS measurement of the board position +- like chess"; and 2026-12-04, on the first build of this page: "I can't see
the MCTS matrix". It overrides "no running numbers" (015) for the value, the turn's Matrix, and the thinking line's
time and iterations.

## Case

- **`play-moves`:** `python3 -m champions play --case play-moves`. My rain team against JoeUX9, seed 1, turns 1 and 2
  pre-played, so turn 3 has every label: Pelipper and Archaludon against Garchomp and Incineroar. Watch Weather Ball,
  Water in the rain, read 1× on Garchomp and 2× on Incineroar; Electro Shot 0× on Garchomp; Snarl ½× on Incineroar;
  and Esc, Tab, the number keys and Enter through to turn 4.
- **`play-hint`:** the bar after the floor, the Matrix panel searching while I choose, a mark on the arc per state,
  Hint's six rows, and turn 1's table after lock-in, which its mark brings back.

Their look-for lines are in `cases/`, walked on `/new`.

## Contracts

- **`champions play [TEAM.json] [--case NAME] [--vs NAME|FILE] [--seed N] [--floor S] [--cap-mb MB] [--preview S]
  [--port P] [--no-open]`** serves `/new` and opens it. A team file that doesn't exist is refused, naming it.
- **The page computes no battle rule:** it draws `GET /api/play` and sends 018's posts.
- **The menu** gains, per slot:
  - `eff`, per move id: one entry per foe on the field, left to right, {`i`: the foe's team index, `x`: the
    multiplier}, or null for a move with no matchup. The multiplier is the engine's own rule, asked of the battle as
    it stands: the move's type as used now (Weather Ball, an -ate ability), and 0 when the foe absorbs it or is immune
    (Levitate, Water Absorb, Bulletproof count);
  - `unusable`, per move id: the engine's reason it can't be chosen.
- **A move step has `guard`** when the move is a Protect-like one, so the page draws a shield.
- **`POST /api/feedback`** {`markdown`, `state`} writes `.tmp/ui-feedback.md` and its state; `GET /api/feedback`
  returns {`state`}, null when nothing is saved.
- **Gone:** `champions explore` and `champions live`; `/api/analyze`, `/api/step` and `/api/edit`;
  `/api/play/check` and `/api/play/save`; the `/play` page and its files; `tools/`.
- **The explorer's cases stay in `cases/`** as data; nothing opens them.
- **Docs:** the constitution says play, not the explorer (§1, §4, §7, §8 and §9).

## Non-goals

- Editing sets on the page: a team is a file.
- Reviewing a saved game, or playing on from a past state.
- Item art: items are initials badges.
- Removing the joint search, its Python reference or the mechanic catalogue.
- Turning the explorer's cases into play cases.
