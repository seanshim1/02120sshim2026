"""Scoring: expected strokes to hole out from where a shot lands.

Uses Broadie (2012) Table 9 (PGA Tour strokes to finish by lie and distance) and the
PGA Tour putting table. These are pro numbers; using them for amateurs is an assumption.
Knows nothing about ball flight or shot errors.

A hole is a dict, in yards (x = left/right of the target line, y = down the line):
    {"pin": (x, y), "green_radius": r, "water_x": w}
The green is a circle of radius r around the pin; water is everywhere right of x = w.

Data: data/golf_project_data.xlsx (run from the repo root).
"""
import numpy as np
import pandas as pd

DATA = "data/golf_project_data.xlsx"
FEET_PER_YARD = 3

strokes = pd.read_excel(DATA, sheet_name="broadie_strokes")
putts = pd.read_excel(DATA, sheet_name="putting_pga")


def lies(points, hole):
    """Distance from the pin (yards) for each landing point, and whether it is on the green
    or in the water."""
    pin = hole["pin"]
    d = np.hypot(points[:, 0] - pin[0], points[:, 1] - pin[1])
    on_green = d <= hole["green_radius"]
    in_water = points[:, 0] > hole["water_x"]
    return d, on_green, in_water


def strokes_to_finish(points, hole):
    """Average strokes to hole out from each landing point (water costs a penalty)."""
    d, on_green, in_water = lies(points, hole)
    pin = hole["pin"]
    rough = np.interp(d, strokes.distance_yards, strokes.rough)
    green = np.interp(d * FEET_PER_YARD, putts.distance_feet, putts.avg_putts)
    drop = np.interp(np.hypot(hole["water_x"] - pin[0], points[:, 1] - pin[1]), strokes.distance_yards, strokes.rough)
    return np.where(in_water, 1 + drop, np.where(on_green, green, rough))
