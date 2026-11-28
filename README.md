# Where Should a Golfer Aim?

02-120 final project (CMU, Fall 2026), Sean Shim.

**Live app:** https://golf-aim.streamlit.app/

For a golfer with a given shot dispersion, where should they aim to take the fewest strokes,
and how much does aiming straight at the flag cost them?

## Project map

The model is a pipeline. Each file does one job and hands its result to the next:

```
flight.py  →  shots.py  →  scoring.py  →  optimize.py  →  main.py / plots.py / app.py
 physics      random       strokes left    try every       show the
              shots        from a spot     aim point       results
```

| File | What it does |
|---|---|
| `app.py` | The website: pick a skill level and an aim, see where shots land and the best aim. |
| `main.py` | Runs the checks, prints the best aim for each skill level, saves `figures/best_aim.png`. |
| `plots.py` | Makes the figures: `figures/aim_sweep.gif` and `figures/bk_shot_model.png`. |
| `flight.py` | Ball-flight physics (gravity, drag, backspin lift): how far a shot carries. |
| `shots.py` | Random landing spots for a golfer, with errors calibrated to Broadie (2008). |
| `scoring.py` | Green, rough or water? Then the average strokes to finish from there. |
| `optimize.py` | Tries every aim point with the same random shots and picks the best one. |
| `reproduce.py` | Reproduction R1: our model gives back Broadie's published strokes-to-finish. |
| `flight_check.py` | Club-by-club report of simulated carries against Trackman tour averages. |

| Folder | What is in it |
|---|---|
| `figures/` | Every image and animation the code makes. |
| `tests/` | pytest tests, one file per module (`test_flight.py` tests `flight.py`, ...). |
| `data/` | The data workbook and downloaded public datasets (each with a `SOURCE.md`). |
| `sources/` | The papers the model is built on. |
| `docs/` | Project proposal. |
| `journal/` | Build journal (written automatically by the course hook). |

`PLAN.md` has the plan, milestones and data sources.

## How to run

From the repo root, with the virtual environment:

```
.venv/bin/python main.py                 # checks and best aims
.venv/bin/python plots.py                # figures
.venv/bin/python reproduce.py            # R1 report
.venv/bin/python -m pytest tests/ -q     # all tests
.venv/bin/streamlit run app.py           # the app, locally
```
