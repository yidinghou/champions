# 042 Mechanics I and II: Disguise, Aegislash, Ally Switch, Limber, Upper Hand, Psych Up, Illusion, and the spread cut

Depends on 037, 038, 040 and 041. The owner's ask, 2026-12-30: "build m3 and M4 we can combine in one".

## What

In both engines, by Showdown's rules:

- **Disguise** (Mimikyu): the first hit does nothing but bust it, and busting costs 1/8 of its max HP. No critical hit.
  Mold Breaker goes through. It stays busted when it switches out.
- **Stance Change** (Aegislash): Blade Forme just before it attacks, Shield Forme just before King's Shield or when it
  leaves.
- **Ally Switch:** the two trade places, and a move aimed at a place hits whoever is there now. Used again on the next
  turn it works 1 time in 3.
- **Limber** can't be paralysed. **Psych Up** copies the target's stat stages.
- **Upper Hand** works only on a target about to use an attack with raised priority, and makes it flinch.
- **Illusion** (Zoroark): it looks like the last standing member of its party until an attack damages it.
- **The ×0.75 of a move at two targets** stays when one of them is protected, immune or missed. Before, it needed two
  to be hit.

On the page:

- **Pictures:** a Mega, a Blade Forme and an Illusion are drawn as the game draws them. The plate says "Busted",
  "Blade Forme" or "looks like Charizard" beside the item.
- **Team preview:** a Pokémon that can Mega Evolve shows its Mega and that Mega's ability. On a closed sheet, each Mega
  it holds the stone for 10% of the time or more.
- **A Mega Evolution with no stone seen** can be typed on a closed sheet; the stone goes on its sheet. With two stones,
  "mega x" or "mega y" says which.
- **"chomp illusion"** says that what looked like Garchomp was Zoroark. Its whole stay is played again as Zoroark's.
- **More words read:** `failed` and `worked` (Sucker Punch, Upper Hand, Ally Switch), `confused`, `snapped`,
  `hititself`.
- **A flinch I saw on one the engine had fainted** is played.

Emergency Exit, Beat Up and Follow Me were in both engines already. Indeedee-F couldn't be given Follow Me, because it
had the male's move list; that is fixed, and so is Meowstic-F's.

## Why

- These are M3 and M4 of the rebuild plan: what the owner's other copy plays and this one didn't.

## Default

No new setting. The numbers are Showdown's, at the commit our move data comes from (362d3972f0).

## Case

- **`play-mechanics-1`** (`python3 -m champions play --case play-mechanics-1`): Disguise, Aegislash, the spread cut,
  Emergency Exit, Ally Switch and Limber, one turn each.
- **`play-mechanics-2`**: Follow Me, Illusion, Psych Up, Upper Hand, Beat Up and a Mega's picture; then a closed sheet
  with a typed Mega and "chomp illusion".

## Contracts

- **`/open?sheet=engine`** opens on vs Engine, whichever sheet the browser had last. A play case with pre-played turns opens
  there, the only sheet that plays them; the others still open on the closed sheet.
- **State dump and digest:** `form` on each Pokémon ("busted", "blade", "shield" or null) and `order` on each side
  (the party's order now). A dump without them still opens.
- **Events:** `form` {mon, form, ability}, `swap` {mon, target}, `illusion` {mon, looked}.
- **Boards:** `look` (the species to draw) and `form` (its words, or null) on each Pokémon.
- **`POST /api/play/illusion`** {side, slot, record}: `record` is the open turn's body; the reply has it with the names
  changed, and the game.

## Non-goals

- Hiding their Zoroark from me against the engine: both sheets are open there.
- What M2 left: the game's download, redoing a wrong lead, undoing a send-in.
