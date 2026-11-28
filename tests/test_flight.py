"""Tests for flight.py: the ball-flight physics.

No-air formula, PGA Tour driver carry, the 9-iron speed lookup round trip, and the 3-D
behaviour: wind and spin-axis tilt push the ball the right way.
"""
import math
import flight
import numpy as np

def test_no_air_matches_formula():
    v = 150 * flight.MPH
    formula = v * v * math.sin(math.radians(60)) / flight.G / flight.YD
    simulated = flight.carry_yards(150, 30, 0, air = False)
    assert abs(simulated - formula) < 0.5


def test_driver_with_air():
    driver = flight.clubs.loc["Driver"]
    simulated = flight.carry_yards(driver.ball_speed_mph, driver.launch_angle_deg, driver.spin_rate_rpm)
    # our methods give an uncertainty of around 1 yard. However, a 1.5 diversion wouldn't be impossible in certain cases. 
    # Since our project is worried about the best aim, a 2 yard dispersion would not affect the average strokes needed.
    assert abs(driver.carry_yards - simulated) < 2.0

def test_carry_to_speed():
    nine = flight.clubs.loc["9 Iron"]
    speeds = np.linspace(80, 135, 23)
    carries = flight.carry_curve(nine.launch_angle_deg, nine.spin_rate_rpm, speeds)
    s = flight.speed_for_carry(150, speeds, carries)
    simulated = flight.carry_yards(s, nine.launch_angle_deg, nine.spin_rate_rpm)
    assert abs(simulated - 150.0) < 0.5


# ---- 3-D flight: wind and spin-axis tilt ----
NINE = flight.clubs.loc["9 Iron"]


def nine_iron(**kwargs):
    """Landing (yards right, yards forward) of a 150-yd 9-iron (106.4 mph)."""
    return flight.landing(106.4, NINE.launch_angle_deg, NINE.spin_rate_rpm, **kwargs)


def test_straight_shot_stays_on_line():
    # No tilt and no wind: nothing pushes sideways, so the ball lands exactly on the line.
    assert nine_iron()[0] == 0.0


def test_wind_does_nothing_without_air():
    # Hand-solvable: wind acts only through drag and lift, so with no air it can't matter.
    still = flight.landing(150, 30, 0, air=False)
    windy = flight.landing(150, 30, 0, wind_mph=(15, -15), air=False)
    assert still == windy


def test_crosswind_pushes_ball_downwind():
    # Wind blowing right moves the ball right; the opposite wind is the mirror image.
    right, left = nine_iron(wind_mph=(10, 0)), nine_iron(wind_mph=(-10, 0))
    assert right[0] > 0
    assert abs(right[0] + left[0]) < 1e-9
    assert abs(right[1] - left[1]) < 1e-9


def test_headwind_hurts_more_than_tailwind_helps():
    # Drag grows with the square of airspeed, so a headwind costs more carry than the same
    # tailwind adds.
    still = nine_iron()[1]
    head, tail = nine_iron(wind_mph=(0, -10))[1], nine_iron(wind_mph=(0, 10))[1]
    assert head < still < tail
    assert still - head > tail - still


def test_tilted_spin_axis_curves_the_ball():
    # Positive tilt curves right (fade), negative the mirror image (draw). Tilting moves some
    # lift sideways, so less holds the ball up and it carries a little shorter.
    fade, draw = nine_iron(tilt_deg=10), nine_iron(tilt_deg=-10)
    assert fade[0] > 0
    assert abs(fade[0] + draw[0]) < 1e-9
    assert fade[1] < nine_iron()[1]
