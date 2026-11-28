"""Tests for scoring.py: strokes to finish from a landing spot.

One landing spot per lie (green, rough, water), each worked out by hand from the tables.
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
