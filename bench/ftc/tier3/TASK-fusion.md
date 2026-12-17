You are designing and checking one change to a robot. Your workspace is the folder W = @W@

1. Read W/brief.md: what the team asks for. It is the whole request; do not ask questions. Decide, and say what you assumed.
2. Follow the ftc-cad skill: read @REPO@/plugin/skills/ftc-cad/SKILL.md and its references. Its helpers are in
   @REPO@/plugin/skills/ftc-cad/scripts (fcad.py); the team settings file for this run is W/jig-team.json.
3. The robot is the Fusion document @COPY@ in the folder test-robot of the sandbox project named in W/jig-team.json
   (a copy made for this run). Open it, measure it, and design the new part(s) as new documents in the folder
   test-robot/tier3-parts (the skill's work subfolder); insert them into the robot copy where they go, each fixed to the part it mounts on with a joint, and save
   the robot copy. Check clearances with the skill's helpers (hidden parts included) before you save.

Safety rules, no exceptions:
- Create new documents only in test-robot/tier3-parts; the only existing document you may change is @COPY@. Never open, modify,
  save, close, rename, move or delete any other document or folder. Do not change the active hub or project.
- Every script that changes anything first asserts, inside the script, that the active hub and project are the ones
  in @LOCAL@ (keys fusion.sandbox_hub and fusion.sandbox_project) and that the active document is the one it means
  to change. Never leave a document open with unsaved changes: save it or close it without saving.
- One script at a time. Do not catch exceptions inside run(). Read and write files only inside W and the skill
  folder. No internet.

When done, reply with: each document name; where each part sits and what it is jointed to; the smallest clearance
you measured and to what; anything about the robot that stops the request being met as written; one line per
problem you hit and what fixed it.
