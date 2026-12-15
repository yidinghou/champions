# 032 build

## Plan

Table entries first, then new effect keys for power and stat rules, then the few that change the turn. Each ability
goes where its kind already lives (calc, entry handlers, hit handlers). Rust beside each, with parity rule sets.

## Choices

- A move that changes power by the user or the field is rewritten when it starts (`adjust_move`); one that depends on
  the target, as it hits (`against`).
- Sucker Punch reads the moves chosen this turn, which exist only while the turn runs. Since the merge with 027–029 it
  is the tournament teams' `needs_attack`, reading `arena["choices"]` (decision 057).
- Battle Bond's "once a game" is a `bonded` volatile that survives switching.
- Base Greninja with Battle Bond, which sampled sets can have, plays as the Bond form: the two have the same stats.

## Tasks

1. Moves, abilities, tests, parity sets, case and docs.

## Measures

- Share of M-D usage the engine plays (Pikalytics, species with 1% or more): moves 83% to 97%, abilities 75% to 98%,
  items 99.9%.
- Most used set (ability, item, four moves) fully playable: 42 of the top 48. (Before 034; it adds Garchomp's and
  Metagross's Stomping Tantrum. Moves played rose to 98.2% with it.)

## Gaps

- The six others: Garchomp and Metagross (Stomping Tantrum, since played: 034), Sylveon (Hyper Beam), Gengar (Perish Song), Golisopod
  (Emergency Exit), Glimmora (Toxic Debris).
- Commander beside Dondozo raises "not modeled".
- Immunity and Water Veil stop the status but don't cure one already there.
- Psychic Terrain still doesn't stop a Prankster move; Armor Tail does.
