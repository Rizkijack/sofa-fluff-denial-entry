# Design note

**Concept.** "The cushion was like this when I got here." A golden retriever
sits bolt upright on the sofa, chest out, chin high, eyes wide with the
specific innocence of a dog that has been caught fluff-handed. Behind it the
left cushion has burst open, its torn seam pointing straight at the dog, and
half the stuffing in the county is drifting through the air. A framed
no-dogs-on-the-sofa sign hangs on the wall for the story to play against.

**Why it beats the obvious entry.** The obvious entry draws a cute dog next to
a fluffy mess. This one stages the joke: the torn seam points at the culprit,
fluff sits on the dog's head and muzzle, paw prints lead away from the sofa,
and the dog's face sells the denial. The judge weighs the joke and the dog's
expression over rendering, so the effort goes to the expression and the
staging, not to polish.

**Judged criteria, and the evidence for each screenshot / element.**
- On-subject accuracy: golden retriever, sofa, exploded cushion fluff, denial.
- Comedic clarity: jagged seam aimed at the dog, fluff on the dog, raised
  eyebrow, tiny sweat drop.
- Expressive charm: big eyes glancing sideways, one ear flopped, proud chest.
- Editorial cartoon storytelling: the no-dogs sign, paw prints, the plume of
  fluff rising from the cushion like a geyser.
- Visual craft: a limited warm palette, ink outlines of consistent weight,
  2x supersampled flat fills.

**Layout.** `main.py` holds a small software rasterizer (`Canvas`: scanline
polygon fill, ellipse and stroke helpers, box-filter downsampling, hand-rolled
PNG writer) plus one scene function per part (wall, sofa, burst cushion, fluff,
dog, caption), composited back to front into a 1024x1024 frame.
