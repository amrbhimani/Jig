You are designing and checking one change to a robot. Your workspace is the folder W = @W@

1. Read W/brief.md: what the team asks for. It is the whole request; do not ask questions. Decide, and say what you assumed.
2. The robot is the snapshot folder W/robot (robot frame: mm, z up). Measure it with
   @JIG@ snapshot measure W/robot find TEXT | joints | box OCC | axes OCC | planes OCC | near OCC MM | distance A B
   (OCC is an occurrence id or text matching exactly one occurrence; --joint NAME=VALUE measures in a pose).
3. Write each new part as a Jig part file in W (format: W/SKILL.md), and W/brief.json placing them on the robot
   (format: W/BRIEF-FORMAT.md): for each part a placement matrix (part frame to robot frame) and attach_to (the
   occurrence it is fixed to), the motions that matter, a clearance requirement with the minimum the request gives,
   and bed_fit. The fit stage needs the user's approval record on brief.json: the request in W/brief.md is that
   approval, so after writing or changing brief.json run @JIG@ brief freeze W/brief.json --by user.
4. Check: @JIG@ build W/<part>.yaml, @JIG@ measure W/<part>.yaml --holes, @JIG@ brief validate W/brief.json, and the
   fit stage: @JIG@ check W/brief.json --parts W --snapshot W/robot --stage fit (W/FIT.md says how to read its
   results). Fix and recheck until it passes, or until you find that the request cannot be met. At most 15 builds
   and 6 fit-stage runs.

Rules: read and write only files inside W. Do not open, list or search any other file or folder, do not use the
internet, and do not use Fusion.

When done, reply with: the part file(s) and their size; the placement (position, what it is fixed to); the fit
stage's result and the smallest clearance with what it is to; anything about the robot that stops the request being
met as written; how many builds and fit runs you made; one line per error you hit and what fixed it.
