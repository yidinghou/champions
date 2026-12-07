# 022 Nobody sees where a charge is aimed: build file

## Plan

Rust `slot::hide_aims` at the root of each iteration: the aim of a pending charge is drawn among the foes' slots and the release
choice and the charge's own target are set to it. Python `real.py`: their charge start has one option, no target, `charges`; the
release's aim is a `pick` draw told as `aim|SLOT`; `play_recorded` holds a recorded release at its saved aim. The page writes
"(aim unseen)" and shows the aim as a row of buttons on the card.

## Choices

- The draw is at the root only, as the spec says, and for every side's pending charge (one rule).
- The aim's key is `aim|THEIR SLOT`, as the spec says; its draw leads the draws of that Pokémon's row.

## Tasks

1. The root draw and its gate check (the search is the same for both aims).
2. The record's `charges`, the aim draw, the told refusals, replay.
3. Cases `play-hidden-aim`, `play-real-aim`; decision 048.

## Measures

| Measure | Expected | Measured |
|---|---|---|
| The search for the two aims | the same, number for number | equal: engine's columns 45.9%, 30.8%, 11.7%, 7.8% and value +0.75 either way |
| Mix at a charged `play-hidden-aim` position | 75% / 85% (the spec's own case) | not measured (the case's position differs) |

## Gaps

1. The spec's `play-hidden-aim` position (the Rain team against JoeUX9, turn 1 pre-played) is not the one built here: Pelipper's
   rain would skip the charge, so the case brings Archaludon and Grimmsnarl.
2. The spec's 97% / 52% dodge numbers before the change were not measured; the gate check is that the two aims now give an
   identical search.
