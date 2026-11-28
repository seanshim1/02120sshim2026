"""Tests for reproduce.py: reproduction R1 against Broadie's published numbers.

Hand-solved fits, code checks, and the science check (Table 9) with both shot models.
"""
import numpy as np
import reproduce
import shots


def test_fit_by_hand_at_125():
    # Worked by hand: sigma = 0.054 * 125 / sqrt(2 ln 2) = 6.75 / 1.1774 = 5.733 yd,
    # radius = 5.733 * sqrt(-2 ln 0.15) = 5.733 * 1.9479 = 11.167 yd.
    sigma, radius = reproduce.fit_circular(125)
    assert abs(sigma - 5.733) < 0.001
    assert abs(radius - 11.167) < 0.001


def test_fitted_scatter_reproduces_broadie_accuracy():
    # Simulated shots with the fitted sigma and radius must show 85% greens and a 5.4%
    # median miss. This checks the CODE against the formula, not the science: the radius is
    # built to hold 85% of shots, so with a correct formula this always passes. The science
    # check is test_r1_matches_broadie_table_9, which compares with a different table.
    # Tolerances: Monte Carlo error with 200,000 shots is about 0.1% for
    # greens hit and 0.01% for the median, so 0.5% and 0.05% leave room for that only.
    for dist in (100, 125, 150):
        _, greens, median = reproduce.simulate(dist)
        assert abs(greens - 0.85) < 0.005, (dist, greens)
        assert abs(median - 0.054) < 0.0005, (dist, median)


def test_r1_matches_broadie_table_9():
    # 1 + strokes to finish after the approach must give back Broadie's own table.
    # Tolerance 0.02 strokes: our honest error is Monte Carlo (~0.001), table rounding
    # (0.005) and the assumptions (circular scatter, misses all rough, one set of stats for
    # 100-150 yd); mistakes that should fail are scoring misses as fairway (-0.025), a green
    # 1 yd off in radius (~0.025), or forgetting the +1 (a whole stroke).
    for dist in (100, 125, 150):
        model, _, _ = reproduce.simulate(dist)
        assert abs(model - reproduce.broadie_table(dist)) < 0.02, (dist, model)


def test_bk_with_no_error_lands_on_target():
    # Hand-solvable case: with zero direction and distance error every shot lands on the pin.
    # With only distance error, every shot stays on the target line (x = 0).
    rng = np.random.default_rng(1)
    assert np.allclose(shots.bk_points(125, 0, 0, rng, n=10), [0, 125])
    assert np.allclose(shots.bk_points(125, 0, 0.05, rng, n=10)[:, 0], 0)


def test_bk_with_equal_spreads_matches_circular_fit():
    # Special case: with ratio 1 the B&K scatter is (almost) a circle, so it must give back
    # R1's hand-solved circle: width spread 5.733 yd at 125 yd. Tolerance 0.05 yd: an angle
    # error is not exactly a sideways shift (sin vs. straight line), worth ~0.02 yd here.
    sigma_dir, sigma_dist = reproduce.fit_bk(ratio=1.0)
    sigma, _ = reproduce.fit_circular(125)
    assert abs(125 * np.tan(np.radians(sigma_dir)) - sigma) < 0.05
    assert abs(125 * sigma_dist - sigma) < 0.05


def test_r1_with_bk_shots_matches_broadie_table_9():
    # Same science check as above, with B&K's shot model and the assumed shape ratio.
    for dist in (100, 125, 150):
        model, _ = reproduce.simulate_bk(dist)
        assert abs(model - reproduce.broadie_table(dist)) < 0.02, (dist, model)
