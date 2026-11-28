"""Tests for shots.py: the calibrated shot errors.

Every miss shape must keep the skill level's accuracy (Broadie's median miss) and give the
shape it was asked for.
"""
import numpy as np
import shots

PIN_Y = 150


def measure(skill, ratio, n=50_000):
    """Median miss (fraction of the distance) and depth/width spread ratio of calibrated
    shots. Uses a different seed from the calibration, so this is a fresh sample."""
    carry_of_speed, base_speed = shots.nine_iron(PIN_Y)
    dir_sd, speed_sd = shots.calibrate(skill, PIN_Y, ratio)
    p = shots.landing_points(0, PIN_Y, dir_sd, speed_sd, np.random.default_rng(7),
                             carry_of_speed, base_speed, n)
    median = np.median(np.hypot(p[:, 0], p[:, 1] - PIN_Y)) / PIN_Y
    return median, np.std(p[:, 1]) / np.std(p[:, 0])


def test_every_shape_keeps_broadie_accuracy():
    # Changing the shape must not change how accurate the golfer is. Tolerance 2% of the
    # target: Monte Carlo error of the calibration and of this check is about 1%.
    for skill, target in shots.SKILLS.items():
        for ratio in shots.SHAPES.values():
            median, _ = measure(skill, ratio)
            assert abs(median / target - 1) < 0.02, (skill, ratio, median)


def test_shape_comes_out_as_asked():
    # depth spread / width spread should match the requested ratio (None = the default).
    # Tolerance 5%: the carry curve isn't perfectly straight, so the widest settings come out
    # a few percent rounder than asked (3.0 gives ~2.9).
    for skill in shots.SKILLS:
        for ratio in shots.SHAPES.values():
            asked = shots.DEFAULT_RATIO if ratio is None else ratio
            _, shape = measure(skill, ratio)
            assert abs(shape / asked - 1) < 0.05, (skill, asked, shape)
