"""Tests for results.py: the round table the app shows (results/round.csv).

The file must cover every hole for every skill level, and its savings must look like
measurements, not luck: chosen with one seed, measured with another, so none is clearly
negative.
"""
import pandas as pd
import shots

TABLE = pd.read_csv("results/round.csv")


def test_every_hole_and_skill():
    assert len(TABLE) == 18 * len(shots.SKILLS)
    assert set(TABLE.skill) == set(shots.SKILLS) and set(TABLE.hole) == set(range(1, 19))


def test_savings_are_not_luck():
    # A best aim measured with fresh shots can come out slightly worse than the greedy aim
    # when aim doesn't matter (noise ~0.003 per hole), but never by much.
    assert TABLE.saved.min() > -0.01, TABLE.nsmallest(3, "saved")
