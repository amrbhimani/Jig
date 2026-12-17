**Short answer: the 40 mm fins in plan-v1 cannot work on D to F, and I would cut them to 12 mm and carry the ball on the front of the belt, not against the rear wall.** Nothing is built or changed yet; this needs your answers and your go.

The rule I am designing to: nothing that moves may touch a fixed surface, 3 mm minimum, 5 mm preferred, soft fins included.

All robot numbers below are from `cad-measurements.json`; I had no robot snapshot or Fusion connection, so I measured nothing myself. The pulley and belt sizes are standard HTD 5 mm figures, and the sums are mine.

**Why plan-v1 fails here**
- **Fin tips hit the back plate.** Shaft F is 35.7 mm from the back plate (F at y = 143.27, plate at y = 179.0). A 16T pulley puts the belt's outer face about 13.3 mm from the shaft centre, so a 40 mm fin sweeps a 53.3 mm radius: 17.6 mm into the plate.
- **They also hit the deck and the turret ring.** The same sweep goes 5.2 mm into the deck underside (z = 152, hidden in the saved view) and up to 12.2 mm into the turret ring bottom (z = 145) wherever the ring sits over F.
- **The ball cannot ride the rear wall anyway.** The gap between the belt and the back plate is about 41 mm at the plate's bottom edge and 22 mm at F. The small ball is 71 mm.
- **So the ball has to ride the front of the belt.** The turret bore is centred at y = 67, midway between E and F, which points the same way. The rear run is only the return side, and its fins must simply clear the plate.

**The fix, with its clearances**
One 9 mm HTD 5 mm belt from D to F on the 16T pulleys you already own, with TPU 95A fins 12 mm tall (25.3 mm tip radius).

| Surface near the fin sweep | Clearance with 12 mm fins |
|---|---|
| Back plate (y = 179, z = 42 to 142) | 10.4 mm |
| Stopper finger (z = 134.8 to 137.8), if it swings over F | 5.6 mm |
| Turret ring bottom (z = 145) | 15.8 mm |
| Deck underside (z = 152) | 22.8 mm |
| Rear frame channel corner, from D | 57.0 mm |
| Shaft E's whips as they are today (82.5 mm tip radius) | 46.1 mm |
| Tiles, from D | 128 mm |

- **The stopper finger sets the fin height.** It stays on the robot (your notes say it must), and it is the closest thing to F's sweep. Fins over about 14.6 mm would break the 3 mm rule against it.
- **The belt length works out.** D to F is 120.0 mm centre to centre, so a standard 320 mm (64-tooth) belt fits two 16T pulleys almost exactly. That leaves no tension adjustment, so it must be tried on the robot.
- **No new motor.** D and F are already on the lower motor, and the robot is at 8 of 8.
- **Print size is not an issue.** The largest printed part is a fin about 12 mm tall and 9 mm wide, against the 256 mm bed.

**Step 1, free, before buying or printing anything**
Trim the whips on shaft F from 75 mm to about 22 mm long (30 mm tip radius, 5.7 mm clear of the back plate) and run the transfer empty. Today they overlap the plate by 45 mm every turn. If the motor speeds up, the diagnosis is confirmed. The trimmed whips may no longer reach a small ball, so this tests the drag, not the feeding.

The log shows the same rubbing outside D to F: E's whips are 34 mm into the deck and C's are 20 mm into the tiles. The lower motor also drives C, so trim C for the same test.

**Unknown, not checked**
- What guides the ball on the front side between D and F, and how far that surface is from the belt. This decides whether a 12 mm fin grips a 71 mm ball; my estimate is that it does if the ball is held against the belt.
- Where the stopper finger sits front to back, and its swing.
- The turret ring's outer width over F.
- Whether D and F turn the same way today; a shared belt forces them to.
- Whether two pulleys fit side by side on shaft D (belts 2 and 3) in the 24 mm between its bearings.
- Fin speed: 1725 rpm on a 16T pulley is about 2.3 m/s at the belt, which may be too fast for the ball and the glue joint.

**Questions**
1. How many days until your next event?
2. Between D and F, which side of the shafts does the ball travel on today, and what does it roll against?
3. Where does the stopper finger sit relative to shaft F, and how far does it swing?
4. Do D and F spin the same direction now?
5. Shall I plan around step 1 first (trim and test), then the 12 mm fin belt if the test confirms it?

Separately, plan-v1 has other problems I have not addressed here: it needs CNC plates you cannot make this season, and it removes the stopper. Say if you want those reworked too.