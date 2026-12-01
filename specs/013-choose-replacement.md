# 013 I choose who comes in after a faint, and the turn panel sits over the field

Depends on 011. Playing against the engine, when one of my Pokémon faints I choose who comes in and where, as in a
real game. The engine's side still sends in its next Pokémon in bring order. The turn's choices also move from below
the field into a panel over it, so I never scroll to act.

## Why

**The game chooses for me, and a real player never gets that.**
- Today the first of my waiting Pokémon in bring order comes in (011, "Fainting and the end"). The team screen says
  so: "3 and 4 come in in this order when one of your leads faints".
- Who comes in is one of the biggest decisions in doubles: the matchup on the field, Intimidate timing, and saving a
  Pokémon for later. Bring order fixes it before the game starts, so I play a different game from the one I'd play
  for real, and the engine is never tested against it.
- 011 left this out because a real decision point for both sides needs the engine's search to model it, with Rust
  matching Python. This spec gives only me the choice. The search still assumes bring order for both sides at any
  faint inside its tree (see Non-goals).

**The turn panel is below the field.** The field fills the screen, so after every turn I scroll down to the panel,
then back up to watch, and aiming means scrolling up to click a foe. A choice after a faint would be one more trip.

## Behaviour

**The turn panel over the field**
- **Playing a turn,** the panel ("What will X do?", Fight / Switch / Mega Evolve, the moves, my picks and Lock in)
  sits over the field, docked over my side, rather than below it. The last turn's card and the battle log stay
  below the field.
- **It waits for the turn to finish animating.** It comes up when the field's replay of the turn ends, or as soon
  as I skip to the end. The engine's next search still starts as soon as the turn is played (011).
- **I can hide it** to see the field, with a Hide / Show toggle on the panel. Hiding and showing never moves the
  field or anything else on the page.
- **Aiming,** the panel shrinks to one line ("Click a foe on the field, or pick here", with the targets as buttons),
  so every foe the move can hit stays visible and clickable.

**Choosing who comes in**
- **When one of my Pokémon faints and anyone is waiting,** the turn ends with its slot empty, and the panel asks
  "Who comes in for Grimmsnarl?". Each waiting Pokémon is a button: its chip, its HP, "comes in".
- **Nothing comes in unseen** (owner, 2026-11-30: a silent switch-in looked like the old automatic bug). With only
  one Pokémon waiting, the question still comes up with that one button. Two empty slots with one waiting: it
  goes into the left slot, as before, and is still asked. Choosing which slot it fills is a later rule.
- **Pivot moves too.** U-turn, Flip Turn and Parting Shot always end with "Then send in:", even when only one
  Pokémon is waiting. Aiming offers each foe once, not once per Pokémon that could come in after.
- **Two empty slots:** the panel asks for the left slot, then the right, with the same dots as the move picks. The
  second question offers only who is left.
- **The engine's side doesn't wait on me, and doesn't see my pick.** Its replacements in the same turn use its bring
  order. Both sides' Pokémon come in together, in the order the game sends them today, once I pick. So switch-in
  effects such as Intimidate happen in the same order as if nobody had chosen.
- **After I pick,** the field plays the switch-ins (003's player, which already labels them "replaces the fainted
  Pokémon"), the log adds them to that turn, and the next turn's panel opens.
- **The last-turn card** names my pick: "Basculegion comes in for Grimmsnarl".
- **When the game is over** after a faint, nobody is asked.
- **The team screen** now says "1 and 2 lead · you choose who comes in when one faints · MCTS sends in its 3, then 4".

## Acceptance

### Cases

**`play-back-order`** (rewritten: its old premise, that bring order decides, is exactly what this spec changes).
A play case (`python3 -m champions play --case play-back-order`), seed 1, the engine fixed at 4,000 iterations.
Player 1 is LexiconVGC, Grimmsnarl starting at 1 HP, brought Grimmsnarl and Charizard to lead, then Archaludon,
then Basculegion. Player 2 is JoeUX9. The builder walks it and writes the exact look-for text, HP and damage it saw
before hand-off.
1. Before turn 1, the turn panel sits over the field, docked over my side; the last-turn card and log are below.
   Hide shrinks it to its title bar and Show brings it back, and the field doesn't move.
2. Turn 1: Grimmsnarl Light Screen, Charizard Protect. Lock in. The field replays the turn: Grimmsnarl faints to the
   engine's attack. Then the panel asks "Who comes in for Grimmsnarl?" with two buttons: Archaludon (its full HP)
   and Basculegion (its full HP). There's no Lock in, and the engine's side doesn't change while I choose.
3. Clicking Archaludon plays one switch-in on the field: Archaludon enters Grimmsnarl's slot. The last-turn card
   reads "Archaludon comes in for Grimmsnarl", and the turn-1 log ends with it. The next panel asks "What will
   Charizard do?", then Basculegion; Basculegion is left on the bench.
4. Reload and play the same turn 1, but click Basculegion instead: it comes in for Grimmsnarl, and Archaludon is
   the one left on the bench.

### Automated
- The engine's own replacements still follow its bring order, unaffected by holding my side: a turn played with
  `hold=0` sends in side 1's next bench Pokémon exactly as a turn played with no hold does.
- With no held side, every turn plays exactly as before. The Rust parity run and the existing play, replay and
  explorer tests pass unchanged.
- The options for a held side are every way its waiting Pokémon can fill its empty slots: 1 for 1 slot and 1
  waiting, 2 for 1 slot and 2 waiting, 2 (the two orderings) for 2 slots and 2 waiting, and 1 for 2 slots and 1
  waiting (the left slot). With nobody waiting, nothing is held.
- The replace endpoint refuses a pick that isn't one of its options, and think refuses a state that is still
  waiting on my pick.
- A game record with a replacement pick replays exactly (011's replay check); one missing its pick is reported,
  not silently skipped.

## Contracts

- **`POST /api/play/lock`'s reply** gains `replace` when I must choose: {`slots`: my empty slots, `options`: each
  {`pick`: one waiting Pokémon per slot, `view`: chips and which slot each fills}}. It is null otherwise. The state
  it returns is the end of the turn with my slots still empty and waiting.
- **`POST /api/play/replace`** {`state`, `pick`} sends in my pick and the engine's waiting replacements. It replies in
  002's step shape (state, before, after, field, steps, log, winner, turn), and its steps are one `replace` group.
- **`POST /api/play/think`** refuses a state that is waiting on my pick: "choose who comes in first".
- **The game record (011)** gains, per turn, my replacement pick when there was one.
- **The engine decision (by role):** a turn can be played so that one side's replacements wait; then a separate
  step sends in that side's chosen Pokémon and the other side's next in order, in today's order. Played without a
  waiting side, the turn is exactly today's. Record it as a numbered decision in `docs/DECISIONS.md`.

## Constraints

- **One copy of every rule (§1).** The server says whether I have a choice, what the options are and whether a pick
  is legal. The page only draws them.
- **Python is the reference (§2), and Rust is untouched.** A waiting state is never sent to a search. Rust's
  replacement rule stays first in bring order, and so does Python's when no side waits.
- **The engine never sees my pick.** Its turn's mix and draw are fixed at lock-in, before I'm asked.
- **Deterministic (§3).** The same seed, choices and replacement picks give the same game.
- **Reuse, don't redraw (011).** The popup is 011's panel moved, not a new one. The replacement buttons are the
  Switch stage's buttons, and the switch-ins are the explorer's field steps.
- **New UI from static mock-ups first (§8).** Before wiring, 2–3 static mock-ups of the panel over the field
  (docked bottom, docked side, floating), shown on `play-tour`'s field with the real components, for the owner to
  pick from. Include the aiming bar and the "Who comes in?" question in each.
- **No layout jumps.** Showing, hiding, shrinking or changing questions never moves the field.

## Non-goals

- **The engine choosing its own replacement,** and the search modelling anyone's choice of replacement inside its
  tree. Both still use bring order. That needs a real decision point in both engines with Rust parity, which is a
  later spec.
- **Choices after Eject Button, Red Card or Dragon Tail.** They stay as 011 has them.
- **Choosing who comes in after a pivot move** (U-turn, Parting Shot). 011's menu already names who comes in.
- **The explorer.** Its Step still sends in the first waiting Pokémon.

## Measures

- How often I'm asked: the share of `play-tour`-style games (seed 1–20, me playing the engine's own top pick) with
  at least one replacement question. Expect about half or more; record it.
- Time from my pick to the next panel: the replace step plus starting the next search. Expect well under a second.

## Open questions

- **Where the panel docks:** the owner picks from the mock-ups. Default: bottom, over my side.
- **Whether the panel appears before the animation ends:** default no. It waits, and skipping to the end brings it
  up at once.
- **Undoing a replacement pick before the next turn:** default no. The pick is final, like a lock-in.
