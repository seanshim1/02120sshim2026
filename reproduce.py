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

Step 3 repeats R1 with Broadie & Ko's shot model (shots.bk_points): a direction angle and a
distance error that is a fraction of the shot. That has one more unknown than the circle, so
the shape is fixed by DIST_DIR_RATIO (an assumption) and the report shows ratios 1, 1.5 and 3.

Run:  python reproduce.py      (from the repo root)
"""
import numpy as np
import scoring
import shots

GREENS_HIT = 0.85          # Pro1, fairway, 100-150 yd: fraction of greens hit (Broadie 2008, Table 2)
MEDIAN_LEFT = 0.054        # median remaining distance as a fraction of the starting distance
N = 200_000                # shots per distance: enough that Monte Carlo error is ~0.001 strokes
DIST_DIR_RATIO = 1.5       # depth spread / width spread. Pro1's measured "dist/dir" (Broadie 2008,
                           # Table 2) is for 20-60 yd shots; using it at 100-150 yd is an assumption.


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
    d, on_green, _, _ = scoring.lies(points, hole)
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


def bk_median_left(sigma_dir_deg, ratio, seed=1, n=N):
    """Median remaining distance (fraction of the start) for B&K shots with direction spread
    sigma_dir_deg and distance spread sigma_dist = ratio * tan(sigma_dir_deg).
    It doesn't depend on the distance, because B&K's errors are angles and fractions."""
    sigma_dist = ratio * np.tan(np.radians(sigma_dir_deg))
    points = shots.bk_points(1.0, sigma_dir_deg, sigma_dist, np.random.default_rng(seed), n)
    return np.median(np.hypot(points[:, 0], points[:, 1] - 1.0))


def fit_bk(ratio=DIST_DIR_RATIO, median_left=MEDIAN_LEFT):
    """Direction spread (degrees) and distance spread (fraction) whose median miss is
    median_left, with depth spread = ratio x width spread. Found by bisection: the median
    miss grows with sigma_dir, so keep halving the interval [lo, hi] that contains the answer."""
    lo, hi = 0.01, 20.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if bk_median_left(mid, ratio) < median_left:
            lo = mid                                 # too accurate: answer is above mid
        else:
            hi = mid                                 # too wild: answer is below mid
    sigma_dir = (lo + hi) / 2
    return sigma_dir, ratio * np.tan(np.radians(sigma_dir))


def simulate_bk(distance, ratio=DIST_DIR_RATIO, seed=1, n=N):
    """Like simulate(), but with B&K shots. The green radius is whatever circle around the
    pin holds GREENS_HIT of the shots. Returns (expected strokes, green radius)."""
    sigma_dir, sigma_dist = fit_bk(ratio)
    points = shots.bk_points(distance, sigma_dir, sigma_dist, np.random.default_rng(seed), n)
    radius = np.quantile(np.hypot(points[:, 0], points[:, 1] - distance), GREENS_HIT)
    hole = {"pin": (0, distance), "green_radius": radius, "water_x": np.inf}
    return 1 + scoring.strokes_to_finish(points, hole).mean(), radius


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

    print("\nR1 again with Broadie & Ko's shot model (direction angle + distance fraction)")
    print(" ratio  sigma_dir  sigma_dist |  100 yd  125 yd  150 yd   (Broadie 2.800 2.865 2.945)")
    for ratio in (1.0, DIST_DIR_RATIO, 3.0):
        sigma_dir, sigma_dist = fit_bk(ratio)
        models = [simulate_bk(d, ratio)[0] for d in (100, 125, 150)]
        print(f"{ratio:6.1f} {sigma_dir:8.2f} deg {sigma_dist:9.1%}  | " + "  ".join(f"{m:6.3f}" for m in models))
