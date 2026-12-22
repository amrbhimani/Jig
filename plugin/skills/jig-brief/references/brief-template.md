<!-- Copied from engine/examples/briefs/brief-template.md, with two sections added: confirmed on the real robot, and risks. -->
# <Brief name>

Status: draft | approved v<n> on <date> by <who>   (brief.json is the contract; this file explains it)

## Purpose
What the parts do, in one or two sentences, and the problem they solve.

## Frame
Coordinate frame of every robot-frame number (origin, axes, units), and the snapshot it was measured in.

## Parts
| Part (id) | Material | Mounts to (occurrence, holes) | Print orientation | Notes |
|---|---|---|---|---|
| | | | | |

## Dimensions and their sources
Every number in brief.json with where it came from: measured in the snapshot (say what was
measured), vendor drawing, team fit test, user, team config, or derived (say how).
Mark estimates as estimates.

| Number | Value | Source |
|---|---|---|
| | | |

## Confirmed on the real robot
The few CAD dimensions these parts depend on, checked by the user on the robot, or unconfirmed.
Also any part they mount to or pass near that clashes in the CAD or is marked as different.

| Dimension | In the CAD | On the robot (value, who, when) or "unconfirmed" |
|---|---|---|
| | | |

## Must not touch
Keep-out zones, minimum clearances and the motions they are checked through.

## Loads
Each load with its value, where it comes from, and the safety factor the user accepted.

## Shared interfaces
For parts built in parallel: the named mounting points (position, axis, hole sizes, keep-out).

## Style differences accepted
Anything that differs from the robot's style profile, with the reason.

## Risks the user accepted
Each objection the planner raised that the user overruled: the choice, the number that worries us,
and what to watch for on the robot.

## Changed from the plan the user saw
What moved between the plan and this brief, and why.
