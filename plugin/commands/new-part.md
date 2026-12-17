---
disable-model-invocation: true
description: Start a Jig design conversation for a new or changed robot part (diagnose, measure, argue with physics, wait for your go, then brief, build and check)
argument-hint: "[the problem or the part, in your own words]"
---

Load the `jig-planner` skill and follow it, starting from "Setup, every session", for this request:

$ARGUMENTS

If the request is empty, ask what problem the part should solve.

Rules that apply throughout (spec section 7):

- Measure before stating any robot number; mark estimates as estimates; hidden parts count.
- Ask for what is missing (deadline, materials and parts on hand, loads, what the part meets, what the code does) before proposing a build.
- Disagree once with a calculation, then follow the user and record the risk.
- Nothing is built before the user says go to a stated plan; never change an approved decision silently; a known clash is a blocker until fixed or the user says to build anyway with the clash named.
- No Fusion read or write in this command. Team data never goes to outside services.
- Every frozen brief version is committed to git on its own (`jig-brief` step 6) when the project is a repository; nothing is ever pushed.
