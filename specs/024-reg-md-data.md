# 024 Regulation M-D: the data and the balance changes

Depends on 012 (common sets) and 021 (a real game). The owner's ask, 2026-12-07: "regulation M-D is out, we need to
add more pokemon and evetything". Asked how far to go, the owner chose data first, then the common items, abilities
and moves (025, 026), with Dondozo and Tatsugiri's Commander later.

## What

- **The data is Regulation M-D's:** 24 new species (32 forms with Megas and variants), 12 new items, 10 new moves.
- **Usage is Reg M-D's.** Common sets, Random team and the engine's guesses about a hidden set come from Pikalytics'
  M-D pages, with MunchStats only for species Pikalytics lacks.
- **The December balance changes play:** Rock Slide 95% accurate and 20% to flinch; Screech, Metal Sound, Steel
  Wing and Frost Breath 100%; Flash Fire takes a Fire move and boosts the holder's Fire moves by half until it leaves
  the field, Mega Evolution included; Stalwart hits through a Substitute.
- **Champions differences the engine had wrong:** Iron Head flinches 20% (was 30), Moonblast drops 10% (was 30),
  Make It Rain drops Sp. Atk by 2 (was 1), Healer cures 50% (was 30), and the claw moves count as slicing.
- **Every Mega can be played:** Water Compaction (Mega Heatran) and Special Order (Mega Tatsugiri) are modeled.

## Why

M-D has been live since 2026-12-02 and the data was Regulation M-C's.

## Default

| Setting | Default | Why |
|---|---|---|
| Which usage source the engine's guesses use | Pikalytics, then MunchStats | MunchStats still showed Reg M-C on 2026-12-07 |

## Case

- **`play-reg-md`:** `python3 -m champions play --case play-reg-md`. Heatran's Flash Fire against JoeUX9's Charizard.

## Non-goals

- The 8 new held items (025), and the newcomers' other abilities and moves (026).
- A per-regulation legality list: M-D removes nothing.
