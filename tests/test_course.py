"""Tests for course.py: the traced South Park holes.

The map conversion (UTM) and the traced green must match known distances, and scoring
must put a ball on the green, in a bunker or in the rough correctly.
"""
import math
import numpy as np
import pandas as pd
import course
import scoring

HOLE6 = course.load(6)


def test_utm_origin():
    # Hand-solvable: on zone 17's central meridian (81 W) at the equator, UTM is defined as
    # easting 500,000 m, northing 0.
    x, y = course.utm17(-81.0, 0.0)
    assert abs(x - 500000) < 1e-6 and abs(y) < 1e-6


def test_hole6_centreline_length():
    # The data sheet lists hole 6's OSM centreline as 186 yd (rounded to whole yards).
    tee, green = course.utm17(-80.0008753, 40.3218421), course.utm17(-79.9993891, 40.3228721)
    sheet = pd.read_excel(scoring.DATA, sheet_name="south_park_holes").set_index("hole")
    assert abs(math.dist(tee, green) / course.YD - sheet.loc[6, "osm_centerline_yards"]) < 1.0


def test_hole6_green_matches_yardage_markers():
    # 18Birdies markers: front 171, middle 185, back 196 yd. Honest error ~2 yd (whole-yard
    # markers, the real green is not a perfect circle, tee position). A wrong pixel size or
    # a feet/metres slip would be off by 10+ yd. Tolerance 3 yd.
    d, r = HOLE6["pin"][1], HOLE6["green_radius"]
    for traced, marker in ((d - r, 171), (d, 185), (d + r, 196)):
        assert abs(traced - marker) < 3, (traced, marker)


def test_lies_on_hole6():
    # Pin -> green; middle of the right-side bunker -> sand; 40 yd left -> rough.
    right_bunker = max(HOLE6["bunkers"], key=lambda b: b[:, 0].mean())
    points = np.array([HOLE6["pin"], right_bunker.mean(axis=0), HOLE6["pin"] + [-40, 0]])
    _, on_green, in_water, in_sand = scoring.lies(points, HOLE6)
    assert list(on_green) == [True, False, False]
    assert list(in_sand) == [False, True, False]
    assert not in_water.any()


def test_sand_scores_from_the_sand_column():
    # A ball in a bunker 20 yd from the pin should cost Broadie's sand value (2.53), not
    # the rough value (2.59), at the same distance.
    square = np.array([[-1.0, 19.0], [1.0, 19.0], [1.0, 21.0], [-1.0, 21.0]])
    hole = {"pin": np.array([0.0, 0.0]), "green_radius": 5, "water_x": np.inf, "bunkers": [square]}
    assert abs(scoring.strokes_to_finish(np.array([[0.0, 20.0]]), hole)[0] - 2.53) < 1e-9
