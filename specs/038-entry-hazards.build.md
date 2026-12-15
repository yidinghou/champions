# 038 build

## Plan

Python first: `engine/hazards.py` (lay, clear, on entry), called from `send_in` before the ability; the `hazard` and
`mortal_spin` effect keys; Toxic Debris on `on_damaging_hit`; the `foeSide` target kind; Magic Bounce for a side move;
a replacement that faints to a hazard replaced again; the log words and chips. Rust beside it, line for line. Then two
parity rule sets, the catalogue entry, tests, the case and its walk.

## Choices

- **Layers live in `side.conditions`** under the hazard's name, so the state dump, the digest, the search key and the
  catalogue's `sides` setup carry them with no new field. The countdown (`screens.tick`) only walks the timed ones.
- **A fixed order on entry** (Stealth Rock, Spikes, Toxic Spikes) rather than the order set: dumps sort conditions by
  name. Only the log's order, or which hazard faints a Pokémon first, could differ.
- **Stealth Rock's damage is `floor(max HP × weakness) / 8`, at least 1:** the weakness is a power of two, so this is
  Showdown's `maxhp * 2^typeMod / 8` in integers, the same in both engines.
- **Toxic Debris doesn't log an ability line** of its own: the Toxic Spikes line names it ("(Toxic Debris)").
- **Pages:** the play page draws no side conditions today (no Reflect, Tailwind or Trick Room either), so its hazards
  show only in the step list; the explore board's chips show them with layers, as "Spikes ×2".

## Tasks

1. One commit: both engines, the rule sets, the catalogue entry `entry-hazards`, `tests/test_hazards.py`, the tests
   that used Stealth Rock as an unmodeled move (now Outrage), the case `play-hazards`, decision 061,
   `docs/ENGINE.md`, this spec and build file.

## Measures

- Parity: rule sets "038: hazards, toxic debris, mortal spin" and "038: magic bounce, magic guard, poison and
  steel", 0 mismatches. Gate: Rust parity (1,325 games), restore parity and MCTS parity all clean; 844 tests pass.
- Firing, 100 random games per rule set (Python, the parity policy): Stealth Rock laid 205 times and hurt 788
  switch-ins, Spikes laid 566 times and hurt 655, Toxic Spikes laid 354 times by the move and 365 by Toxic Debris,
  poisoned 75 switch-ins and badly poisoned 20, and were taken away by a Poison type 316 times; Mortal Spin cleared 94
  hazards; Magic Bounce sent back 186; a hazard knocked out 86 Pokémon on entry; 354 hazard moves failed at the most
  layers.
- Catalogue: `entry-hazards`, 21 runs, all passing.
- M-D usage the engine plays (Pikalytics, species with 1% or more, weighted by use): moves 99.4%, abilities 99.9%.

## Gaps

- Not checked against Champions itself: every rule is Showdown's.
- Hazards act in a fixed order, not the order they were set.
- The play page doesn't draw hazards on the field, as it draws no side condition.
- Sticky Web, Rapid Spin, Defog, Court Change and Tidy Up are not modeled (none is used in M-D); nor is Corrosion,
  Glimmora's other ability (3%).
- Emergency Exit isn't set off by hazard damage (as 037 has it for recoil and Life Orb).
