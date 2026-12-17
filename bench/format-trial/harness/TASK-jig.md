You are modelling one robot part. Your workspace is the folder W = @W@

1. Read W/brief.md (what the part is) and W/SKILL.md (the reference for the Jig part format).
   SKILL.md points into W/references/ (the format's details: features, selectors and the rest); read
   a file there when SKILL.md sends you to it.
2. Write the part in the Jig part format as W/part.yaml.
3. Build it by running W/build.sh (no arguments). It prints JSON: on success volume_mm3 and bbox_mm [xmin, ymin, zmin, xmax, ymax, zmax]; on failure an error with a code and message.
4. Fix and rebuild until it builds and you are confident the part matches the brief: check the volume and box against your own estimate. At most 10 builds.

Rules: read and write only files inside W. Do not open, list or search any other file or folder on this machine, and do not use the internet. Do not edit build.sh or anything in W/attempts.

When done, reply with exactly: the final volume_mm3 and bbox_mm; how many builds you ran; and one line for each error you hit (its code and what fixed it).
