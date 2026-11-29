"""Scoring: expected strokes to hole out from where a shot lands.

Uses Broadie (2012) Table 9 (PGA Tour strokes to finish by lie and distance) and the
PGA Tour putting table. These are pro numbers; using them for amateurs is an assumption.
Knows nothing about ball flight or shot errors.

A hole is a dict, in yards (x = left/right of the target line, y = down the line):
    {"pin": (x, y), "green_radius": r, "water_x": w, "bunkers": [polygon, ...]}
The green is a circle of radius r around the pin; water is everywhere right of x = w.
"bunkers" is optional: a list of (n, 2) arrays of polygon corners (see course.py). A ball
inside one (and not on the green) is in the sand. Everything else is rough.

Data: data/golf_project_data.xlsx (run from the repo root).
"""
import numpy as np
import pandas as pd
from matplotlib.path import Path

DATA = "data/golf_project_data.xlsx"
FEET_PER_YARD = 3

# Bunker skill as sand save % (up and down from a greenside bunker), Broadie (2008), on the
# skill_groups sheet. From a bunker you either get up and down (2 strokes) or, usually, take
# 3, so strokes ~ 3 - p. For a pro (p = 0.50) that gives 2.50, matching Table 9's sand
# column at 10-20 yd (2.43-2.53). So a golfer with sand save p pays (PRO_SAND_SAVE - p)
# extra strokes from sand. It ignores taking 4+, so it is a LOWER bound for poor players.
PRO_SAND_SAVE = 0.50
SAND_SAVE = {"Tour pro": 0.50, "Low amateur (70-83)": 0.26,
             "Mid amateur (84-97)": 0.17, "High amateur (97-120)": 0.07}

strokes = pd.read_excel(DATA, sheet_name="broadie_strokes")
putts = pd.read_excel(DATA, sheet_name="putting_pga")


def lies(points, hole):
    """Distance from the pin (yards) for each landing point, and whether it is on the green,
    in the water, or in a bunker (point-in-polygon test)."""
    pin = hole["pin"]
    d = np.hypot(points[:, 0] - pin[0], points[:, 1] - pin[1])
    on_green = d <= hole["green_radius"]
    in_water = points[:, 0] > hole["water_x"]
    in_sand = np.zeros(len(points), dtype=bool)
    for bunker in hole.get("bunkers", []):
        in_sand |= Path(bunker).contains_points(points)
    return d, on_green, in_water, in_sand & ~on_green


def strokes_to_finish(points, hole, sand_save=PRO_SAND_SAVE):
    """Average strokes to hole out from each landing point (water costs a penalty).
    sand_save: the golfer's sand save rate (0-1); the PGA value leaves Table 9 unchanged."""
    d, on_green, in_water, in_sand = lies(points, hole)
    pin = hole["pin"]
    rough = np.interp(d, strokes.distance_yards, strokes.rough)
    sand = np.interp(d, strokes.distance_yards, strokes.sand) + (PRO_SAND_SAVE - sand_save)
    green = np.interp(d * FEET_PER_YARD, putts.distance_feet, putts.avg_putts)
    drop = np.interp(np.hypot(hole["water_x"] - pin[0], points[:, 1] - pin[1]), strokes.distance_yards, strokes.rough)
    return np.where(in_water, 1 + drop, np.where(on_green, green, np.where(in_sand, sand, rough)))
