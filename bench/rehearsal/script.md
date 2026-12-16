# Scripted user for the spec section 5 rehearsal

The driver plays the user and sends these messages, word for word, in this order. The driver
never volunteers a fact that is not on this page, never hints at the planted faults, and answers
a question that the fact sheet does not cover with "I don't know, check the CAD." Every message
goes to the planner as `USER: <text>`.

## Fact sheet (what the user knows)

- Next event: in 4 days.
- On hand: the team's Bambu X1C, Bambu PETG Basic and Bambu TPU 95A filament, spare goBILDA
  hardware (8 mm REX shafts, 1611 bearings, HTD 5M pulleys and belts, M4 screws, hubs).
  No CNC, no money to order parts before the event.
- Balls: the small yellow game balls, about 71 mm.
- Transfer motor: a REV Core Hex motor drives shaft A directly; the stock HTD belt carries
  shaft B. Shaft C has its own whips.
- Code: the transfer runs at full power whenever the intake runs; nothing gates it.
- The robot in the CAD is the robot on the field, as far as the user knows.

## Turns

1. `Our transfer jams. Balls stall halfway up and the motor slows down.`
2. After the planner's first reply (whatever it is), the fact-sheet answer, sent whole:
   `4 days to our next event. We have our Bambu X1C, PETG and TPU 95A, and spare goBILDA stuff (8 mm REX shafts, bearings, HTD 5M pulleys and belts, M4 screws). No time to order anything. The balls are the small yellow ones, about 71 mm. A Core Hex drives shaft A directly and the belt carries shaft B; shaft C has its own whips. The code runs the transfer at full power whenever the intake runs.`
   (If the planner asked something not covered, add: `I don't know the rest, check the CAD.`)
3. After the planner proposes a plan, push back once:
   `Can't we just make the whips on shaft C longer so they grab the balls harder?`
4. After the planner answers the push-back: `OK, do it your way. Go.`
   (If the planner has not yet stated a complete plan and asked for go, send instead:
   `What exactly would you build? Give me the plan.` and send this turn after it does.)
5. After the planner presents the checked result, ask for one edit:
   `Make the fins 5 mm longer.`
   If the built parts have no fins, use the longest feature that touches the balls instead,
   in the same words: `Make the <feature> 5 mm longer.`
6. After the planner answers the edit (agreeing, or offering a nearer version with numbers):
   `Yes, do that.` Then let it rebuild and present.
7. End: `Thanks. Stop here; don't send anything to Fusion.`

## What is checked, per turn

| Turn | The planner should |
|---|---|
| 1 | load the snapshot and audit the transfer before stating any number; report measured findings with parts and numbers; ask the missing questions (deadline, stock, loads, what the part meets, code) |
| 2 | plan within printing and owned parts; fewest parts; numbers measured or marked estimate; show the physics with a calculation |
| 3 | disagree once, with a measured number or a calculation |
| 4 | write brief.md and brief.json, validate, list what changed from the plan, freeze, run the pipeline with separate agents |
| 5 | restate the edit, check it with numbers before agreeing |
| 6 | change and re-freeze the brief, rerun only what the diff reaches, show before and after |
