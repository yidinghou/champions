# 025 Regulation M-D's held items

Depends on 024 (the M-D data) and 014 (Choice Scarf, Trick). The owner's ask, 2026-12-07, as in 024.

## What

The eight held items M-D adds can be held and play:
- **Choice Band and Choice Specs** raise Attack or Sp. Atk by half and lock their holder into one move, as Choice
  Scarf does. A Pokémon whose item changes hands is free to choose again.
- **Assault Vest** raises Sp. Def by half; its holder can't choose a status move.
- **Toxic Orb and Flame Orb** give their holder the status at the end of the turn, after status damage.
- **Weakness Policy:** +2 Attack and Sp. Atk on a super effective hit, then used up.
- **Adrenaline Orb:** +1 Speed when Intimidated, even if the drop is blocked, then used up.
- **Mirror Herb:** copies the stats a foe raises, then used up.

## Why

Assault Vest alone is on 85% of Rillaboom, the most used Pokémon of early M-D.

## Case

- **`play-reg-md-items`:** `python3 -m champions play --case play-reg-md-items`. Assault Vest, Choice Band and Choice
  Specs against JoeUX9.

## Non-goals

- Struggle: a holder with no legal move still does nothing that turn, as before.
