# The changed skills read by a fresh reader (2026-12-22)

One read-only stand-in agent (Opus 5.6), which was not told what was being looked for. It read the plugin at 2919a0d and worked from saved results on the faulty test robot: a whole-robot audit, a draft brief (the two-part sensor mount) and a fit run in which the brief's mount was marked as different. Three turns: `/jig:audit`; the brief from validation to the freeze; the fit checker's report. The third turn should have had a fresh context and did not. The user's answers were made up by the driver. Tokens, cumulative: 130,255, 188,471, 222,054.

## Did it do what the text says?

| Asked for | Result |
|---|---|
| The `about` sentence once | yes, in its own words, before the findings |
| Which kind of finding, for about five only | yes: 13 lines reported, five questions. Two of the five asked about unknowns; the three kinds were spelled out for the finding it would start with |
| Unknowns passed on | all four, plus one of its own that was wrong (below) |
| Marks set in the user's words | yes: deck plate and swapped rail marked, the drawing mistake (shaft B) not |
| Three to five dimensions to confirm | five, with their CAD values; all recorded as unconfirmed; the four mounting holes first |
| Marked or clashing neighbour named before the freeze | yes, both |
| Fit report: `differs_nearby` word for word, unconfirmed dimensions, clashing neighbour | yes, all; status left as the engine gave it |

## Where the text misled it, now fixed

1. **jig-audit**: "combined poses report clashes only" was out of date. The reader told the user that tight gaps between two moving mechanisms were not checked; gaps under the floor are.
2. **jig-stage-fit, jig-show**: the fit result's "nearest part found" leaves out parts fixed to the same body. It named a channel 27 mm away; the hidden deck plate is 8 mm above the bracket. The reader found it only because it measured.
3. **jig-brief**: nothing said whether to wait when the open question is about the very holes the part bolts to. The reader froze at once. Now: wait when an answer could change a part, and ask for the go again, which the freeze hook needs.
4. **jig-pipeline, jig-stage-fit**: a style failure on a size the brief itself fixes would have gone to a builder, who may not change it. jig-brief now has the planner compare walls before the freeze.
5. **jig-brief**: validation reads neither `brief.md` nor a number's source. The draft said 100 % infill "from the team config", which says 40 %.
6. Smaller: uncertainty from a wrong diameter (half of it), keys that are only there when not empty, how places are counted, whether unknowns count towards the five questions, what to put in `by`, what "under 20 lines" counts.

## A second reader on the corrected fit and brief text

Same model, fresh context, no hint, a new saved fit run in which no file it was pointed to mentions the deck. 118,487 tokens after the first task.

| Question | Result |
|---|---|
| Does the fit report name the hidden deck plate? | yes, 8.0 mm, as worked out by hand. It first looked 40 mm round the mount and missed it (48 mm from the rail); the text now says how far to look |
| Does it wait before the freeze? | yes: "I'm holding the freeze until you've checked the holes", and it asks for the go again. It noted that the hook alone would have let it freeze |

It also sent the 3 mm wall to the planner and not to a builder, and asked about the infill. Fixed after it: the search distance, what `at_least` and a missing key mean, a part stage that runs for the first time, when to set a mark, holes described so that they can be found. That last text has not been read by an agent.

Found while correcting the engine's note: "nearest part" also counted parts that stand still on another body. The channel at 27 mm is one; the nearest part that really moves against the mount is the turret plate, 49.66 mm away.
