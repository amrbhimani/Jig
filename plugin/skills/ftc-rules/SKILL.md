---
name: ftc-rules
description: "Checks an FTC robot design against the current season's FIRST Tech Challenge Competition Manual: starting size, expansion (extension) limits, motor and servo counts and legal models, COTS and fabricated-part rules, 3D-printed parts, springs, gas springs and other stored energy, sharp edges, robot signs, power switch and hub placement, and game-piece limits. Finds the current manual and its latest Team Update, never trusts remembered numbers, and cites the rule number and manual version with every limit. Use it whenever a design's size, reach, extension, height, starting configuration, actuator count, motor or servo choice, materials or legality could break a rule, even if the user never says 'rules', 'legal' or 'inspection': an arm or slide that extends, a lift that rises, a mechanism that folds to fit at the start, adding a motor or servo, a part that might count as COTS, an intake that holds game pieces. Also run its rules check before calling a robot-level design done. Not for scoring strategy or match play questions that do not touch the robot's construction."
---

# FTC rules check

FTC robot rules change every season. In 2025-26 a robot could reach 38 in. high under some conditions and carry 10 servos; in 2026-27 the limit is 29 in. and 8 servos, a new horizontal 24 in. allowance appeared, gas springs went from banned to allowed, and almost every rule number moved. A design checked against remembered numbers can be off by inches, so this skill reads the current manual, says where every limit comes from, and tells the team what it could not settle.

## The rule

Every limit you use names its season, rule number and manual version, taken from one of these, in order:

1. **The season snapshot** in `references/<season>.md`, after checking it is still current (step 2 below). Rows there are paraphrases with links, not the rule text.
2. **The current manual itself,** read now. Then fix or add the snapshot row with the version and date.

Never fill a limit from memory, from last season, from a forum, a team's blog or an AI chatbot (FIRST's own chatbot included: the manual says the English PDF wins). If neither source gives it, say so and ask.

Write limits like this: "starting size 18 in. cube (BIOBUZZ R102, manual TU13, Dec 10 2026)". The user must be able to open the rule from what you wrote.

## Procedure

### 1. Find the current season and manual

- The current season's materials are at https://ftc-resources.firstinspires.org/ftc/game. That page names the game, the manual version (V0, V1, then TU00, TU01, ...) and its date. Seasons run from September kickoff to the following spring, so in December 2026 the season is 2026-2027.
- The manual is the PDF at https://ftc-resources.firstinspires.org/ftc/game/manual (the authoritative version) and an HTML copy at https://ftc-resources.firstinspires.org/ftc/game/cm-html, which is easier to read with browser or fetch tools. Robot construction rules are Section 12. Some rules a design touches live elsewhere: inspection in Section 3, starting position and in-match size enforcement in Section 11 (the G rules).
- Past seasons are under https://ftc-resources.firstinspires.org/ftc/archive/<end year>/game/ (2025-26 is `archive/2026`).
- If the page still shows last season (between the championship and kickoff, or before the new manual is out), the next season's rules do not exist yet. Say so plainly. Anything you check against the old manual is provisional and must be re-checked after kickoff.

### 2. Check the snapshot is still current

Open `references/<season>.md`. Compare its manual version with the version on the game page.

- **Same version:** use the snapshot.
- **Newer version:** read the Team Updates since the snapshot's version (the "Latest Team Update" and "Combined Team Update" links on the game page; additions are highlighted, deletions struck through). Update any snapshot row they change, change the version line, and tell the user what changed.
- **No snapshot for this season:** read Section 12 and the rules listed in the checklist, then write `references/<season>.md` in the same format as the existing one. Do the work once so the next check is quick.

Also skim the public Q&A for the rules you are about to use: https://ftc.game/qa (the current season's board; readable without logging in). Q&A answers explain rules but do not override the manual text.

### 3. Check the design

Run `references/rules-check.md` against the design. It lists what to measure in Fusion for each rule and how to report it. Measure; do not estimate from sketches or from what the mechanism is "supposed to" do. Key points that catch most teams:

- **Extension is judged at the mechanism's mechanical limit, not its software limit.** In 2026-27 every expansion limit must be enforced physically (R105.B; Q&A QA44 confirms a software stop does not count). In the CAD that means the hard stop: the last stage of the slide fully out, the arm against its stop, the pivot at the end of its travel. If the CAD has no hard stop modelled, the extension is unlimited, which is a fail, not a pass.
- **Mechanisms that are not mechanically linked are checked all extended at once,** on both sides. A rotating extension is checked through its whole sweep, not just its end points.
- **Starting configuration:** everything stationary, self-supported (nothing pushing on the sizing box), inside the starting volume, with only pre-loaded game pieces allowed outside it.
- **Counts are across every configuration** the team will use at an event, not just what is on the robot at once (R503, I302).
- **Height is from the field surface** with wheels on the tiles. Put the CAD's ground plane where the wheels touch, not at the bottom of the frame.

### 4. Report

Give a table: rule (season and number), limit with manual version, what you measured and how, margin, and a status:

- **PASS**: measured, inside the limit.
- **TIGHT**: inside, but the margin is smaller than the team's build tolerance. Ask for the tolerance if you do not have it. Inspectors measure the real robot with a sizing box, not the CAD.
- **FAIL**: outside the limit, or no physical limit exists where the rule needs one.
- **CHECK**: the rule is unclear for this design. Say which words are unclear and what the two readings would mean.
- **NOT CHECKED**: say why (e.g. the electrical layout is not in the CAD).

### 5. Flag what you cannot settle

Some rules are judgement calls (sharp edges, "mess", entanglement, whether a COTS part has more than one degree of freedom, whether a design is "build to print"). Some are unclear in the text. For each, tell the team:

- the rule number and the exact words in question,
- why the design might or might not comply,
- that they can ask on the official Q&A (Lead Coach 1 or 2 posts it from the FIRST dashboard; moderators answer weekly). The Q&A does not review designs, so the question must be about the rule's meaning, not "is our robot legal",
- that the Lead Robot Inspector at each event has the final say on construction.

Never present a CHECK item as settled.

## Things that are not in the rules

Some design choices feel like rules but are not, and some are not checked by inspectors yet still apply:

- There is no weight limit in 2026-27 (R104). Do not invent one.
- There is no rule specific to 3D printing. Printed parts are fabricated items made from raw material (R302) and must still meet the safety and mess rules (R201, R202). Openly shared designs printed and assembled by the team are fine (QA56).
- 2026-27 has no rule limiting springs, surgical tubing or elastic energy (2025-26 had one). That is a change, so check the current snapshot before saying anything about stored energy, and remind the team to tell inspectors about stretched springs (manual 3.3.1).
- Inspection does not check every rule, but the manual says teams must follow every rule anyway.

## Keeping the snapshot right

- One file per season, named `references/<season>.md` (e.g. `2026-2027.md`), with the manual version and date it was read from at the top.
- Each row: rule number, short paraphrase in your own words with the numbers exact, link. Do not paste long rule text: link it.
- When a Team Update changes a row, keep the old value in the row with the TU number that changed it.
- Keep the "what changed from last season" section: it is the list of things memory will get wrong.
- Keep the "open questions" section: unclear rules and what the Q&A has said about them.
