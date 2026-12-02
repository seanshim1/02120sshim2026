# Where Should a Golfer Aim?

02-120 final project (CMU, Fall 2026), Sean Shim.

**Live app:** https://golf-aim.streamlit.app/
**Video demo (5 min):** *link added once recorded*

## The question

For a golfer with a given shot dispersion, **where should they aim** to take the fewest
strokes, and **how much does aiming straight at the flag cost them?**

1. **Error propagation.** How do errors at impact (start direction, ball speed, curve) and
   the conditions (wind, air density) turn into a pattern of landing spots?
2. **Strategy.** How far does the best aim move away from a hazard as the scatter grows,
   and does a crosswind or a fade/draw move it by the amount of curve?
3. **Value of strategy.** Over a round at South Park (Pittsburgh), how many strokes does the
   best aim save each skill group compared with aiming at the flag? Aiming at the flag is
   the "greedy" assumption made by Broadie & Ko (2009).

## The answer, in short

- **Near a big penalty, aim matters.** On a 150-yd approach with water 18 yd right of the
  pin, the best aim moves away from the water as the scatter grows: tour pro 0 yd, low
  amateur 2 yd left, mid 4 yd, high amateur 10 yd. Aiming at the flag costs the high
  amateur 0.05 strokes on that one shot.
- **Wind and curve shift the aim by the drift.** On a hole without hazards, a 10 mph
  crosswind (about 10 yd of drift on a 150-yd shot) or a 10° fade moves the best aim about
  10 yd the other way, for every skill level. Off the tee a slice curves a drive 20–55 yd, so
  on the dogleg 10th a mid amateur who slices should aim 51 yd left (straight hitter: 22 yd);
  aiming down the middle would cost them 0.3 strokes.
- **At South Park, strategy is worth almost nothing.** The best aim saves amateurs
  0.06–0.08 strokes per round (about one stroke every 12–16 rounds) and saves a tour pro
  nothing measurable (0.002 ± 0.006; mean ± spread over 5 fresh sets of shots, and the app's
  table shows one of those sets). Almost all of it comes from one hole, the dogleg 10th,
  where amateurs should cut part of the corner (aim 16–22 yd left). The course has no
  water, and its bunkers and trees are mostly at the sides, so aiming at the flag or down
  the middle is close to best everywhere else.

## How the model works

Each shot is simulated thousands of times, every landing spot is scored with how many
strokes it leaves, and every aim point is tried. Five steps, one file each:

1. **Ball flight (`flight.py`).** A 3-D flight with gravity, drag and backspin lift, stepped
   every 0.002 s. Lift and drag coefficients come from a golf-ball patent (US 6,729,976);
   wind changes the airspeed, a tilted spin axis curves the ball, and air density comes
   from the ideal gas law (South Park's typical air is 6.5% thinner than standard).
2. **The golfer's errors (`shots.py`).** Each shot gets a random start direction and ball
   speed. Their sizes are set so that each skill group's median miss matches Broadie (2008)
   Table 2 (5.4% of the distance for tour pros up to 17.3% for 97–120 shooters). The club
   is the one whose tour carry is closest to the distance. Drives follow Broadie & Ko's
   model with each group's measured direction spread and driving distance.
3. **Scoring (`scoring.py`).** Each landing spot is green, sand, rough, trees or water. On
   the green, putts come from the PGA putting table, stretched so each amateur group makes
   50% and averages two putts from its own measured distances. A missed green is a chip
   (or bunker shot) whose accuracy comes from the same paper for that group: on the green,
   putt; off it, chip again.
4. **The course (`course.py`).** The 18 holes were traced from a public-domain aerial photo
   (USDA NAIP): greens fitted by eye, bunkers found by sand colour (cart paths told apart by
   shape), trees by darkness, tees placed at the scorecard distance along each hole's
   OpenStreetMap centreline.
5. **Strategy (`optimize.py`).** Every aim point (30 yd left to 30 yd right for the round table;
   in the app the range widens to cover any curve or wind) is tried with the
   same random shots (common random numbers, so differences come from the aim, not luck).
   For the round table, the best aim is chosen with one set of shots (seed 1) and its saving
   is measured with a fresh set (seed 2), because the lowest of 61 noisy averages is lucky.
   On par 4s and 5s the tee shot is chosen with Broadie & Ko's one-shot lookahead: each
   landing spot is worth the expected strokes of the next shot from there, aimed at the
   flag, laying up if the green is out of reach.

## How we know it's right

Every part was checked against something it was not tuned to. All of these are automated
tests in `tests/` (59 tests).

| Check | Expected | Model |
|---|---|---|
| Flight with no air vs the textbook formula (150 mph, 30°) | 434.1 yd | 434.0 yd |
| Tour driver carry (Trackman) | 275 yd | 275.3 yd |
| Patent test flights, 145 and 168 mph: carry, time, landing angle | 218.9 yd, 5.39 s, 28.4° / 269.1 yd, 6.92 s, 38.8° | 220.8, 5.40, 27.3 / 270.8, 6.96, 38.9 |
| Standard air density | 1.225 kg/m³ | 1.2250 |
| **R1:** pro strokes-to-finish from the fairway (Broadie 2012) at 100 / 125 / 150 yd | 2.800 / 2.865 / 2.945 | 2.791 / 2.867 / 2.928 |
| Simulated short game with pro numbers vs Broadie's rough and sand tables, 20–60 yd | — | within 0.14 strokes |
| Sand save % (never used to build the model) | 50 / 26 / 17 / 7% | 59 / 25 / 14 / 6% |
| Par-3 average score at South Park vs real golfers | PGA ~3.05, 80-golfer 3.47, 100-golfer 4.33 | 3.00 / 3.40 / 4.27 |
| Pro score on each par 4 and 5 vs Broadie's formula 2.38 + 0.0041 × length | — | within 0.2 on all 14 holes |
| Traced greens: depth vs the yardage markers | 25 / 19 / 27 / 26 yd | 25.3 / 21.3 / 25.7 / 26.3 yd |
| Symmetric hole, no hazards | best aim at the centre | within the 2-yd noise |
| Water on one side | aim moves away as scatter grows | yes (monotonic) |
| Crosswind or fade on a symmetric hole | aim moves by the drift | within 2 yd |
| Steady fade off the tee, symmetric par 4 | aim moves by the curve, same best score | equal to 0.0001 strokes |
| Next shot from a ball 90 yd off-line vs the same shot on the 150-yd test hole (with fade, draw or none) | identical (+1 stroke) | equal to 1e-15 |
| Expected strokes vs distance | never easier further away | yes (caught two bugs) |

## Assumptions and limits

- **Amateurs are a little too good on par 4s and 5s.** Simulated drives have no topped
  shots or out-of-bounds, so the high amateur scores 90.8 on a par-72 course (their group
  shoots 97–120 on typical, longer courses). Par 3s match real scores closely.
- **The fairway is an assumed 30-yd band**, because its edges don't show in the photo.
  More than 40 yd from the centreline counts as trouble (untraced trees, other holes).
- **Accuracy data is used beyond where it was measured:** approach accuracy (measured at
  100–150 yd) is used out to each golfer's reach, and is about 0.2–0.4 strokes too
  optimistic for pros at 220–240 yd.
- **Short irons fly 4–7 yd too far** compared with Trackman, because the lift/drag data
  stops at the spin of a long iron; we keep its last value rather than invent new data.
  This barely moves the best aims (the swing speed is re-chosen to reach the target), but
  makes wind effects uncertain by about 30% (a 10 mph crosswind moves a 150-yd shot 10–13 yd).
- **The golfer knows the wind exactly**, and it blows the same at every height. Wind is not
  applied on par 4s and 5s yet.
- **A fade, slice or draw is a steady curve**, the same on every shot. Approach shots curve by
  `flight.py`'s drift for each shot's ball speed; drives (which come from Broadie & Ko's
  model, not the flight physics) finish where a straight drive aimed that far over would, using
  `flight.py`'s curve for the tour driver at the golfer's carry. So the golfer aims the other
  way by the curve (a mid amateur's 25° slice: 29 yd off the tee) and scores about the same;
  a real slice also loses distance, which is not modelled.
- **Every hole is flat.** South Park has 66 m of elevation change (USGS 1 m map), and uphill or
  downhill shots play shorter or longer; that is probably a bigger distance effect than the
  air density, and it is not modelled.
- The pin is in the middle of each green; oval greens are replaced by a circle of the same
  area. A few wide cart-path sections may show up as bunkers.
- **Open question:** with the green size fitted to pros, simulated amateur greens-hit rates
  are 5–10 points below Broadie's (63 / 46 / 25%), whatever the miss shape.

**Future work:** elevation from the USGS map, a course with water (water as polygons), topped and out-of-bounds drives,
miss shapes measured from data, wind on tee shots.

## Using the app

Pick a hole (a 150-yd test hole with water, or any of the 18 South Park holes), your skill
level, your usual miss (left/right or short/long), and how good you are out of bunkers.
The left plot shows where your shots land at the aim you choose; the right plot shows the
expected strokes for every aim, with the best one starred. On par 3s and the test hole you
can add wind and South Park's thinner air; your usual fade, slice or draw works on every hole. On par 4s and 5s you choose the
tee shot, or place your ball with the sliders to get the best aim for your next shot (beyond your reach, the app tells you to lay up and gives the lay-up value). The
table at the bottom is the whole round: strokes saved on each hole by each skill level.

## Project map

The model is a pipeline. Each file does one job and hands its result to the next:

```
flight.py  →  shots.py  →  scoring.py  →  optimize.py  →  main.py / results.py / plots.py / app.py
 physics      random       strokes left    try every       show the
              shots        from a spot     aim point       results
                              ↑
                          course.py (the South Park holes, traced from the aerial photo)
```

| File | What it does |
|---|---|
| `app.py` | The website: pick a hole, skill level and aim, see where shots land, the best aim, and the round table. |
| `results.py` | Strokes saved per hole and per round at South Park for each skill level; writes `results/round.csv`. |
| `main.py` | Runs the checks, prints the best aim for each skill level, saves `figures/best_aim.png`. |
| `plots.py` | Makes the figures: `figures/aim_sweep.gif` and `figures/bk_shot_model.png`. |
| `flight.py` | Ball-flight physics (gravity, drag, backspin lift, wind, air density): how far a shot carries. |
| `shots.py` | Random landing spots for a golfer, with errors calibrated to Broadie (2008). |
| `scoring.py` | Green, sand, rough or water? Then the average strokes to finish, with each skill level's own short game and putting. |
| `course.py` | Traces the 18 South Park holes (greens, bunkers, trees, fairway band) from the NAIP aerial photo into `data/south_park_shapes.json`. |
| `optimize.py` | Tries every aim point with the same random shots and picks the best one; tee shots and the next shot on par 4s and 5s. |
| `reproduce.py` | Reproduction R1: our model gives back Broadie's published strokes-to-finish. |
| `flight_check.py` | Club-by-club report of simulated carries against Trackman tour averages. |

| Folder | What is in it |
|---|---|
| `figures/` | Every image and animation the code makes. |
| `results/` | Result tables the code makes (`round.csv`, from `results.py`). |
| `tests/` | pytest tests, one file per module (`test_flight.py` tests `flight.py`, ...). |
| `data/` | The data workbook and downloaded public datasets (each with a `SOURCE.md`). |
| `sources/` | The papers the model is built on. |
| `docs/` | Project proposal. |
| `journal/` | Build journal (written automatically by the course hook). |

`PLAN.md` has the plan, milestones and data sources.

## How to run

You don't need to install anything to use the live app. To run it yourself (Python 3.11+),
from the repo root:

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/streamlit run app.py           # the app, locally
.venv/bin/python main.py                 # checks and best aims on the test hole
.venv/bin/python reproduce.py            # R1 report
.venv/bin/python results.py              # round table (about 2 minutes)
.venv/bin/python course.py               # re-trace the South Park holes
.venv/bin/python plots.py                # figures
.venv/bin/python -m pytest tests/ -q     # all tests (about 20 s)
```

## Sources

- Broadie, M. (2008). Assessing golfer performance using Golfmetrics. *Science and Golf V*.
  Skill groups' accuracy, putting, short game and sand play.
- Broadie, M. (2012). Assessing golfer performance on the PGA TOUR. *Interfaces* 42(2).
  Strokes-to-finish tables and the putting model.
- Broadie, M., Ko, S. (2009). A simulation model to analyze the impact of distance and
  direction on golf scores. *Proc. Winter Simulation Conference*. Shot model and one-shot
  lookahead.
- US Patent 6,729,976 B2. Golf ball lift and drag coefficients and test flights.
- Trackman (2019). PGA Tour averages: club speed, launch, spin and carry.
- USDA NAIP 2022 aerial imagery via USGS The National Map (public domain); OpenStreetMap
  hole centrelines; Open-Meteo weather for South Park.
