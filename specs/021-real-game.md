# 021 A real game: after I lock in, I say what happened, in the order it happened

Depends on 013 (who comes in), 018 (the server holds the game), 019 (the page) and 020 (saved games). The owner's
ask, 2026-12-04: "after I lock in moves to record the turn and what the opponent did … and then I'll say which order
things happened and what moves and what side effects." Asked who the opponent is, they picked "a real game, toggle
at Start"; asked how a record becomes the next state, "the engine replays it, forced". Then: "I don't want the
opponent to move yet… I want to select the order of moves after I lock in", and "I do not know which leads or which 4
are picked until it plays out".

## What

- **The team screen has "vs MCTS | A real game".** In a real game Start needs only my four. The battle screen then
  asks "Who did they lead with?", and Begin, once both are picked, brings their leads in.
- **Their back two stay "?" until they come in.** Their column lists all six, the seen ones in full colour. The
  engine plays a guess in each unseen slot (their file's bring, else its first four), which the page never shows.
  When one of theirs switches in or is sent in for the first time, the window offers any of their six not seen yet,
  marked "first time out": the guess is confirmed, or another takes its place.
- **Lock in plays nothing in a real game.** A window down the field's right asks one question at a time, and the
  side column logs the turn so far, a line per action, any of which reopens it:
  - "Before anyone moved": whether each of theirs that can Mega Evolve did;
  - "Who moved first?": I click the Pokémon in the order they moved, on the field or in the window. A switch of mine
    is placed first for me. A move I said goes ahead of placed moves of lower priority by itself, and says why
    ("↑ priority +4");
  - a Pokémon of theirs is asked "What did it use?" only when its turn comes; one that never got to move (it
    flinched, or fainted first) needs no move;
  - each Pokémon's card says what the engine has happen, in stages: what it used; then, per target, hit or miss, the
    number of hits, the HP left (a slider over what the 16 rolls can leave) and a crit, no or yes; then everything
    else it caused. A dashed chip is the engine's assumption, a solid one what I said;
  - Enter locks each card before the next Pokémon is asked; a change unlocks that card and those after it. Then
    "That's the turn. Check it, then Done";
  - "Who did they send in?" when one of theirs faints.
- **Every change asks the engine again,** so later rows follow: a crit that knocks one out leaves its move unmade.
- **Keys:** number keys answer the question, M their Mega, Esc or Backspace undoes the last step. On a card, ↑↓ move
  a ring through its controls, ←→ change the ringed one, Space flips a chance.
- **MCTS keeps thinking** for the hint and the bar. The turn keeps its Matrix, with their column marked when its
  search had their pick, and the last-turn card says what share MCTS gave it, or "didn't move".
- **A finished real game saves** like any other (020), titled "a real opponent", and replays from what I said.

## Why

- To play a real opponent with the engine beside me: its hints and value on the position as it really is.
- In the game a turn is seen one Pokémon at a time, so the record is said that way, and nothing is asked before the
  game would show it.
- The record answers the engine's own draws, so the state never leaves its rules, and what the engine already knows,
  like priority, is never asked.

## Default

| Setting | Default | Why |
|---|---|---|
| The opponent | vs MCTS; the browser keeps the last choice | Play as before unless I say it's a real game. |
| Their back two, until seen | Their file's bring after the leads, else its first four | A guess either way; a first time out replaces it. |
| A chance nobody told | Its likely outcome: a chance of 50% or more happens | The owner picked "anything you don't enter goes the likely way". |
| A damage roll nobody told | 93, the middle of 85–100 | The likely way for a roll. |
| A 2–5 hit move nobody told | 3 hits | 2 and 3 are as likely; 3 is nearest the mean of 3.1. |

## Case

`play-real`: `python3 -m champions play --case play-real`. The Rain team against JoeUX9, seed 1, 20,000 iterations a
turn. Its look-for lines are in `cases/play-real.json`. Watch: Start with my four alone, then their two leads; Lock
in asking "Who moved first?"; Farigiraf asked what it used only once placed, a Protect said after Fake Out moved
ahead by priority, and the flinched Charizard needing no move; the HP slider, a crit that knocks Charizard out, and
"Who did they send in?" holding Done, then Sylveon, out for the first time.

## Contracts

- **`start`** with `real: true` takes only my `bring`, and `now` is {`kind`: "leads"}. **`leads`** {`leads`: 2
  indexes into their six} opens turn 1. A real game searches no preview. The game adds `real`, `vs_bring` and
  `unseen` (the guesses among their four).
- **`reveal`** {`species`}: one of their six not among the four takes the place of the last guess never seen, and
  the turn opens again on it, my lock-in and hints kept. Refused once all four are known.
- **`now`** adds {`kind`: "record", `picks`, `mine`, `theirs` {`menu`, `pairs`, `refused`}}.
- **`unlock`** {} and **`record`** {`theirs`, `mega`, `order`, `told`, `sends`} reply {`game`}; **`expect`**, with the
  same body, replies the turn as said so far: {`order`, `draws`, `steps`, `before`, `arena_before`, `board`, `log`,
  `winner`, `sends`}. A move of theirs not said plays as a stand-in, and an `order` row moved up by priority has
  `ahead`.
- **A draw** is {`key`, `user`, `target`, `kind` (chance, roll, hits or pick), `text`, `value`, `told`}; a key is
  `label|user ref|target ref|n`. `told` maps keys to true, false or a number.
- **`record` refuses in words** until each Pokémon that acted is placed, each of theirs that moved is said, and who
  they sent in is said.
- **A saved real turn** keeps `real` {`told`, `order`, `sends`, `unseen`}, and the file's `play` has `real: true`.

## Non-goals

- One of their back two coming in for the first time through a pivot, Roar or Red Card.
- Learning their sets: a hit no roll explains shows as a slider that can't reach what I saw.
- Sleep, confusion and trap lengths, or anything the engine doesn't draw, like Quick Claw.
