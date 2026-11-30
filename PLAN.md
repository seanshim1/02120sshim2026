# Plan

The question and the working rules are in CLAUDE.md. This file covers what to build, in what order, when it's due, and where the data comes from.
Today's date when this was written: Thu Oct 29, 2026.

## Where the prototype stands (Oct 29)

**Works**
- 2-D ball flight with gravity, drag and backspin lift. Coefficients come from US Patent 6,729,976, looked up by spin ratio only.
- Check 1 passes: with no air, the result matches the formula (434.1 yd).
- Trackman tour carries: Driver +0.4 yd; most clubs are within ±4 yd. The 3-wood, 9-iron and PW run 7–9 yd long.
- `main.py`: one 150-yd approach to a round green with water on the right. Monte Carlo over aim points with common random numbers, scored with Broadie's rough and putting tables. The best aim moves left as skill drops (1 → 11 yd).
- Feasibility test for the first reproduction: a circular-normal pro dispersion matched to Broadie (2008) Table 2 from 125 yd (median miss 5.4%, 85% greens) averages 2.870 strokes. Broadie (2012) Table 9 says 2.865.

**Update (Nov 13):** the physics is now its own tested module (`flight.py`, 3 tests), and `plots.py` animates the aim sweep. Known issue found while choosing test tolerances: 7-iron to PW start above the patent table's spin-ratio range (0.284), so `np.interp` clamps the coefficients; the 3-wood is 8.7 yd long for a reason not yet found.

**Not yet**
- Tests for scoring, shots and the optimizer
- Sidespin and fade/draw
- Wind
- Air density and elevation
- Bounce and roll
- Real hole shapes
- Club choice
- A web app
- A reliable fit for the high-spin coefficients the irons need

The speed spread is a placeholder, and the direction spread comes from tee shots, not approaches.

## Phases and milestones

Each phase ends with its checks passing. Every session follows the same loop: teach → quiz → build a small piece → check it → Sean commits.

### Phase 0: Setup (due Fri Oct 30)
- [x] Repo organized; prototype runs from the root; `.venv`; CLAUDE.md and PLAN.md written
- [x] `journal/` populated (hook verified by running it by hand)
- [ ] **Sean:** commit and push today's work
- [ ] **Sean:** add GitHub user `phcompeau` as a collaborator
- [ ] **Sean:** submit the repo link on Canvas
- [ ] Optional: project office hours on Oct 30

### Phase 1: Reproduce Broadie, then the skill groups (started late: Nov 10 – ~Nov 16)
Goal: the smallest model that matches a published result, with tests.
1. Split the prototype into small modules: `flight.py`, `shots.py`, `scoring.py`, `optimize.py`. Add `pytest` tests for checks 1 and 2.
   - [x] `flight.py` + `tests/test_flight.py` (no-air formula, driver vs Trackman with a 2-yd tolerance, 9-iron lookup round trip). `main.py` and `flight_check.py` now import it, so there is one copy of the physics. (Nov 10–13)
   - [x] `plots.py`: aim-sweep animation (`figures/aim_sweep.gif`) for the demo and the video. (Nov 13)
   - [x] `scoring.py` (hole passed in as an argument) + `tests/test_scoring.py` (green, rough, water by hand). (Nov 13–20)
   - [x] `app.py`: first web app, live at https://golf-aim.streamlit.app/ (Nov 22–27)
   - [x] `shots.py` and `optimize.py`. `main.py`, `plots.py` and `app.py` all use them now, so the 9-iron setup and the aim loop exist once; outputs checked byte-identical. `tests/test_optimize.py`: no water → best aim within 2 yd of centre; water → aim moves left monotonically with dispersion (verified to fail when left/right is deliberately swapped). (Nov 27)
   - [ ] Optional: a `trajectory()` function in `flight.py` (needed for a side-view flight animation without a second copy of the physics)
2. **Reproduction R1: Broadie's baseline is self-consistent.** Fit pro approach dispersion to Broadie (2008) Table 2 (Pro1 from the fairway, 100–150 yd: 85% greens, 5.4% median remaining distance).
   - Show that 1 + E[strokes to finish after the shot] reproduces Broadie (2012) Table 9 at 100, 125 and 150 yd.
   - State the assumption about green size and test how sensitive the result is to it.
   - [x] **Done (Nov 28):** `reproduce.py` + `tests/test_reproduce.py`. Circular scatter σ and green radius solved by hand from the two stats (125 yd: σ = 5.73, r = 11.17 yd). Model vs Table 9: 100 yd 2.791 vs 2.800, 125 yd 2.867 vs 2.865, 150 yd 2.928 vs 2.945 (tolerance 0.02; fails if misses are scored as fairway). Sensitivity: ±1 yd of green radius moves the answer by about ±0.02 strokes.
3. Replace the circular error with Broadie & Ko's model: direction angle plus relative distance error (eqs. 11–12).
   - [x] **Done (Nov 28):** `shots.bk_points` + `reproduce.fit_bk` (bisection) + 3 tests. One more unknown than the circle, so the shape is fixed by an assumed depth/width ratio of 1.5 (Pro1 "dist/dir", measured only at 20–60 yd). Fitted pro approach: σα = 2.1°, σd = 5.5%, the same at every distance. R1 still holds (125 yd: 2.870 vs 2.865) and barely moves for ratios 1–3 (2.869–2.871). Ratio 1 gives back the circle (check). X is a plain normal: B&K's good/bad-shot mixture details aren't published. **Finding:** the main model's 4.0° (tee shots) is about twice the fitted approach direction spread.
4. Calibrate Am1/Am2/Am3 to the same Table 2 rows (63/46/25% greens; 8.7/12.0/17.3% median remaining distance).
   - [x] **Done (Nov 27–28):** `shots.calibrate` sets every group's direction and speed spread so the median miss matches Table 2 (5.4/8.7/12.0/17.3%). The tee-shot direction SDs and the placeholder speed spread are gone. Carry table widened to 40–160 mph (wild shots were being clamped at 80 mph by `np.interp`). `tests/test_shots.py`.
   - **Shape (depth/width of the miss pattern) can't be fitted:** the greens-hit stats barely change with shape (Am1: 53–54% for ratios 0.5–3), and Table 2's measured "dist/dir" is for 20–60 yd only. So the user picks their usual miss in the app (`shots.SHAPES`: 0.7/1.0/2.0/3.0); "Don't know" = round (1.0), a neutral placeholder. High amateur best aim: 18 yd left (mostly left/right) → 14 (round) → 9 → 5 yd (very short/long). Test: more sideways shape never aims closer to side water.
   - [ ] **Open:** with the pro-fitted green, predicted amateur greens hit are 5–10 points below Broadie's 63/46/25% for any shape. Not a shape effect; candidates are green size/pin position on amateur courses, or bad-shot tails.
   - [ ] Optional: measure Broadie (2008) Figure 5's 100–150 yd ellipses (Am1, Am2) to replace the round default.
5. Required-behaviour tests:
   - Symmetric hole → aim at the centre line.
   - Water on one side → aim moves away, more for wider dispersion.
   - Common random numbers give a smooth curve of score against aim.
   - [x] **All three done (Nov 27–28)** in `tests/test_optimize.py`. Finding for the CRN test: sharing shots cuts the seed-to-seed noise in the difference between aims 1 yd apart by 4–8×, but only ~1.2–1.6× for aims 10 yd apart (most shots change lie). It makes the curve smooth and the best aim stable; it doesn't make far-apart comparisons much more precise. A tiny second valley can still appear at the flat bottom of amateur curves (4,000 shots crossing the green edge and water line one at a time).

### Phase 2: Physics upgrade + something to show the TA (Nov 4–13 check-in; checkpoint 2 Tue Nov 10)
1. 3-D flight: spin axis tilt for fade/draw, wind as the air velocity (drag and lift act on the velocity relative to the air), and air density from temperature, pressure and humidity.
   - Checks:
     - With no wind and an untilted spin axis, it must match the 2-D model exactly.
     - A crosswind's drift must come out in the right direction.
     - Air density goes down as temperature rises and as pressure falls.
   - [x] **Tilt + wind done (Nov 28):** `flight.landing()` is 3-D (x right, y forward, z up); `carry_yards` is now a wrapper, so there is still one copy of the physics. No tilt/no wind matches the old 2-D carries to 6e-14 yd, and main.py / flight_check.py output is identical. 9-iron (150 yd): 10 mph crosswind → 10.2 yd drift; 10 mph head/tail → −12.7/+8.5 yd; 10° tilt → 10.5 yd curve. 5 new tests (incl. wind has no effect with air off). Assumption: same wind at every height.
   - [x] **Air density done (Nov 28):** `flight.air_density(temp_c, pressure_hpa, humidity_pct)` (ideal gas for dry air + water vapour, Tetens saturation pressure); `rho` input on trajectory/landing/carry_yards/carry_curve, default 1.225 so nothing else changed. Checks: standard atmosphere → 1.2250; warmer, lower-pressure and humid air are thinner; rho = 0 is exactly the no-air flight; thinner air carries further. South Park (Open-Meteo, daytime Apr–Oct 2021–25, 12,840 h): rho 1.112 / 1.146 / 1.206 (5/50/95%); median day 9-iron 153.5 yd vs 150.0 at standard, driver 281.4 vs 275.3. Weather swings change a 9-iron by ~4 yd; the course's 66 m of elevation change is likely bigger.
   - [x] **Wired into shots, optimizer and app (Nov 28):** `shots.conditions()` tabulates carry AND sideways drift against ball speed for given tilt/wind/air; each shot's drift is rotated with its start angle; the golfer allows for wind in distance (base speed = speed that carries to the pin in those conditions); skill calibration stays in still air. Still-air output identical. **Sub-question 2 check passes:** on a symmetric hole a 10 mph crosswind (10.2 yd drift) or 10° fade (10.7 yd) moves the best aim 9–12 yd the other way for every skill (test). With water right, effects add: high amateur 14 yd left (still) → 24 (crosswind toward water) / 3 (away). App: crosswind, head/tail wind, curve sliders and an air choice (standard / South Park typical 1.146). Assumption: the golfer knows the wind exactly.
2. [x] Run all shots at once with numpy arrays, with no Python loop per shot. Target: 4,000 shots × 30 aims in a few seconds. **Done (Nov 28):** the shots were already numpy arrays (one Python loop per aim, not per shot); the slow part was the 49 one-at-a-time flights behind each new wind/curve/air setting. `flight.landings()` flies all speeds together (arrays + a `flying` mask so landed balls stop moving): identical landing spots (difference 0.0 yd, test) and 5× faster (0.43 → 0.09 s). 4,000 shots × 30 aims with a new wind: 0.23 s, well under the "few seconds" target. `trajectory()` kept for plots and single-flight checks.
3. [x] Aerodynamics at high spin: compare the patent table, its extrapolation, and a second published source (see the data plan). Re-check the short-iron carries. **Done (Nov 28), decision: keep the clamp.** Short irons vs Trackman: A clamp (current) 8i +4.1, 9i +6.6, PW +7.2 yd; B straight-line extension of the last two table points 8i −7.4, 9i −5.9, PW −5.5 (also moves the 7i to −9.0, since its spin ratio starts at 0.296 and rises in flight); C the USGA 6,186,002 Model 1 fit is ~37 yd short (a different ball: at SR 0.284 it gives CL 0.339 / CD 0.360 vs our 0.289 / 0.3225, so the two tables can't be joined). Tuning between A and B to hit Trackman would make Trackman no longer an independent check, so we don't. Effect on results: still-air best aims identical (0/−2/−5/−14 yd, strokes within 0.002), because the swing speed is re-chosen to carry to the pin either way (106.4 vs 114.3 mph). Wind is sensitive: 10 mph crosswind drift 10.2 (A) vs 13.4 yd (B); 10 mph head/tail −12.6/+8.5 vs −17.4/+13.4. Report wind effects as this A–B range. Note: the spin ratio roughly doubles in flight (slowest, highest ratio near the apex), so only the driver and 3-wood stay inside the table; 5-wood 60%, 5-iron 81%, 7-iron to PW 100% of the flight use the clamped last row (9-iron peaks at 0.79, PW 0.90). Yet 5i–7i still match Trackman within 3 yd; only 8i/9i/PW (furthest past the table) are 4–7 yd long.
4. [x] Second flight check: the patent's Table 5 flight distance, time of flight and landing angle (`aero_flight_check` sheet). **Done (Nov 27):** compared with the mean of the prior-art ball's two orientations (our coefficients are that mean). 145 mph: 220.8 yd / 5.40 s / 27.3° vs 218.9 / 5.39 / 28.4; 168 mph: 270.8 / 6.96 / 38.9 vs 269.1 / 6.92 / 38.8. Test tolerances 3 yd / 0.1 s / 2°, set from planted bugs (drag +10% → 14–19 yd; no spin decay → 0.11–0.18 s). Caveat: same patent as the coefficients, so this checks how we use them (integrator, lift direction, spin decay), not the coefficients themselves.
5. **For the TA check-in:**
   - A minimal local app (one test hole with sliders for skill, wind and fade/draw) showing the pattern and the best aim.
   - Be ready to explain R1 and the checks, and to say "I don't know yet" honestly.

### Phase 3: South Park and the live app (checkpoint 3 + app live, Fri Nov 20)
1. Hole geometry:
   - Trace greens, fairways, bunkers and water as polygons.
   - Start with hole 6 (par 3, 187 yd, bunkers around the green), then the par 4s and 5s.
   - Scale from the hole centrelines in the OSM file and the screenshot yardages.
   - See the imagery licence note in the data plan.
2. Scoring on a real hole: point-in-polygon test for the lie, then look up strokes to finish for that lie (B&K eq. 10).
   - [x] **Hole 6 done (Nov 28):** `course.py` traces it from the NAIP photo (tee from the OSM centreline → UTM; green = hand-fitted circle, r 12.6 yd; 9 bunkers found by sand colour inside a hand-drawn boundary that keeps out the cart path) into `data/south_park_shapes.json`. Checks: UTM origin exact; centreline 186.3 vs 186 yd; green front/middle/back 172.7/185.3/198.0 vs 18Birdies 171/185/196. `scoring.lies` adds sand (point-in-polygon, Broadie sand column). Assumptions: everything else is rough (the fairway apron isn't visible in the photo); pin at the green centre; still a 9-iron (128 mph for 185 yd; club choice comes later). **Result:** aiming at the flag is optimal for every skill (cost ≤ 0.002), because in the PGA table sand ≈ rough near the green (20 yd: 2.53 vs 2.59), so bunkers aren't hazards. Greens hit at the flag: 67/34/19/10%. This makes the missed-green simulation below (amateur bunker play) matter for the answer.
   - [x] **Bunker-skill input (Nov 28, Sean's idea):** "How are you out of bunkers?" → sand save % from Broadie (2008) (50/26/17/7%; "Don't know" = the skill group's). Model: up and down = 2 strokes, otherwise ~3, so strokes ≈ 3 − p; for the PGA 50% that gives 2.50 vs Table 9 sand 2.43–2.53 at 10–20 yd (test). So sand costs (0.50 − p) extra (up to +0.43); rough stays the pro value. Lower bound: ignores taking 4+. Check: a one-sided bunker pushes the high amateur's aim 1 → 3 → 4 → 4 yd away as sand save drops (test). Hole 6: aim stays within 2 yd of the flag for every combination (bunkers on both sides). App: hole choice (test hole / hole 6) and the bunker question.
   - [x] **All four par 3s (6, 8, 13, 15) done (Nov 28):** tee rule changed: the tee sits on the OSM centreline at the scorecard distance from the green (the OSM tee can be another tee box: hole 8 is 10 yd behind, hole 15's line starts at a back tee and bends). 18Birdies markers are measured from the app's ball icon, not the scorecard tee (hole 13: middle marker 196 vs 233), so only green depth (back − front) is checked: 25.3/21.3/25.7/26.3 vs 25/19/27/26 yd. Traced green centres are 0.3–2.1 yd from the OSM green points. Bunkers: 9/1/0/0. **Result:** aiming at the flag costs ≤ 0.003 strokes on every par 3 for every skill. Sanity check (par-3 average = 1 + strokes): pro 3.06 vs PGA ~3.05; low am 3.35 vs B&K 80-golfer 3.47; high am 3.65 vs 100-golfer 4.33, i.e. 0.7/hole too good: the pro short-game/putting assumption.
3. Par 3s first (one shot), then tee shot plus approach on par 4/5. Use the greedy one-shot lookahead (B&K eq. 7, with N = thousands of shots), not full dynamic programming.
   - [x] **First par 4: hole 18 (Nov 28).** Traced: oval green → equal-area circle (r 14.5 yd; OSM green point 6.2 yd off centre but on the green, so that test is now "OSM point lies on the traced green"); 1 bunker; 18 tree clusters (blurred brightness < 108 within 60 yd of the line); fairway = ASSUMED 30-yd band from 100 yd to the green (edges not visible in NAIP). Shots: `shots.club_for` picks the club whose tour carry is closest to the distance (a 9-iron can't reach 250 yd: calibration broke there); rough approach accuracy from Table 2; drives from B&K eqs. 11–12 with Table 1 tee data (`tee_points`). `optimize.approach_values` (simulated approaches 50–300 yd, chip table below 50) and `tee_sweep` (greedy lookahead). Trees: punch out a third of the way (fits Broadie's PGA recovery column within ~0.08; fitted, not a check). Checks: pro approach values vs Broadie fairway/rough at 100–180 yd within 0.10 (test; too optimistic by 0.2–0.4 beyond 200 yd); symmetric par 4 → middle (test); one-sided trees push the aim away (test); pro score vs Broadie (2012) 2.38 + 0.0041·length (test; hole 18: 3.81 vs 3.84). Result: best tee aim pro 6–7 yd left (saves 0.01: right trees at 280–310 yd only the pro reaches), amateurs middle (≤ 0.001). Amateurs likely optimistic on par 4s (90-golfer formula 5.15 at 357 yd vs our mid/high 4.60/5.18): no topped/OB drives. Club choice moved par-3 averages slightly: 3.00/3.40/3.76/4.27. App: hole 18 with tee-shot view; wind/curve not applied to tee shots yet. **Next-shot mode (Nov 28, Sean's idea):** on par 4s the user places their ball with two sliders and the app finds the best aim from there (`optimize.ball_lie`, `approach_sweep`: shot model aimed along the ball→pin line, landing spots turned into hole coordinates with that line's unit vectors, scored on the real hole). Green → putts; trees → punch-out value; sand or < 50 yd → chip/bunker value. Checks: from the centreline it equals the approach table exactly (test); from off-centre balls the shots are centred on the ball→pin line (< 0.5 yd sideways) and land within 3% of the pin (test). Shots landing in trees near the green are scored as rough (limit).
   - [x] **All 18 holes traced (Nov 29).** `course.py`: tee walks back along the (bent) OSM centreline by the scorecard distance (extended backwards by ≤ 13 yd where the map line is short; test); 13 new greens by eye (OSM green points 0.7–6 yd from the centres, all on the greens; test); automatic bunkers = beige sand blobs ≥ 25 m² that are ≥ 3 m wide or < 20 m long, < 70 m long and < 1000 m² (cart paths 2.2–2.7 m wide and 57–131 m long; check on hole 6: 380/95/74/66 m² vs 387/77/74 by hand; a few wide path sections may remain); fairway band along the bend (test). Strategy: tee shots aimed along the bend (`tee_heading`); chip and approach models blended 60–100 yd (each dataset where it was measured); beyond the golfer's reach (tour 3-wood × drive ratio: 243/200/189/169 yd) lay up with drive-like spread, landing in the fairway half the time; > 40 yd from the centreline = trouble (untraced trees/other holes; without it the model cut doglegs over light trees the darkness rule misses). Checks: values rise with distance (test; caught two model seams); pro vs Broadie fairway column within 0.1 at 40–180 yd and 280–340 yd; pro vs Broadie (2012) length formula within 0.2 on every par 4/5 (test; −0.18 to +0.03). Results: tee aim matters on hole 10 (amateurs 16–22 yd left, saves 0.04–0.07) and hole 7 (6–9 yd left, 0.01–0.02); elsewhere ≤ 0.01. Averages: par 4 3.85/4.34/4.75/5.37, par 5 4.19/4.92/5.34/6.00 (B&K 80/100-golfer par 4 4.65/5.74, par 5 5.36/6.85: amateurs ~0.3–0.8 optimistic; no topped/OB drives). Drives in trouble 4/7/10/14%.
   - Missed greens: instead of scoring every miss with the PGA table, simulate the next shot (chip/pitch with each group's 20–60 yd dispersion and `shots.SHORT_GAME_RATIO` from Table 2), then putt. This removes the "pro scores for amateurs" assumption for misses. Needs: real lies (rough/sand/fringe), data for misses under 20 yd, roll, and amateur putting (Broadie 2008 Table 1).
   - [x] **Done (Nov 28): `scoring.short_game`.** With a skill level, a missed green is a chip/bunker shot that finishes r from the pin, r ~ circular normal with median = Broadie (2008) FRL × distance (rough 20–60 yd: 12.9/15.4/21.0/25.6%; sand 16/30/40/49%); on the green → putt, off → chip again (fixed-point iteration from Table 9; exact quantile averages, no noise). Amateur putting: distance axis stretched as a·ft^b so each group's 50%-make and 2-putt distances map to the PGA 8 and 33 ft. Past 90 ft the putting table continues at its last slope (no clamp). Checks: pro numbers reproduce Table 9 rough/sand at 20–60 yd within 0.14 (test); simulated sand save from 15 yd 59/25/14/6% vs Broadie 50/26/17/7% (independent, test); **par-3 averages 3.02/3.43/3.79/4.30 vs PGA ~3.05, B&K 80-golfer 3.47, 100-golfer 4.33 (was 3.06/3.35/–/3.65)**. Replaces the "3 − p" bunker stand-in; the bunker question now picks whose bunker play is simulated. Effects: par 3s still flag-optimal (≤ 0.003); test hole high am 14 → 10 yd left, flag cost 0.080 → 0.050. Assumptions: chip data (20–60 yd) used at all distances; fringe/fairway = rough; skill=None keeps the published PGA tables (R1 unchanged).
4. Deploy the web app (the course will show how). It doesn't need to be pretty yet; it needs to be live and correct.

### Phase 4: Results and extensions (Nov 21 – Dec 1; demo day + final app, code, README, video due Tue Dec 1)
1. Main results:
   - Strokes saved per hole and per round by skill group. **Done (Nov 29): `results.py` → `results/round.csv`, shown in the app.** Best aim chosen with seed 1, its saving measured with fresh seed 2 (common random numbers for both aims) so selection luck doesn't inflate it. Strokes saved per round vs the greedy aim (flag / middle of fairway): pro 0.002 ± 0.006, low am 0.063 ± 0.008, mid 0.078 ± 0.005, high 0.065 ± 0.007 (mean ± sd over 5 fresh seeds): real for amateurs but tiny; almost all from hole 10 (0.04–0.07) and hole 7. Model scores (greedy aims): 63.2 / 72.8 / 79.9 / 90.8 (par 72, white tees). Low am is inside its group's 70–83 range; mid and high are ~5–10 below theirs (the known optimism on par 4s/5s).
   - The best aim offset against dispersion (does it grow in proportion, as the hypothesis says?).
   - The effects of fade/draw and wind.
     **Tee-shot curve done (Nov 30, Sean's idea: a slice matters most off the tee).** `shots.drive_curve` flies the tour driver (Trackman launch/spin) at the golfer's carry (drive x 275/297) with the spin-axis tilt: 10/20/30 deg -> mid am 12/24/35 yd. `tee_points(curve=)` makes drives finish where a straight drive aimed `curve` yd further right would (same length and pattern, turned about the tee, so shorter drives curve less in proportion). Two earlier versions were wrong and caught by the check 'a known curve can't beat a straight hitter': a constant sideways shift (pattern stayed along the left start line: slicer 0.12 better on dogleg 10) and a turn with the length set by the wider aim point (~3 yd longer). Checks (test): on the symmetric par 4 the best score equals the straight hitter's (to 0.0001) and aiming at -curve costs < 0.002; no tilt leaves drives unchanged. Results: hole 10 mid am 25 deg slice aims 51 yd left (straight 22), middle costs 0.30. App: curve slider +-30 deg applies to tee shots; aims +-60 (approach) / +-90 (tee). Limits: no distance loss from a slice, no curve while rolling, amateurs launch like tour pros; random slices stay in Table 1's spread (not double counted).
2. Sensitivity: how results change with the green-size assumption, with pro vs amateur scoring tables, and with the distance-error model.
3. Optional "my game" mode: 15–20 Five Iron shots per club gives Sean's own launch, spin and dispersion.
4. On-course check (qualitative only; see the review notes on why a score comparison over a few rounds can't detect the effect).
5. README, a video of 5 minutes or less (question → app → how we know it's right), final deploy.

### Phase 5: Exam prep (Dec 1–3)
- Demo day is practice for explaining the project out loud.
- Run self-quizzes on every module, the physics, the statistics (Monte Carlo error, common random numbers), every check, and the assumptions.

## Data plan

Rule from the course: data counts only if it's downloaded and in the repo.
- Everything under `data/external/` was downloaded on Oct 29 with no account, key or application, and opened to check the values.
- Each folder's `SOURCE.md` has the URL, licence and the exact command to download it again.
- Papers are kept once each, in `sources/`.

| Model input | In hand | Where | Status / caveat |
|---|---|---|---|
| Club launch data (pros) | Trackman 2019 PGA Tour averages: speed, launch, spin, carry, landing angle | xlsx `tour_clubs_2019`; `sources/PGA-AVERAGES-INTERACTIVE.pdf` | ✅ |
| Club launch data (amateurs) | R&A/USGA *Driving Distance Review 2023*, Table 6: mean drive by handicap (<6: 239, 6–12: 220, 13–20: 200, 21+: 177 yd) | `data/external/randa_usga_2023_distance_report/` | ⚠️ Driver distance only; no launch, spin or irons. |
| Club launch data (amateurs, cont.) | Trackman driver ball speed by handicap | `data/external/web_text_only_NOT_DATASETS/` | ❌ Web text only, so not a dataset. Citation only. |
| Club launch data (amateurs, cont.) | USGA R22-01 *Launch conditions of male and female golfers of different skill levels* | — | ❌ The server blocks scripted downloads (403). **Sean:** try opening it in a browser and saving it to `sources/`. It's the best source for amateur launch and spin. |
| Dispersion by skill | Broadie (2008): tee direction SD 4.0/5.4/6.4/8.1°; 100–150 yd greens hit and median remaining distance | xlsx `skill_groups`; `sources/broadie_wscg_v_200802.pdf` | ✅ Tee direction is measured directly. Approach dispersion must be **fitted** to % greens and median remaining distance; no published approach SDs. |
| Dispersion (cross-check) | Broadie & Ko (2009) Tables 1–2; Arccos proximity by handicap (web text) | xlsx `skill_sim_targets`, `skill_benchmarks` | ✅ / ⚠️ web text |
| Strokes-gained baseline | Broadie (2012) Table 9 (PGA, by lie) plus the PGA putting model | xlsx `broadie_strokes`, `putting_pga` | ✅ Pros only. **No amateur table is publicly downloadable** (only in *Every Shot Counts* and apps). Decision: use the pro table as the common yardstick, as B&K did with a single scratch baseline, and state it as an assumption. |
| Drag/lift coefficients | US Patent 6,729,976 Tables 3–5 (spin ratio 0.085–0.284) | xlsx `aero_coefficients`, `aero_flight_check` | ✅ Covers a drive's flight; irons and wedges reach spin ratio ~0.45. |
| Drag/lift (second source) | US Patent 6,186,002 (USGA): 43 measured CD/CL points, Re 0.8–2.0×10⁵, spin ratio 0.04–0.22, plus a fitted model | `data/external/usga_patent_6186002_liftdrag/` | ✅ Lets us compare two independent tables, but it doesn't fill the high-spin gap either. No open table above spin ratio 0.3 was found, so wedge flight is an extrapolation and gets checked against Trackman PW/9-iron carries. |
| Drag/lift (figures only) | Lyu et al. (2018) | `sources/proceedings-02-00238-v2.pdf` | ⚠️ Values appear only in plots. |
| Wind, temperature, pressure, humidity | Open-Meteo hourly 2021–2025 at the course (ERA5 reanalysis) | `data/external/openmeteo_weather/` | ✅ Model output, not a weather station. Mean wind 6.7 mph. |
| Weather (station) | NOAA ISD hourly, Allegheny County Airport KAGC, 7.5 km away | `data/external/noaa_isd_kagc/` | ✅ Real observations; ends 2025-08-25; values need decoding (e.g. `+0150` = 15.0 °C). Use it to cross-check Open-Meteo. |
| Elevation | USGS 3DEP 1 m bare-earth DEM of the course | `data/external/usgs_3dep_dem/` | ✅ 307–373 m across the holes, **66 m (216 ft) of relief**, so uphill/downhill shots matter more here than air density does. |
| Course outlines | NAIP 0.6 m aerial photo (2022, public domain) with a world file | `data/external/naip_imagery/` | ✅ Trace greens, fairways, bunkers and water from this. **Don't trace from the 18Birdies/Google screenshots**: Google's terms forbid building map datasets from its imagery. The screenshots are still fine to *read* yardages from. |
| Course scorecard | Par, yards and stroke index for 18 holes; OSM hole centrelines | xlsx `south_park_holes`; `data/south_park_osm_export.geojson` | ✅ OSM has no green, fairway or bunker polygons. |

**Reproduction targets, in order**
1. **R1 (Phase 1):** Broadie's baseline is self-consistent at approach distances. A feasibility test gave 2.870 vs 2.865 at 125 yd.
2. **R2 (Phase 1):** the 100–150 yd greens-hit and median-remaining-distance stats for Am1–Am3 (Broadie 2008, Table 2).
3. **R3 (Phase 2):** the patent's Table 5 flight distance, time and landing angle. ✅ Passes (Nov 27): within 2 yd, 0.05 s, 1.1°.

Broadie & Ko's headline results (round score 100.3; 20 yd of extra distance saving 1.2 strokes) **cannot** be reproduced. They depend on the paper's course maps, its "bad shot" mixture model, and its tree/recovery rules, all of which the paper leaves out. Use those numbers as context, not as checks.
