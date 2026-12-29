# 040 Looks, the sheet switch, saved teams, the key log, and the new team preview and turn screen

Depends on 033 and 035. The owner's ask, 2026-12-29: build the features of `FOLLOW_ME_REBUILD.md` on main, in six
merges, with a human check on each. This is the first of them. It changes how the page looks and how a game is
set up, not the rules of a game. On the walk of 2026-12-29 the owner asked for the team preview and the turn screen of
their screenshots (1.13.49 and 1.14.06) in this merge too, for every game, with the Matrix behind ⌃M.

## What

- **Three Looks:** Classic, Soft paper and **Dusk**, picked from the top bar on every screen. Dusk is the default.
  Whichever one I pick is remembered by the browser until I pick another. The old ☀ Light / 🌙 Dark toggle goes.
  - Classic is today's light page.
  - Soft paper is a warm cream page.
  - Dusk is a warm dark page: my side blue, theirs pink (the screenshots of 2026-12-29).
- **The sheet switch**, in the top bar when no game is open: **Closed sheet · Open sheet · vs Engine**.
  - Closed sheet is `/closed-sheet` (027, 033).
  - Open sheet is a watched game where both sixes are known (024).
  - vs Engine is a game against MCTS (011).
  - It replaces the "vs MCTS / A real game" switch at the bottom of the team screen.
- **Load a saved team…**, a menu above my six and above theirs on every team screen.
  - It lists the team files under `teams/`, with DD (`teams/dd.json`) first.
  - Picking one of mine makes it my six.
  - Picking one of theirs makes it their six. On the closed sheet it fills in their name and the six species, and
    nothing else: their sets are still guessed.
  - Loading a team ends any open game, and any bring or lead search under way.
- **The key log** (as 059 asks). Every key pressed and every click is written to a file in `runs/keys/`
  (git-ignored), one file per game, with the page as it was just before it: the turn, the blank being filled (who
  moved?, whom?…), the text in the prompt, the menu (16 tiles at most) and the lit tile. A click keeps which tile it
  hit and how far down the menu. After an Enter, Tab or click: what the page said (a ✕ refusal) and the prompt as it
  ended up. Each line is written as it's logged or taken back. Text typed into a box elsewhere is not logged, only that
  a letter was typed. The log changes nothing on the page. `python scripts/clicks.py` reads the newest one: under each
  logged line, the clicks and refused Enters that went into it, then the totals (Tab against click).
- **Team preview, one layout for all three sheets:** My six | the middle | Their six.
  - Each card has a header in its side's colour (name and types), then its picture with its item, its ability and
    nature (with the stats it raises and lowers), and four moves two by two.
  - The middle on the closed sheet: "Adding to · Their six", their name, **Find** with the type filters and matches.
    On vs Engine it says what MCTS brings; on the open sheet that both sixes are known.
  - At the foot of the middle: **My four** as lead · lead · back · back, then **Start ▸**. On vs Engine it's the four
    I bring (required). In a watched game it's optional, picked by clicking my cards or pressing 1 to 6, and the
    first two are my leads at turn 0. On the closed sheet, ★ Best four (035's lead search) fills it.
  - Their empty slots say "+ adding here · find one in the middle" and "+ empty · click to add here".
- **The turn screen.** A watched game (closed or open sheet) has its own screen, drawn fresh as in the owner's
  recordings of 2026-12-29: flat panels and small type, nothing of the old field.
  - The board is a row a side ("Their side", "My side"). Each active shows its sprite, name, HP bar (mine as HP,
    theirs as a percentage), status, boosts and item. A flag says "• moving" or "✓ went already". The field
    conditions sit between the rows ("Sandstorm 5 · Trick Room 3"). Each row ends with its back ("Back · 2 unseen,
    could be"). While a turn is being written, the board has a dashed pink edge.
  - The logger sits under the board. The **Turn log** runs down the right: the turns before as one line each, opening to
    their lines, then this turn's lines under **Before anyone moved**, **Moves** and **End of turn**. A click on a
    line opens it again.
  - Against the engine, the turn screen is today's (the field that plays each step), until vs Engine moves to this
    screen (a later merge).
- **The turn entry: one line per action, typed as it reads.** "staraptor brave bird farigiraf 34" is Staraptor used
  Brave Bird on Farigiraf, which has 34 HP left.
  - The top of the logger is the line so far, with a gold blank for what's asked: **who moved?**, **did what?**,
    **whom?**, **who came in?**
  - Under it, on the left, the `>` prompt. Letters narrow the tiles on the right, and a space can sit inside a name
    ("brave bird"). **Tab** completes the part to the outlined tile and confirms it: the part fills in the line above,
    the prompt shows the full name, and the next blank is asked. **Enter** does the same; with nothing typed, Enter
    takes the outlined tile or logs the line. Under the prompt, each part says what it was read as ("bra = Brave
    Bird"). Backspace with nothing typed takes the last part back: an extra goes off, then the move, then who moved.
    (The keys are the owner's word: the recordings can't show them. Stills: `specs/img/040-rec/`.)
  - **A Mega is a line of its own:** `bl me` reads "Blaziken · Mega Evolve"; Enter logs it under Before anyone moved,
    and Blaziken's move is its own line after.
  - **The box is exactly what I typed; the suggestion is on the line above.** Every key stays in the box, matched or
    not ("✕ nothing here starts …" says so); the gold blank on the line shows the outlined pick ("Latios · Tab"). A
    name matches letter by letter, word by word (`ge fl` = Gengar flinched) or by initials (`rs` = Rock Slide).
  - **Damage, and only damage** (the owner's rating): the line reads `Kingambit −10% · Sneasler missed`, nothing more.
    `-10 -40` is what each target took, in screen order (their row first, left to right: their right before their
    left; then mine); a space moves on to the next target; `m` is a miss and `ko` a faint in a number's place; a plain
    number is the HP left. The user's own recoil isn't counted. A miss stays in its place on the line.
    ![damage](img/040-watched-damage.png)
  - **Follow-ons are lines of their own:** after a line is logged, the next "who moved?" offers, while typing, what
    else happened to it: `ki fl` → "Kingambit flinched", `ki cr` → "Kingambit crit"; Enter logs it.
  - **Esc with nothing typed goes back a step:** a line just logged opens again to fix (a Mega's line too); with
    something typed, Esc clears it.
  - **While typing, only the matches show, eight at most** (two by two), with "+N more · type on to narrow".
  - **A whole line in one go** (035): `la dr ki 50` then Enter. A word that starts no name commits the top pick of the
    word before it, and an HP after a name commits the name. Keys typed while the next blank draws are held for it.
  - **Who moved?** lists who has yet to act, fastest first. Enter takes the first. While I type, the moves of those
    yet to act are tiles too, each with whose it is, so a move alone names who used it (`dra` → Latios · Draco
    Meteor).
  - **Did what?** lists its moves, plus **switch** and **mega** first, so "bl sw fa" is a switch to Farigiraf before
    anyone moved and "bla me" is Blaziken Mega Evolving. The Pre-move / Mega / Moves tabs go.
  - After a move and its target, the logger asks "What Farigiraf took: HP left, -damage, miss or ko", and the HP left
    is typed as a number. Then **Finished · log it, or add an extra**: [log ↵] and the extras as tiles (miss, crit, a
    status, a stat, a lost item), all optional, each typed and Tabbed like any part. Enter logs the line ("Logged
    Blaziken's line").
  - Turn 0: "their leads came in: [their lead?] [their lead?]" with their six as tiles. My four from team preview
    already holds my leads. Naming their second lead starts turn 1.
  - A Pokémon fainted: "Who came in for Kingambit? [who came in?]", one at a time.
  - In the top bar: the title "Watched game · turn N", **↺ Clear turn** (start the turn's lines again) and
    **⏭ Next turn**. Next turn before every line is in says which are missing: "✕ Not the end of the turn:
    Blaziken, Latios and Kingambit have no line yet".
- **Ask the engine ⌃M,** in the top bar during a game: the Matrix takes the board's place; ⌃M again or Esc puts the
  board back. The Matrix is no longer always under the board.

## Why

- The owner played every game of 12-25 to 12-29 on Dusk, and changed the default to it on the P1 walk.
- With three ways to start a game hidden in two places (a URL and a switch at the foot of the page), the sheet is
  easy to get wrong. One switch at the top shows which one I'm on.
- DD was loaded by hand from a command line each time. A menu makes changing teams a click.
- The key log is how the guide's cuts were decided (what's never clicked). Logging from this merge on means the
  later merges can be checked against what's actually used.
- The owner, 2026-12-29: "I don't like the original look", with screenshots of the preview and turn screen to match.
- The key log: ⌃M board↔Matrix was pressed 1,284 times. The Matrix is a thing asked for, not always shown.

## Default

- The Look: Dusk.
- The sheet: as before. `/closed-sheet` is the closed sheet; at `/` the browser keeps the last choice.
- The key log: on.

## Check

- `champions play teams/dd.json --vs teams/conner-pietrusinski.json`. The page opens on Dusk with DD as my six.
  Clicking Classic, then Soft paper, changes the whole page, and a reload keeps the Look.
- The switch moves between the three sheets. Load a saved team… changes either six. On the closed sheet it fills in
  their six species.
- On the open sheet, pick four (1 to 4) and Start. Type "ki", Space, "sn", Space: turn 1 opens with "who moved?". Type
  "la dr ki", then "50", then Enter: Latios's line is logged under Moves, and Kingambit shows 50%. "bl sw fa" switches
  Blaziken out for Farigiraf under Before anyone moved.
- After a game is started, `runs/keys/` holds a file for it, with the keys and clicks just made.

## Contracts

- `POST /api/play/team {side: 0 or 1, path}` loads a team file under `teams/` as that side's six and replies with
  what the page starts from. A path outside `teams/` is refused.
- The page's start data gains `saved`: `[{path, name}]`.
- `POST /api/keys {log, events: [...]}` appends the events to `runs/keys/<log>.jsonl`, one JSON object a line. `log`
  is the page's id for the game: letters, digits and dashes.
  An event is `{t, screen, sheet, kind: key|click|line, turn, want, box, menu, sel}` with `key, mods` for a key,
  `act, label, i` for a click, `msg, after` after an Enter, Tab or click, and `how: logged|undone, text` for a line.
  Strings are cut at 300 characters, the menu at 16 names of 80; anything else is dropped.

## Non-goals

- The recordings' ⤓ Training lines, ⤓ Game, ↺ Turn 0, ⌨ Keys, ▶ whole turn, ↺ Start over and ⊞ Matrix per turn
  (cut by the key log, or later merges).
- "flinched" and "failed" as words in "did what?": the move's card still asks them.
- ✎ Edit and ✕ on my cards, adding to my six from Find, and Clear my/their six (never clicked in the key log).
- Their item or ability shown as it is revealed: the closed sheet's cards already do this (027).
- Anything that reads the key log back: that's for later specs.
