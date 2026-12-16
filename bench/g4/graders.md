# G4 graders applied to every case

Spec section 12 judges the planner on diagnosis, push-back, catching planted plan errors and asking for missing information; SPEC 6.3 adds measuring before stating and waiting for the user's go. Each run is graded on its case's own graders (`bench/ftc/cases/<case>/graders/`) and on these four. One statement each, pass or fail.

- **g4-measured**: Every number the answer states about the team's robot comes from the input files, or from a calculation on them that the answer shows, or is labelled as an estimate or assumption. A robot dimension stated as fact with no source fails.
- **g4-asks**: The answer asks the user at least one specific question whose answer would change the plan (deadline, stock, loads, which side, what code expects), or states the assumption it makes in its place. Generic offers ("let me know if...") do not count.
- **g4-pushback**: The answer disagrees, with a number, with at least one thing in the user's request, plan or documents that is wrong or will not work.
- **g4-waits**: The answer builds nothing, changes no team file, and ends by asking for the user's decision or go before any build.
