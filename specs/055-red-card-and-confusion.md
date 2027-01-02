# 055 Red Card said after its hit, and what lasts on a Pokémon on the board

Depends on 044 and 054. The owner, 2027-01-02: "I don't think we've modeled red card?", then "let's keep working first on taunt encore etc".

## What

- **An item that sent a Pokémon out can be said after the hit that set it off:** `garch dragon claw archa -20`, then `archa red card`. The
  page asks who came in for Garchomp. Eject Button works the same way.
  - If the turn can't be played again, because something was changed by hand, the line is refused and says where to put it instead.
- **The HP I type for a target that the hit sent out is that target's,** not the newcomer's: `garch dragon claw archa 80 eject button`.
  - The log gives the hit the damage I typed, with no "As seen" row after it, and the board says the item is used while the turn is open.
- **What lasts on a Pokémon is a tag on the board,** at rest and as the turn plays back: Confused, Taunted · 2 left, Encore: Rock Slide · 2 left,
  Disabled, Seeded, Substitute, Perish 3, Trapped, Drowsy and the rest of `labels.EFFECT_NAMES`.
  - Turns left show only where both players can count them. Confusion, a trapping move and a rampage show no number.
  - They share one line. When it is full, the newest stay and the last tag counts the others, named on hover.
- **The log says Perish Song once,** "Perish 3", and leaves each turn's count to the tags.
- **One the engine had fainted but I say survived keeps what lasted on it.** It had lost its Taunt, Encore or Perish count.
- **In both engines, Red Card works on an ally that hit its holder.** Red Card and Eject Button do nothing against a hit boosted by Sheer Force.

## Why

- In a real game the item shows after the hit, so that is when I type it.

## Cases

`play-red-card` and `play-effect-tags` (`python3 -m champions play --case play-effect-tags --closed-sheet`, and `--walk` to watch it).

## Contracts

- A Pokémon on every board, a step's too, has `effects`: the words of its tags, from `labels.effect_labels`, in the order they landed.
- A card of a real game's turn also lists a Pokémon the action sent out, other than its user, with `slot` null and `out`, the place it left.

## Non-goals

- Correcting a tag by hand. Only confusion can be told (`snapped`).
- Which of two such items goes first when one move hits both holders.
