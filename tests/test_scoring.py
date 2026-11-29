"""Tests for scoring.py: strokes to finish from a landing spot.

One landing spot per lie (green, rough, water, sand), each worked out by hand from the tables,
and the bunker-skill (sand save) adjustment.
"""
import numpy as np
import scoring

# A tiny made-up hole: pin 150 yd away, green radius 14 yd, water right of x = 18 yd.
HOLE = {"pin": (0, 150), "green_radius": 14, "water_x": 18}


def test_on_green_uses_putting_table():
    # 10 ft (= 10/3 yd) past the pin is on the green; the putting table says 1.614 putts from 10 ft.
    points = np.array([[0, 150 + 10 / 3]])
    assert abs(scoring.strokes_to_finish(points, HOLE)[0] - 1.614) < 1e-9


def test_rough_uses_broadie_table():
    # 20 yd past the pin is off the green (radius 14) and dry (x = 0 < 18), so it is rough.
    # Broadie's rough column at exactly 20 yd is 2.59, so no interpolation is needed.
    points = np.array([[0, 150 + 20]])
    assert abs(scoring.strokes_to_finish(points, HOLE)[0] - 2.59) < 1e-9


def test_water_adds_penalty_and_drop():
    # x = 30 > 18, so the ball is in the water. Drop on the water line, level with the
    # landing spot: (18, 150), which is 18 yd from the pin. Rough at 18 yd, interpolated
    # between 10 yd (2.34) and 20 yd (2.59): 2.34 + 0.8 * 0.25 = 2.54. Plus 1 penalty = 3.54.
    points = np.array([[30, 150]])
    assert abs(scoring.strokes_to_finish(points, HOLE)[0] - 3.54) < 1e-9


# ---- bunker skill (sand save %) ----
BUNKER_HOLE = {"pin": (0, 150), "green_radius": 14, "water_x": np.inf,
               "bunkers": [np.array([[-1.0, 169.0], [1.0, 169.0], [1.0, 171.0], [-1.0, 171.0]])]}
IN_BUNKER = np.array([[0.0, 170.0]])                 # 20 yd past the pin, inside the bunker


def test_simple_sand_model_matches_pro_table():
    # The model behind the sand-save input: up and down (2) or not (3), so strokes = 3 - p.
    # With the PGA sand save (50%) that must reproduce Table 9's sand column at 10-20 yd.
    for d in (10, 20):
        table = np.interp(d, scoring.strokes.distance_yards, scoring.strokes.sand)
        assert abs((3 - scoring.PRO_SAND_SAVE) - table) < 0.1, (d, table)


def test_sand_save_adds_the_difference():
    # Pro sand save leaves the table unchanged (2.53 at 20 yd); a 7% sand save adds
    # 0.50 - 0.07 = 0.43 strokes. Only sand changes: the rough is still the pro value.
    pro = scoring.strokes_to_finish(IN_BUNKER, BUNKER_HOLE)[0]
    poor = scoring.strokes_to_finish(IN_BUNKER, BUNKER_HOLE, sand_save=0.07)[0]
    assert abs(pro - 2.53) < 1e-9
    assert abs(poor - (2.53 + 0.43)) < 1e-9
    rough = np.array([[0.0, 130.0]])
    assert scoring.strokes_to_finish(rough, BUNKER_HOLE, 0.07)[0] == scoring.strokes_to_finish(rough, BUNKER_HOLE)[0]
