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
    theirs as a percentage), status, boosts and item. A flag says "• moving" or "✓ moved". The field
    conditions sit between the rows ("Sandstorm 5 · Trick Room 3"). Each row ends with its back ("Back · 2 unseen,
    could be"). (The board had a dashed pink edge while a turn was written; 045 took it off: that is Trick Room's.)
  - The logger sits under the board. The **Turn log** runs down the right: the turns before as one line each, opening to
    their lines, then this turn's lines under **Before anyone moved**, **Moves** and **End of turn**. A click on a
    line opens it again.
  - Against the engine it is the same screen since 041: the field that plays each turn is its board, my two choices are
    typed as lines ("heat fl zard"), and Enter locks them in once both are there.
- **The turn entry: one line per action, typed as it reads.** "staraptor brave bird farigiraf 34" is Staraptor used
  Brave Bird on Farigiraf, which has 34 HP left.
  - The top of the logger is the line so far, with a gold blank for what's asked: **who moved?**, **did what?**,
    **whom?**, **who came in?**
  - Under it, on the left, the `>` prompt; on the right, the menu for the word being typed. (Stills of the
    recordings: `specs/img/040-rec/`.)
  - **The whole line is read at once** (rebuilt from the owner's other computer: 035, 045, 051, 062, 064, 072).
    `static/reader.js` reads the box against the turn; Enter tells the engine what I said: who and the move, then each
    outcome I named, then each HP. What I didn't say is taken the likely way (the engine's TellingRng): it hit, no crit,
    no burn. There is no damage step, no "could it move?" step and no follow-on lines.
    - A word matches by its start, inside the name (`zard`, `chomp`), word by word, by initials (`rs`), or with slips
      (1 at 4–6 letters, 2 at 7+; a swap is one: `grahcomp`, `rok slide`). A word nothing matches is skipped and says
      why; the line still logs (`zard xyzzq overheat -30 chomp`).
      All of a name's initials beat another's start (`fo` = Fake Out, not Focus Blast); a slip spans words only when
      each has 3+ letters (`ga rs` is Garchomp, Rock Slide); the mover's name typed again, with it already in the box,
      says nothing new (`ga` isn't read as Garchompite Z).
    - Numbers: mine in exact HP (`112`, `-40`, `112/155`, `full`), theirs in % (`50`, `-30`, `40%`); rough reads
      `~70`, `60-75`, `70+`, `half`, `green`, `yellow`, `red`. A number goes to the target named just before or just
      after it (`fari -30 chomp -10`, `-30 chomp`); the rest go in screen order.
    - Who moved, named again after its targets, takes an HP of its own: `skarmory brave bird kingambit 147 skarmory 1` is
      1% left after recoil; `ko` if it fainted. Theirs knocked out by its own move is asked about before the line logs (078).
    - Extras on the line: `miss`/`m`, `crit`, `immune`, `ko`, `brn` `par` `slp` `frz` `psn` `tox`, `atk-1`…, `flinch`.
      A loose crit or status goes with the number before it (`-10 -30 crit`).
    - Their item or ability on the line (`fari -60 sitrus`), or alone (`chomp rough skin`), on a closed sheet.
    - `grimm flinched` is the flinched one's own line; the roll that caused it this turn is told, and with no cause
      it's refused. `x stuck` is a "couldn't move" (paralysis, sleep). A repeat Protect needs `worked` or `failed`.
    - Mega is on the move line: `zard me heat wave …` or `zard heat wave … me`. `la sw fa` is a switch.
    - Side words: `my`, `their`, `opp`; a mirror's bare name asks which side.
    - A move alone names who; when two share it, the one I log it with most, then the fastest, marked "guess";
      ⌥⏎ takes the other.
    - Moves off its four read after the four (their learnset, on a closed sheet).
    - Habits: the names my words became, and who I log each move with, rank the menu next time (localStorage).
    - Refused in words: a fainted target, a miss on a move that can't miss, a crit with no roll, a flinch nothing
      caused, an HP above its max. Words this engine can't play yet (`confused`, `failed`, `illusion`, `trace`) say
      so and aren't guessed.
    - Each logged line goes into the key log with what it was typed as and read as (training lines).
  - **Type icons:** the games' current type symbols (terastal.net/type-symbols), the white glyph cut out at 128 px
    and drawn on each type's colour. ![type icons](img/040-type-icons.png)
  - **Team screen (owner's ratings):** the side cards are 430 px at most, the middle takes the rest. The picker shows
    three columns and as many rows as fit, with no scrollbar showing. Clicking a match or a type works in the middle
    column, and a double-click adds once. Type icons sit in proportion, and the sprites (128 px renders) are drawn
    smooth, not pixelated. Basculegion-M and both Indeedee are Pikalytics' renders like the rest, saved by hand (Pikalytics
    now refuses scripted downloads).
    ![team screen](img/040-team-screen.png)
    The picker's matches are square tiles, as in the owner's recording: the sprite, its types in the corner, the name
    and share under it; the lit one gold. ![picker tiles](img/040-picker-tiles.png)
    Twelve at most: before any filter, the twelve most used; with a name or a type, nothing until twelve or fewer fit
    ("41 fit · type more, or pick a type…"). Enter and ↑↓ go by what's shown.
    The cards' picture: a 64 px sprite with the item on one line under it, never broken mid-word; their cards get a
    wider picture column for the likely items and shares. Icons are served `no-cache`, so a replaced icon shows at
    once instead of the browser's day-old copy. ![team cards](img/040-team-cards.png)
    The page is drawn at 110% by default (`--pagezoom`), the size the owner had set by hand; at a browser's 100% the
    preview fits one screen with six a side: the columns take the window's height and the
    cards share it (padding and sprites give, not the type); their column is the widest, so long moves read whole,
    and their cards show their two likeliest items; the type filters sit in two rows of nine.
    ![fits one screen](img/040-team-fit.png) The closed
    sheet is the default: `/` serves it, and Open sheet / vs Engine live at `/open`.
    A closed sheet starts only with all six of theirs named: Start stays greyed with "Name all six of theirs first".
  - **Tab locks a word, Space keeps it open:** Tab (or a tile click) takes the top pick and turns the word into a chip
    in the box, as the name it meant (`la⇥` → [Latios]); words typed before it stay as typed. Space only separates
    words, which are still read with the whole line. ⌫ on an empty box opens the last chip again as it was typed;
    ^U clears chips and all. At Enter every word is kept as typed → meant, with how it was settled (tab, click,
    space) and, for a word ⌫'d and retyped, what it was before: `runs/feedback/typed.jsonl` (append only) and the key log.
    ![Tab locks](img/040-tab-locks.png)
  - **Target slots:** after the move, the line stubs a slot for each Pokémon it can hit, with its icon, in screen
    order (their row first, left to right): `bl rs` → [Kingambit −?] [Sneasler]. They fill one at a time, the open one
    gold; a number fills its slot as it's typed, `m` / `ko` take a slot, a named target fills its own. A one-target
    move with none named offers the foes (dashed) under "whom?"; with one foe left, it's that one.
  - **A line in parts:** with a target's slot still open, Enter keeps what was typed and asks for the next one
    ("↵ next: Sneasler −?"): `bl rs↵` → Kingambit −?, `-10↵` → Sneasler −?, `-40↵` logs it. Every target is said:
    nothing is logged with a slot open (`-0` if it took nothing, `m` for a miss). A status move asks for no number.
    A target that Protected (or Detected) this turn takes −0 on its own, and a loose number passes it by.
  - **The end of the turn stands out:** a gold band over the entry, "END OF TURN 1", with what the engine has happen
    then ("Blaziken's Speed rose by 1", or "nothing happens") and "Enter logs it"; the turn log's End of turn part is
    outlined and shows those lines before they're logged. Nothing is left to enter: an HP only if one was different.
    ![end of turn](img/040-end-of-turn.png)
  - **A flinch logs itself:** one that a move made flinch before it moved (Fake Out) loses its turn with no line typed
    ("Logged Incineroar's line · Blaziken flinched"). The engine leaves out a flinch on one that moved already or
    has Inner Focus.
  - **Shapes in the log** (the line and the turn log, with a legend): a Pokémon is a round pill with its icon and side
    colour; an action (move, Mega, switch) a square chip; a status or effect a hexagon tag, coloured by kind (burn,
    paralysis, poison, sleep, freeze, confusion, flinch, crit, miss, stat, item, KO); HP a bold number.
    ![shapes](img/040-shapes.png)
  - **`bl me` alone is a line of its own** (the owner's entry note): "Blaziken Mega Evolved", and Blaziken stays in
    "who moved?" for its move. `bl me rs …` still logs both in one line.
  - **The turn log says what wasn't said:** under each line, "⚙ expected, not said: hit Kingambit · no crit · no
    flinch · Sneasler's damage: the usual roll", so a result the engine filled in is never mistaken for one I typed.
  - **The keystroke tracker:** shown only while Entry notes is on (the counts are in the key log either way), under the box, "⌨ this line 14 keys · 1 Tab · 2 ⌫ · this turn 52 keys over 4 lines
    (13 a line)". Each logged line's counts go into the key log; `scripts/clicks.py` totals keys a line.
  - **Entry notes, apart from the page's 👍👎:** "✎ Entry notes" in the logger turns on a box: what should this line
    (or the last one logged) do? ⌘↵ saves it to `runs/feedback/entry.jsonl` and `entry.md` with the line, what it was
    read as word by word, anything skipped or refused, and its keys. `python scripts/entry_notes.py` lists them;
    `--tests` prints each as a reader test stub. `POST /api/entry-notes {note: {want, typed, read, …}}`.
  - **No engine arc in a watched game** (the owner's rating).
  - **The box is exactly what I typed;** the line above shows what it reads as, with the menu's top pick in its gold
    blank ("Overheat · Tab"). Tab completes the word; the menu shows eight at most. Enter logs; ^U clears the box; Esc
    with text does nothing, Esc (or ⌫) on an empty box opens the last line again with its text. Only the last one left
    to act is put in the box for me; Enter on an empty box takes no one.
  - Turn 0: "their leads came in: [their lead?] [their lead?]" with their six as tiles. My four from team preview
    already holds my leads. Naming their second lead starts turn 1.
  - A Pokémon fainted: "Who came in for Kingambit? [who came in?]", one at a time.
  - In the top bar: the title "Watched game · turn N", **↺ Clear turn** (start the turn's lines again) and
    **⏭ Next turn**. Next turn before every line is in says which are missing: "✕ Not the end of the turn:
    Blaziken, Latios and Kingambit have no line yet".
- **Ask the engine ⌃M,** in the top bar during a game: the Matrix takes the board's place (046: covers the screen); ⌃M again or Esc puts the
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
