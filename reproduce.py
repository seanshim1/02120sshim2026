"""Reproduction R1: is Broadie's baseline consistent with itself at approach distances?

Broadie (2012) Table 9 says how many strokes a PGA pro needs, on average, to hole out from
the fairway (e.g. 2.865 from 125 yd, interpolated between the 120 and 140 yd rows).
Broadie (2008) Table 2 says how accurate pros are from 100-150 yd on the fairway (Pro1):
85% of approaches hit the green, and the median shot finishes 5.4% of the starting distance
from the hole.

If both are right and our scoring is right, then simulating shots with that accuracy and
scoring where they land should give back Table 9:
    expected strokes = 1 (the approach shot) + average strokes to finish from where it lands

Assumptions (state these in the README):
  - The scatter is circular: x and y errors are independent normals with the same sigma.
  - The green is a circle centred on the pin, sized so that exactly 85% of shots hit it.
  - Every miss is scored as rough (a mix of rough, sand and fringe in reality).
  - The 100-150 yd stats are applied unchanged at 100, 125 and 150 yd.

Run:  python reproduce.py      (from the repo root)
"""
import numpy as np
import scoring
import shots

GREENS_HIT = 0.85          # Pro1, fairway, 100-150 yd: fraction of greens hit (Broadie 2008, Table 2)
MEDIAN_LEFT = 0.054        # median remaining distance as a fraction of the starting distance
N = 200_000                # shots per distance: enough that Monte Carlo error is ~0.001 strokes


def fit_circular(distance, greens_hit=GREENS_HIT, median_left=MEDIAN_LEFT):
    """Scatter sigma and green radius (yards) that match both of Broadie's stats exactly.

    For a circular normal scatter, the chance of finishing within x of the pin is
        P(r <= x) = 1 - exp(-x^2 / (2 sigma^2)).
    Median: P = 0.5           ->  x = sigma * sqrt(2 ln 2)        (= 1.177 sigma)
    Green:  P = greens_hit    ->  x = sigma * sqrt(-2 ln(1 - greens_hit))
    """
    sigma = median_left * distance / np.sqrt(2 * np.log(2))
    radius = sigma * np.sqrt(-2 * np.log(1 - greens_hit))
    return sigma, radius


def approach_stats(points, hole):
    """Fraction of greens hit, and median remaining distance as a fraction of the start."""
    d, on_green, _ = scoring.lies(points, hole)
    return on_green.mean(), np.median(d) / hole["pin"][1]


def simulate(distance, radius=None, seed=1, n=N):
    """Expected strokes from `distance` yards (1 + average strokes to finish), with the fitted
    scatter. `radius` overrides the fitted green radius (for the sensitivity check).
    Returns (expected strokes, greens hit, median remaining fraction)."""
    sigma, fitted = fit_circular(distance)
    hole = {"pin": (0, distance), "green_radius": fitted if radius is None else radius,
            "water_x": np.inf}                       # no water on this hole
    points = shots.circular_points(hole["pin"], sigma, np.random.default_rng(seed), n)
    greens, median = approach_stats(points, hole)
    return 1 + scoring.strokes_to_finish(points, hole).mean(), greens, median


def broadie_table(distance):
    """Broadie (2012) Table 9, fairway column, interpolated to `distance` yards."""
    return np.interp(distance, scoring.strokes.distance_yards, scoring.strokes.fairway)


if __name__ == "__main__":
    print("R1: simulated pro approach vs Broadie Table 9 (fairway)")
    print(" dist  sigma  green r  greens  median   model  Broadie   diff")
    for dist in (100, 125, 150):
        sigma, radius = fit_circular(dist)
        model, greens, median = simulate(dist)
        table = broadie_table(dist)
        print(f"{dist:5d} {sigma:6.2f} {radius:8.2f} {greens:7.1%} {median:7.2%} "
              f"{model:7.3f} {table:8.3f} {model - table:+6.3f}")

    print("\nSensitivity at 125 yd: same scatter, different green radius")
    _, fitted = fit_circular(125)
    for r in (fitted - 2, fitted - 1, fitted, fitted + 1, fitted + 2):
        model, greens, _ = simulate(125, radius=r)
        print(f"  radius {r:5.2f} yd: greens {greens:5.1%}, expected {model:.3f} ({model - broadie_table(125):+.3f})")
