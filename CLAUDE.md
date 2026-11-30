# Where Should a Golfer Aim? (02-120 final project, CMU Fall 2026)

Sean Shim's final project for 02-120 Programming for Scientists, written in Python with Claude as a collaborator.
The plan, milestones and data sources are in PLAN.md. Read it at the start of each session and update it when something changes.

## The question

**Main question.** For a golfer with a given shot dispersion, where should they aim (and with which club) to minimize expected strokes, and how much does aiming straight at the flag cost them?

Sub-questions. Each one has a check and something the app shows:

1. **Error propagation.** How do errors at impact (start direction, ball speed, spin-axis tilt) and conditions (wind, air density, elevation change) turn into a landing pattern?
   - Check: the no-air parabola, Trackman tour carries, the patent's Table 5 flight distance, time and landing angle, and dispersion matched to Broadie (2008).
   - App shows: the simulated landing pattern drawn on the hole.
2. **Strategy.** How far does the best aim point move away from a hazard as dispersion grows, and does a fade/draw or crosswind shift it by the amount of curve?
   - Check: on a symmetric hole the best aim is the centre line.
   - Check: pro dispersion from 125 yd must reproduce Broadie's baseline (2.865 strokes).
   - Check: the aim must move away from water monotonically as scatter grows.
   - App shows: the best-aim marker and a curve of expected strokes against aim point.
3. **Value of strategy.** How many strokes per round does the best aim save at South Park for each skill group, compared with aiming at the flag? Aiming at the flag is the "greedy" assumption Broadie & Ko (2009) made.
   - Check: aiming at the flag must reproduce the greens-hit stats in Broadie (2008) Table 2 (85/63/46/25% from 100–150 yd).
   - App shows: a per-hole table of strokes saved.

## How Sean is graded, and so how we work

- 35% is the build journal (session logs in `journal/` plus git history), read at checkpoints.
- 35% is a closed, on-paper exam on Dec 3 about the science, the computation, and what Sean learned. Sean must understand every line, not just have it run.
- Every session should include teaching and quizzing. Teach the science and the code, quiz Sean, have Sean explain ideas back, and wait for the answers before going on.
- After writing code, explain it. When something breaks, debug it together and don't just hand over a fix.
- Build the smallest working version first and check it against a known answer before extending it. Resist building everything at once.
- Every model change needs a check: a hand-solvable special case, a published value, or a behaviour the science requires. "It runs" is not a check.
- Sean writes their own commit messages. Never commit on Sean's behalf. At the end of every session, remind Sean to commit and push.
- **Never edit anything in `.claude/hooks/`.** `save_journal.py` must stay identical to the course's official copy, even if a linter or type checker flags it. The only allowed change is to replace it, unchanged, with a newer official version when the course publishes updated setup instructions and Sean asks for it. That happened on Nov 3, from `project/journal/setup.txt`. `.git/hooks/pre-commit` is also the course's file; leave it as installed.

## Layout

- Code stays at the root (no package folder): `flight.py` → `shots.py` → `scoring.py` → `optimize.py`, plus `course.py` (traces the South Park holes), `reproduce.py`, the scripts `main.py`, `results.py`, `plots.py`, `flight_check.py`, and the web app `app.py`. The README has a one-line map of each. Run everything from the repo root; it reads `data/golf_project_data.xlsx` by relative path.
- `figures/`: every image the code saves (`best_aim.png`, `aim_sweep.gif`, `bk_shot_model.png`).
- `results/`: result tables the code saves (`round.csv` from `results.py`, read by the app).
- `tests/`: one pytest file per module.
- `data/`
  - `golf_project_data.xlsx`: its `README`, `gaps` and `sources` sheets document every table.
  - `south_park_osm_export.geojson`: hole centrelines and cart paths only. It has no green, fairway or bunker outlines.
  - `south_park_holes/`: 18Birdies screenshots on Google Maps imagery, with yardage markers. Read yardages from them, but don't trace polygons from them (Google's terms forbid it).
  - `external/`: downloaded public datasets, one folder each with a `SOURCE.md`. Weather (Open-Meteo, NOAA KAGC), USGS 1 m elevation, NAIP aerial photo (trace hole polygons from this), R&A driving distance, USGA lift/drag patent. Coverage and gaps are in the PLAN.md data plan.
- `sources/`: papers and the course project description (`Project_Description_F26.pdf`).
- `docs/`: Sean's proposal.
- `journal/`: written by the course hook. Don't edit it by hand.
- Environment: `.venv/` (Python 3.14), with dependencies in `requirements.txt`. Run `.venv/bin/python main.py`.

## Modelling conventions

- Units:
  - The hole is in yards. x is left (−) / right (+) of the target line; y is down the line from the ball.
  - Physics is in SI internally.
  - The putting table is in feet.
  - Put conversions in named constants, not bare numbers.
- Shot model: Broadie & Ko (2009) eqs. 11–12, with a direction angle α ~ N(0, σα) and distance l = d(1 + σd·X).
- Scoring: Broadie (2012) Table 9, PGA strokes-to-finish by lie and distance. Using pro values for amateurs is an assumption; say so wherever it matters.
- Use the same random draws for every candidate aim point (common random numbers) so that comparisons between aims are fair.
