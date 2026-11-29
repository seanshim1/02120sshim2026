"""Tests for course.py: the traced South Park holes.

The map conversion (UTM) and the traced greens must match known distances (OSM centreline,
18Birdies green depths), and scoring must put a ball on the green, in a bunker or in the
rough correctly.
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


# 18Birdies front/back markers (yards). Only back - front is used: the markers are measured
# from the app's ball icon, which is not always the scorecard tee (hole 13: 37 yd forward).
MARKERS = {6: (171, 196), 8: (126, 145), 13: (182, 209), 15: (150, 176)}


def test_green_depth_matches_yardage_markers():
    # Traced green depth (2 x radius) vs the markers' back - front. Honest error ~2 yd (whole-
    # yard markers, greens are not perfect circles); a wrong pixel size would be off by
    # 10+ yd. Tolerance 3 yd.
    for n, (front, back) in MARKERS.items():
        depth = 2 * course.load(n)["green_radius"]
        assert abs(depth - (back - front)) < 3, (n, depth, back - front)


def test_map_green_point_is_on_traced_green():
    # The traced green (by eye on the photo) and the end of the OSM centreline were made
    # independently. The OSM point marks "the green", not its exact centre, so it must fall
    # ON the traced green. Measured: 0.3-2.1 yd from the centre on the par 3s, 6.2 yd on
    # hole 18 (radius 14.5 yd; the mapper clicked its back-right part).
    for n, green in course.OSM_GREEN.items():
        traced = course.pixel_to_utm([course.TRACING[n]["green_centre"]])[0]
        radius = course.load(n)["green_radius"]
        assert math.dist(course.utm17(*green), traced) / course.YD < radius, n


def test_map_tee_is_at_or_behind_white_tee():
    # We slide the tee along the map's centreline to the scorecard distance. That is only
    # reasonable if the map's tee point is at or behind the white tee (within 3 yd).
    for n, green in course.OSM_GREEN.items():
        line = math.dist(course.utm17(*course.TRACING[n]["line_start"]), course.utm17(*green)) / course.YD
        assert line > course.scorecard_yards(n) - 3, (n, line)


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
