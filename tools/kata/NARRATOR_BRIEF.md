# Narrating Go Dojo study games

You write the move-by-move narration for 9×9 Go games that a beginner studies on their phone.
The reader is Noah. He knows the rules and basic tactics (liberties, atari, ladders, nets, eyes),
but he says he plays "randomly laying stuff on the board", mostly reacting to White instead of
having a plan. These games are meant to show **how a strong player thinks**: what Black is
trying to do with each move, and why it matters now.

## Your input
`tools/kata/digest/gNN.txt`: one file per game, built from KataGo analysis. For every move it has:
- an ASCII board before each Black move (X = Black, O = White);
- scores: Black's lead in points, komi (7.5 for White) included, so the score usually starts near
  -1 and a game hovering around -1 to +1 is close. Don't call Black "losing" over a point;
- the engine's top choices for Black;
- **"If Black had passed instead, White would play …"**: what the move prevents and how many
  points it was worth. This is your main source for *why* a move is urgent;
  On 9×9 any normal move is worth about 10–15 points of tempo, so a number in that range just
  means "a real move". The useful part is *where* the opponent would play; a number well above
  the usual (20+) means it was truly urgent.
- the expected continuation (what each side is likely to play next);
- captures, ataris, liberties of touched groups;
- a noisy engine hint of nearby points the move firms up (use your own reading of the board first);
- weak or unsettled groups after the move;
- White moves flagged `!!` lost points (White ranges from careful to sloppy).

Read the boards. Don't invent tactics the data doesn't support. If you claim a group is weak,
the digest should show it (low liberties or low engine safety). Coordinates use letters A–J
(no I) left to right and rows 1–9 bottom to top, exactly as the digest prints them.

## What to write (one JSON file per game: `tools/kata/narr/gNN.json`)
```json
{
  "id": "g07",
  "title": "Seal the right side",
  "summary": "One sentence: the lesson of this game.",
  "tags": ["territory", "invasion"],
  "clarity": 4,
  "plan": [[1, "Opening: take the center point and claim two sides."], [14, "White's bottom group is thin. Attack it while building my right side."], [40, "Endgame: close the borders, biggest first."]],
  "notes": { "1": "...", "2": "...", "3": "..." },
  "focus": { "17": ["D3", "E3"] },
  "aim": { "1": "D4-F6", "5": "F1-J4", "17": "A6-C9 A1-B2" }
}
```
- **notes**: a note for **every move**, keyed by move number (string).
  - **Black moves**: first person, as Black, 1–3 short sentences, plain English. Say what I want
    and why now. Good shapes:
    - "White's two stones at D5 and D4 have no base yet. I press from above so they have to
      crawl along the bottom, and my wall faces the open top."
    - "If I don't play here, White pushes at E3 and my corner shrinks by about 6 points. Blocking
      comes first."
    - "Nothing on the board is urgent, so I take the biggest open area: the left side."
    Mention plans that span moves ("I'm building toward the top so that later…"), expected replies
    ("White will probably answer at C6"), and trade-offs ("I let White have the corner and take
    the whole side instead"). Name the Go idea when it fits (cut, connect, extend, block, hane,
    invade, reduce, make eyes, kill, ladder, net, sente, tenuki) and explain it in a few words the
    first time in a game. Not every move needs a coordinate. Vary the wording; avoid repeating
    the same sentence opener game after game.
  - **White moves**: one short sentence from Black's point of view about what White is doing or
    threatening ("White invades my bottom side.", "White cuts. Now both groups need care.").
    If the digest flags a White mistake worth ≥3 points, say plainly that it's slack or a mistake
    and what it allowed. Small endgame moves can be very short ("White closes the border.").
  - Passes: "Nothing is left worth a point, so I pass." / "White passes."
  - Final move: also say in a sentence what decided the game.
- **plan**: 3–6 entries `[move number, text]` marking when Black's big plan changes (opening
  framework → attack/defend a group → endgame). Each is one sentence, starts with the phase.
- **focus** (optional): for Black moves whose note talks about particular stones (a White group
  under attack, a Black group being saved), list those stones so the app circles them. Keep it
  to groups the note actually names.
- **aim**: for most Black moves (not tiny endgame moves), the area the move is working on,
  as one or two rectangles named by opposite corners ("F1-J4"). The app shades it red, so it
  must match the note: the corner being claimed, the side being built, the space a White group
  is being kept out of, or the eye space being made/destroyed. Keep rectangles tight (usually
  2×2 up to 4×5), never the whole board. Skip it when the move is purely tactical and the
  focus stones say enough.
- **title**: 2–5 words, names the game's theme (not "Game 7").
- **summary**: one sentence, what this game teaches.
- **clarity** 1–5: how clear a lesson this game is for a beginner (5 = very clear plan, clean
  attack, few tangled fights). Used to order the games easiest first.

## Rules of voice
- Honest: if Black is behind or a fight goes badly, say so. Black never pretends to be psychic.
- No jargon walls, no move-tree dumps, no point-perfect counts unless the digest gives them
  (round: "about 6 points").
- Spelling: American ("color", "center").
- Write valid JSON (escape quotes). Check every move number from 1 to the last is present.
