You are the builder for one CAD build case. Your workspace is the folder W = @W@

1. Read W/brief.md: the approved design, final. Model it exactly; do not redesign. Read W/SKILL.md: the Jig part format.
2. Write each part as a Jig part file in W (one .yaml per Fusion document the brief asks for). Put the document name the brief asks for in the file's `name:` field.
3. Build with: @JIG@ build W/<file>.yaml   (prints volume, bounding box and faces, or an error with its code).
   Check with: @JIG@ measure W/<file>.yaml --holes   and   --point X,Y,Z  (repeatable: is this point inside?)   and   @JIG@ build W/<file>.yaml --features
4. After you finish, each part file will be exported to Fusion unchanged by `jig fusion-script`, which makes a new document with your parameters as user parameters, your feature names on the timeline, and each body named as in your file; then W/checks.py (read it: a Fusion script, you cannot run it) is run on that document. Make your part pass it: names, parameters, sizes. Fix and rebuild until the part matches the brief. At most 15 builds.

Rules: read and write only files inside W. Do not open, list or search any other file or folder, do not use the internet, and do not use Fusion.

When done, reply with: the file name(s), final volume_mm3 and bbox_mm of each, how many builds you ran, and one line per error you hit and what fixed it.
