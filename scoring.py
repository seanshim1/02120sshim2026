"""Scoring: expected strokes to hole out from where a shot lands.

Two versions:
  - skill=None: Broadie (2012) Table 9 (PGA Tour strokes to finish by lie and distance) and
    the PGA putting table, exactly as published. Used for the R1 reproduction.
  - skill given: the golfer's OWN short game, simulated (short_game below). A missed green
    is a chip (or a bunker shot) that finishes a random distance from the pin; if it is on
    the green the golfer putts, otherwise they chip again. Chip accuracy and putting come
    from Broadie (2008) Tables 1-2 for that skill group (skill_groups sheet). With pro
    numbers it reproduces Table 9's rough and sand columns at 20-60 yd (within 0.14).
Knows nothing about ball flight or shot errors.

A hole is a dict, in yards (x = left/right of the target line, y = down the line):
    {"pin": (x, y), "green_radius": r, "water_x": w, "bunkers": [polygon, ...]}
The green is a circle of radius r around the pin; water is everywhere right of x = w.
"bunkers" is optional: a list of (n, 2) arrays of polygon corners (see course.py). A ball
inside one (and not on the green) is in the sand. Everything else is rough.

Data: data/golf_project_data.xlsx (run from the repo root).
"""
import functools
import math
import numpy as np
import pandas as pd
from matplotlib.path import Path

DATA = "data/golf_project_data.xlsx"
FEET_PER_YARD = 3

strokes = pd.read_excel(DATA, sheet_name="broadie_strokes")
putts = pd.read_excel(DATA, sheet_name="putting_pga")
groups = pd.read_excel(DATA, sheet_name="skill_groups").set_index("group")

# Skill level -> Broadie (2008) group. Tour pro chips like Pro1 (scores 64-71, the 20-60 yd
# data has no combined "Pro" row) and putts like the PGA table.
GROUP = {"Tour pro": "Pro", "Low amateur (70-83)": "Am1",
         "Mid amateur (84-97)": "Am2", "High amateur (97-120)": "Am3"}
PGA_ONE_PUTT_50, PGA_TWO_PUTTS = 8.0, 33.0           # feet: where putting_pga gives 50% one-putts / 2.0 putts
MEDIAN_TO_SIGMA = math.sqrt(2 * math.log(2))         # circular normal: median miss = sigma x this
RAYLEIGH = np.sqrt(-2 * np.log(1 - (np.arange(400) + 0.5) / 400))   # 400 evenly spaced miss distances (sigma = 1)
DISTANCES = np.arange(0, 301.0)                      # yards: the short-game table's grid
END_SLOPE = putts.avg_putts.iloc[-1] - putts.avg_putts.iloc[-2]     # putts per foot at 90 ft


def inside(points, polygons):
    """True for each point inside any of the polygons."""
    hit = np.zeros(len(points), dtype=bool)
    for poly in polygons:
        hit |= Path(poly).contains_points(points)
    return hit


def lies(points, hole):
    """Distance from the pin (yards) for each landing point, and whether it is on the green,
    in the water, or in a bunker (point-in-polygon test)."""
    pin = hole["pin"]
    d = np.hypot(points[:, 0] - pin[0], points[:, 1] - pin[1])
    on_green = d <= hole["green_radius"]
    in_water = points[:, 0] > hole["water_x"]
    in_sand = inside(points, hole.get("bunkers", []))
    return d, on_green, in_water, in_sand & ~on_green


def pro_feet(feet, skill):
    """The putt length a PGA pro would find equally hard. Stretches the distance axis as
    a * feet^b so the group's 50%-make distance maps to 8 ft and its 2-putt distance to 33 ft
    (two facts, two unknowns). Tour pro: unchanged."""
    if skill is None or skill == "Tour pro":
        return np.asarray(feet, dtype=float)
    g = groups.loc[GROUP[skill]]
    b = math.log(PGA_TWO_PUTTS / PGA_ONE_PUTT_50) / math.log(g.avg_two_putt_distance_ft / g.putt_50pct_distance_ft)
    a = PGA_ONE_PUTT_50 / g.putt_50pct_distance_ft ** b
    return a * np.asarray(feet, dtype=float) ** b


def avg_putts(feet, skill=None):
    """Average putts from `feet` for a skill level (None = PGA). Past the table's 90 ft it
    continues at the table's last slope instead of stopping flat (np.interp would clamp)."""
    x = pro_feet(feet, skill)
    return np.interp(x, putts.distance_feet, putts.avg_putts) + np.maximum(x - putts.distance_feet.iloc[-1], 0) * END_SLOPE


def one_putt_prob(feet, skill=None):
    """Chance of holing the first putt from `feet` (used for the sand-save check)."""
    return np.interp(pro_feet(feet, skill), putts.distance_feet, putts.one_putt_prob)


def median_leave(skill, lie):
    """Median distance left after a short shot, as a fraction of the distance before it
    (Broadie's FRL): rough = 20-60 yd shots from the rough, sand = greenside bunker shots."""
    if lie == "sand":
        return groups.loc[GROUP[skill], "sand_median_frl_pct"] / 100
    row = "Pro1" if skill == "Tour pro" else GROUP[skill]
    return groups.loc[row, f"short_20_60_median_frl_pct_{lie}"] / 100


@functools.lru_cache
def short_game(skill, green_radius, bunker_skill=None):
    """Average strokes to hole out from the rough, from sand and from the fairway at each of
    DISTANCES, for one skill level, on a round green of this radius around the pin. bunker_skill: whose bunker
    play to use (a skill level; None = the same as skill).

    One short shot finishes r yards from the pin, r spread like a circular normal miss whose
    median is median_leave x the distance. Then: on the green -> putt; off it -> chip again
    from the rough. 'Chip again' needs the rough values themselves, so start from Table 9 and
    repeat until they stop changing. Averages use 400 evenly spaced values of r (quantiles),
    so there is no random noise."""
    def one_shot(leave, rough):
        r = (leave * DISTANCES / MEDIAN_TO_SIGMA)[:, None] * RAYLEIGH[None, :]
        after = np.where(r <= green_radius, avg_putts(r * FEET_PER_YARD, skill), np.interp(r, DISTANCES, rough))
        return 1 + after.mean(axis=1)

    rough = np.interp(DISTANCES, strokes.distance_yards, strokes.rough)
    for _ in range(30):
        rough = one_shot(median_leave(skill, "rough"), rough)
    sand = one_shot(median_leave(bunker_skill or skill, "sand"), rough)
    fairway = one_shot(median_leave(skill, "fairway"), rough)
    return rough, sand, fairway


def strokes_to_finish(points, hole, skill=None, bunker_skill=None):
    """Average strokes to hole out from each landing point (water costs a penalty and a drop).
    skill=None uses the published PGA tables; a skill level uses that golfer's short game."""
    d, on_green, in_water, in_sand = lies(points, hole)
    pin = hole["pin"]
    drop_d = np.hypot(hole["water_x"] - pin[0], points[:, 1] - pin[1])
    if skill is None:
        rough_table, sand_table, grid = strokes.rough, strokes.sand, strokes.distance_yards
    else:
        (rough_table, sand_table, _), grid = short_game(skill, hole["green_radius"], bunker_skill), DISTANCES
    rough, sand, drop = (np.interp(x, grid, t) for x, t in ((d, rough_table), (d, sand_table), (drop_d, rough_table)))
    green = avg_putts(d * FEET_PER_YARD, skill)
    return np.where(in_water, 1 + drop, np.where(on_green, green, np.where(in_sand, sand, rough)))
