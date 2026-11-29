"""Tests for optimize.py: behaviour the best aim must show.

No water -> aim at the centre; water on one side -> aim moves away as scatter grows, and
more so for sideways misses; common random numbers make neighbouring aims precise;
crosswind and fade/draw shift the best aim by the amount of drift; worse bunker players aim
further from a one-sided bunker.
"""
import numpy as np
import main
import optimize
import scoring
import shots

# Skill levels from tightest to widest dispersion.
SKILLS = list(shots.SKILLS)


def test_no_water_aims_at_centre():
    # With no hazard, the hole is symmetric left/right, so the best aim should be the pin.
    # The curve is very flat near 0 (1 yd of aim changes the average by about 0.001 strokes,
    # less than the Monte Carlo noise), so the best aim can land 1-2 yd off centre by chance.
    dry = {"pin": (0, 150), "green_radius": 14, "water_x": np.inf}
    aims = np.arange(-10, 11, 1.0)
    for name in SKILLS:
        _, means = optimize.sweep(aims, name, dry)
        aim, _ = optimize.best_aim(aims, means)
        assert abs(aim) <= 2, f"{name}: best aim {aim} yd on a symmetric hole"


def test_aim_moves_away_from_water_as_scatter_grows():
    # Water on the right: no skill level should aim toward it (right of the pin), a wider
    # dispersion should never aim closer to the water than a tighter one, and the widest
    # should aim strictly further left than the tightest. (A tour pro may aim straight at
    # the flag: their sideways spread is ~7 yd and the water is 18 yd away.)
    bests = []
    for name in SKILLS:
        _, means = optimize.sweep(main.AIMS, name, main.HOLE)
        bests.append(optimize.best_aim(main.AIMS, means)[0])
    assert all(b <= 0 for b in bests), bests
    assert all(np.diff(bests) <= 0), bests
    assert bests[-1] < bests[0], bests


def test_common_random_numbers_make_neighbouring_aims_precise():
    # Why sweep() reuses one seed for every aim: the difference between two aims 1 yd apart
    # should vary much less from seed to seed with the same shots than with new shots for
    # each aim. Measured over 20 seeds: 4-8x less spread for every skill level (but only
    # ~1.2-1.6x for aims 10 yd apart, where most shots change lie anyway). Threshold 3x.
    aims = np.array([-5.0, -6.0])
    for name in SKILLS:
        same, new = [], []
        for seed in range(1, 21):
            means = optimize.sweep(aims, name, main.HOLE, seed=seed)[1]
            same.append(means[0] - means[1])
            first = optimize.sweep(aims[:1], name, main.HOLE, seed=seed)[1][0]
            second = optimize.sweep(aims[1:], name, main.HOLE, seed=1000 + seed)[1][0]
            new.append(first - second)
        assert np.std(new) > 3 * np.std(same), (name, np.std(new), np.std(same))


def test_sideways_misses_aim_further_from_side_water():
    # Same accuracy, different shape: the water is to the side, so a golfer whose misses go
    # more left/right must aim at least as far from it as one whose misses go short/long,
    # and the most sideways shape strictly further than the most short/long one.
    skill = "High amateur (97-120)"
    ratios = sorted(r for r in shots.SHAPES.values() if r is not None)   # sideways -> short/long
    bests = []
    for ratio in ratios:
        _, means = optimize.sweep(main.AIMS, skill, main.HOLE, ratio)
        bests.append(optimize.best_aim(main.AIMS, means)[0])
    assert all(np.diff(bests) >= 0), list(zip(ratios, bests))
    assert bests[0] < bests[-1], list(zip(ratios, bests))


def test_curve_and_crosswind_shift_aim_by_the_drift():
    # Sub-question 2 check: on a symmetric hole (no water), the best aim must cancel the
    # ball's sideways drift, so it moves by the amount of curve, the other way. Tolerance
    # 2 yd: the curve is flat near its bottom (see the no-water test above).
    dry = {"pin": (0, 150), "green_radius": 14, "water_x": np.inf}
    aims = np.arange(-30, 31, 1.0)
    for kwargs in ({"wind_mph": (10, 0)}, {"wind_mph": (-10, 0)}, {"tilt_deg": 10}, {"tilt_deg": -10}):
        _, drift_of_speed, base_speed = shots.conditions(150, kwargs.get("tilt_deg", 0.0),
                                                         kwargs.get("wind_mph", (0.0, 0.0)))
        drift = float(drift_of_speed(base_speed))
        for name in SKILLS:
            _, means = optimize.sweep(aims, name, dry, **kwargs)
            aim, _ = optimize.best_aim(aims, means)
            assert abs(aim + drift) <= 2, (kwargs, name, aim, drift)


def test_worse_bunker_players_aim_further_from_a_bunker():
    # A bunker on one side only (where the test hole has water): as sand save gets worse,
    # the high amateur (widest scatter, so most shots reach the bunker) must aim at least as
    # far from it, and the worst strictly further than with pro-level bunker play.
    # Measured: 1, 3, 4, 4 yd left for sand save 50/26/17/7%.
    bunker = np.array([[14.0, 130.0], [30.0, 130.0], [30.0, 170.0], [14.0, 170.0]])
    hole = {"pin": np.array([0.0, 150.0]), "green_radius": 14, "water_x": np.inf, "bunkers": [bunker]}
    bests = [optimize.best_aim(main.AIMS, optimize.sweep(main.AIMS, "High amateur (97-120)", hole,
                                                         sand_save=p)[1])[0]
             for p in sorted(scoring.SAND_SAVE.values(), reverse=True)]
    assert all(np.diff(bests) <= 0), bests
    assert bests[-1] < bests[0], bests
