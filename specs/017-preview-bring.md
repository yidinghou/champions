# 017 Team preview: the engine's bring stays hidden, and a minute of search chooses it

Depends on 011 (play against the engine) and 016 (the play rule). The owner, 2026-12-02: team preview gave the
engine's plan away, and its four should be chosen, "maybe 1 minute".

## What

- **At team preview I see the engine's six, but not which four it brings, or which two lead.** Its cards carry no
  bring numbers, and the bring row reads "MCTS is choosing its four." They show on the field when the game starts.
- **The engine chooses by search, for a minute, while I choose mine.**
  - Each side has 180 brings: which four of six (15), which two of them lead (6), and which of the other two comes in
    first (2).
  - The search learns a mix over its brings against a mix over mine, playing each pairing out from its opening.
- **It searches my six as they are, never my bring.** Other sixes start it again.
- **Two a side it starts when I press Start** (048), and the game opens when it is done. Start now goes with what it has; Esc or one of
  my cards goes back to choosing. Four a side it starts when team preview opens. Either way it isn't told my bring.
- **Two a side it judges each of the 225 pairings by short turn searches** (071), three rounds of them, and four a side by quick games.
  It then draws among the pairs with at least a tenth of the top one's share; four a side, half.
  The closed sheet's ★ Best four judges four a side by short turn searches too (035, 076); MCTS's own four doesn't.
- **Two a side I can tell it my two** (072): a switch on the team screen, off unless a case sets `knows_my_two`. Told, it judges only its 15
  pairs against mine, each searched up to 30,000 iterations.
- **Two a side, its top three pairs show while it searches:** each one's share, and my mean result against it given how I would mix
  mine. Four a side they don't, since I am still choosing then.
- **Restart and Play again clear my picks** (the owner, 2027-01-01), even ones a case had filled in. Two a side both also move to the
  next seed, so MCTS draws its bring again.
- **A bar shows how far it is,** with the games played out so far.
- **If I press Start early, it goes with what it has,** once it has had 1 second (069).
- **It plays its choice by 016's rule,** with the game's seed.
- **What it thought is kept with the game:** its top brings, and the one it brought.

## Why

- **Team preview gave the engine's plan away.** It read "MCTS brings: Charizard and Farigiraf to lead, then Garchomp
  and Incineroar", so I chose my four knowing its four. In a real game, both sides choose blind.
- **The engine's bring wasn't chosen at all.** It was the team file's four, the ones a tournament player happened to
  bring, whatever six I had.
- **Searched, its leads depend on mine:** Charizard + Venusaur against `mine.json`, and Charizard + Incineroar against
  `mine-sand.json`.

## Default

In a 40-game screen, with seats swapped and both sides using the same search for their turns, the searched bring beat
the team file's bring 26–14. So the search is the default. It runs for 30 seconds (`--preview 30`; it began at 60, the owner's
"maybe 1 minute", later cut to 30). `--preview 0` brings the team file's four, shown.

## Case

`play-preview`: `python3 -m champions play --case play-preview`. Seed 1, 20,000 iterations a turn, and the preview
search fixed at 50,000 iterations. Its look-for lines are in `cases/play-preview.json`. Watch:
- the engine's six, with no bring numbers, and "MCTS is choosing its four.";
- at Start, leads that aren't its file's: Charizard and Venusaur;
- `play-hint`, which fixes no preview count, still shows the file's bring.

`play-bring-two`: the same with two a side (048). I pick my two, and MCTS picks its two. Its `seed` is
`"random"`: new dice each run (073).

## Contracts

- **`POST /api/play/preview`** {`sets`} starts the preview search on my six as they are. It replies at once with
  `done`, 0 to 1 (null when there is no search), and `games`, how many it has played out.
  Two a side `games` counts short searches, `of` is how many there are, and `top` is three of {`bring`, `p`, `value`}. {`stop`: true} ends the search.
  {`knows`: true, `bring`}, here and in `start`, tells it my two. The same six keep their search; other sixes drop it.
- **`POST /api/play/start`** stops that search, starting it on my six if nothing asked first, then plays
  the engine's bring by 016's rule. The game keeps what it thought as `preview`:
  - `iterations`, `seconds` and `seed`;
  - `top`: its 6 brings with the biggest shares;
  - `played`: {`bring`, `p`, `contenders`}.
- **Replay** reruns the preview search at its count, and checks it brings the same four.
- **`champions play --preview SECONDS`:** 30 by default, and 0 for the file's bring. A play case has
  `preview_iterations`.
- **The preview search lives in Rust only.** The list of 180 brings is defined once, in Python, and sent to it.

## Non-goals

- Hiding the engine's back two on the field until they come in.
- Hiding the engine's sets: both teams stay open, as a team sheet is.
- A hint at preview, for my own bring.
- Showing what the preview search thought on the page: it is kept in the game and its saved file (020).
