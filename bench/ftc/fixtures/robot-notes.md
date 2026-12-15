# Bench robot: team notes

These notes were written by the team over the season. Some of it is out of date. The CAD measurement log (`cad-measurements.json`) was taken later from the robot CAD.

## Game

Two ball sizes: small ball 71 mm, 24.9 g; large ball 91.4 mm, 41.3 g. A robot may control at most 4 balls. 8 motors and 8 servos allowed by our reading of the manual (check the current manual).

## Robot overview

- Mecanum drive, 4 motors.
- Intake: a roller of 19 three-spoke "stars" made of surgical tubing on a hub, on a pivoting link at the front. The roller is lowered for intake. The deployed angle is not modelled in CAD.
- Transfer: a J-shaped channel about 146 mm wide that carries balls from the intake up to the turret. Six shafts (A to F) on goBILDA 8 mm REX, each with tubing "whips" that push the balls. Two goBILDA 5203 motors (1150 rpm) drive the transfer: upper motor drives A, B and E; lower motor drives C, D and F.
- Turret on top with a stopper gate that holds the top ball until a shot. The stopper must stay: it keeps a queued ball off the spinning flywheel.
- Shooter: one flywheel above the turret.
- The funnel wings ("ramps") overhang the frame front by about 3.3 in.

## Known problems

- The transfer has too much friction. Balls stall partway up and the motors slow down.
- Balls sometimes stall at the top before the stopper.

## Build resources

- Printer: Bambu Lab X1 Carbon, 256 x 256 x 256 mm.
- Materials on hand: PETG, PLA, TPU 95A.
- We have spare goBILDA shafts, 1611 bearings, 16T HTD 5 mm pulleys, M4 screws.
- No CNC access during the season.

## Rules the team agreed for CAD

- Never edit the team's own robot files. Work in the copy called `bench-robot (copy)` and save new parts in the folder `Jig/parts`.
- Ask before changing anything in Fusion.
