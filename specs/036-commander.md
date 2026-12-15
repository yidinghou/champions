# 036 Commander: Tatsugiri inside Dondozo, and Order Up

Depends on 032 (M-D's common moves and abilities). The owner's ask, 2026-12-09: "I don't think we modeled Dondozo
Tatsugiri Commander", and then "yes go ahead" to a spec for it.

## What

A team with Tatsugiri (Commander) and Dondozo plays in both engines, by Showdown's rules:

- **Tatsugiri goes in.** When a Tatsugiri with Commander and a Dondozo stand side by side, Tatsugiri goes into
  Dondozo's mouth. Dondozo's Attack, Defense, Sp. Atk, Sp. Def and Speed each rise by 2. It happens when either one
  comes in (the leads included), after the other abilities of a switch-in, and the log says so.
- **Inside, Tatsugiri does nothing and nothing touches it.** It has no choice to make: its slot drops out of the
  options, as a fainted one's does. An action it had chosen that turn is cancelled. Any move aimed at it misses,
  spread moves included, and an ally's too. It doesn't count as a Pokémon still to move (Protect's last-to-move
  rule). It can still take end-of-turn damage, such as sand or poison.
- **Neither can leave.** Both are trapped (Shed Shell doesn't help) and neither can be forced out: Roar, Whirlwind,
  Dragon Tail, Circle Throw, Red Card (the card is still used up) and Eject Button (kept) do nothing to them, and a
  pivot move of Dondozo's doesn't switch it out.
- **It ends when Dondozo faints.** Tatsugiri comes out and plays as usual from the next turn. A Dondozo that was
  commanded once can't be commanded again, and its boosts stay while it lives.
- **Order Up** raises the user's Attack, Defense or Speed by 1 after it hits, by the commanding Tatsugiri's form
  (Curly, Droopy, Stretchy), when a Tatsugiri is inside the user.
- **The stand-ins go.** A closed sheet's Tatsugiri beside a Dondozo, and a sampled opponent's, now keep Commander.

## Why

- Dondozo (20th, 9.6% of teams) and Tatsugiri (21st, 9.2%) are on each other's teams 76% of the time, and 67.6% of
  Tatsugiri run Commander (Pikalytics, 2026-12-07). The engine refused the pair, so a closed sheet played Tatsugiri
  with no ability, against a Dondozo with no boosts.
- 95.7% of Dondozo run Order Up, which the engine played as a plain 80-power hit.

## Default

No new setting. The rules are Showdown's (`data/abilities.ts` commander, `data/conditions.ts` commanded and
commanding, `sim/battle-actions.ts` hitStepInvulnerabilityEvent), not checked against Champions.

## Case

- **`play-commander`** (`python3 -m champions play --case play-commander`): my Tatsugiri and Dondozo lead. Watch
  Tatsugiri go in and Dondozo's five stats rise, my options shrink to Dondozo's, a foe's attack into Tatsugiri
  miss, and Order Up raise Attack (Curly).

## Contracts

- **Two volatiles:** `commanding` on Tatsugiri and `commanded` on Dondozo, each the team index of the other. They
  are in a state dump, so a saved game and the Rust engine restore them.
- **A `missed` event** with `reason: "commanding"` for a move that misses a Tatsugiri inside Dondozo.
- **`engine.decisions.blocked`** answers `"commanding"` for such a target, so the solver and the page's damage
  numbers give it 0.

## Non-goals

- Perish Song, Neutralizing Gas, Skill Swap, Role Play, Entrainment and Transform with Commander: none of them is
  modeled.
- Sheer Force on Order Up: no Dondozo can have it.
- Checking the rules against Champions itself.
