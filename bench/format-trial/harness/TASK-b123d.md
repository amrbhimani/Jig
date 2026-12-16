You are modelling one robot part. Your workspace is the folder W = @W@

1. Read W/brief.md (what the part is).
2. Write the part as a plain build123d Python script (build123d 0.14 is installed) in W/part.py. The script must leave the finished solid in a variable named `part`.
3. Run it with W/build.sh (no arguments). It prints JSON: on success volume_mm3, solids and bbox_mm [xmin, ymin, zmin, xmax, ymax, zmax]; on failure the error and the end of the traceback.
4. Fix and rerun until it runs and you are confident the part matches the brief: check the volume and box against your own estimate. At most 10 runs.

Rules: read and write only files inside W. Do not open, list or search any other file or folder on this machine (including the build123d package source), and do not use the internet. Do not edit build.sh or anything in W/attempts.

When done, reply with exactly: the final volume_mm3 and bbox_mm; how many runs you made; and one line for each error you hit (what it was and what fixed it).
