"""Tests for flight.py: the ball-flight physics.

No-air formula, PGA Tour driver carry, the 9-iron speed lookup round trip, the 3-D
behaviour (wind and spin-axis tilt push the ball the right way), air density, and the
patent's Table 5 test flights (distance, flight time, landing angle), and the vectorized
landings() matching the one-ball loop exactly.
"""
import math
import flight
import numpy as np
import pandas as pd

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


# ---- air density ----

def test_standard_atmosphere_density():
    # Published standard: dry air at 15 C and 1013.25 hPa has density 1.225 kg/m^3.
    assert abs(flight.air_density(15, 1013.25, 0) - 1.225) < 0.001


def test_air_thins_when_warm_low_pressure_or_humid():
    # Ideal gas: density falls as temperature rises and as pressure falls. Water vapour is
    # lighter than dry air, so humid air is thinner than dry air at the same T and p.
    d = flight.air_density
    assert d(35, 1013, 50) < d(0, 1013, 50)
    assert d(15, 980, 50) < d(15, 1030, 50)
    assert d(30, 1013, 100) < d(30, 1013, 0)


def test_zero_density_is_no_air():
    # Hand-solvable: with rho = 0 there is no drag or lift, so the flight must be exactly
    # the no-air one.
    assert flight.landing(106.4, NINE.launch_angle_deg, NINE.spin_rate_rpm, rho=0.0) == \
        flight.landing(106.4, NINE.launch_angle_deg, NINE.spin_rate_rpm, air=False)


def test_thinner_air_carries_further():
    # Less dense air means less drag (and less lift); for these launch conditions the drag
    # saving wins, so the ball carries further, e.g. on a warm day at South Park.
    thick, thin = (flight.carry_yards(106.4, NINE.launch_angle_deg, NINE.spin_rate_rpm, rho=r)
                   for r in (1.225, 1.12))
    assert thin > thick


# ---- R3: the patent's own test flights (US 6,729,976 Table 5) ----

def test_patent_table5_flights():
    # The patent flew the prior-art ball in two orientations (PP, PH). Our coefficients are
    # the average of the two, so compare with the average flight. Time and landing angle
    # check HOW the ball flies, not only where it lands.
    # Tolerances: honest error is <= 2.0 yd, 0.05 s, 1.1 deg. Planted bugs: drag 10% high
    # moves carry 14-19 yd; no spin decay moves carry only ~2 yd but time 0.11-0.18 s.
    table = pd.read_excel(flight.DATA, sheet_name="aero_flight_check")
    table = table[table.ball == "prior_art"]
    for (speed, launch, rpm), rows in table.groupby(["ball_speed_mph", "launch_angle_deg", "spin_rpm"]):
        xs, ys, zs = flight.trajectory(speed, launch, rpm)
        time = (len(ys) - 1) * 0.002                       # steps x dt (trajectory's default)
        angle = math.degrees(math.atan2(zs[-2] - zs[-1], ys[-1] - ys[-2]))
        assert abs(ys[-1] - rows.flight_distance_yards.mean()) < 3.0, (speed, ys[-1])
        assert abs(time - rows.flight_time_s.mean()) < 0.1, (speed, time)
        assert abs(angle - rows.impact_angle_deg.mean()) < 2.0, (speed, angle)


# ---- vectorized flights ----

def test_landings_matches_one_ball_at_a_time():
    # landings() flies many balls at once with the same steps as trajectory(), so it must
    # give exactly the same landing spots (in still air, and with wind, curve and thin air).
    speeds = np.linspace(40, 160, 13)
    for kwargs in ({}, {"wind_mph": (10, -10)}, {"tilt_deg": 10, "rho": 1.146}):
        xs, ys = flight.landings(speeds, NINE.launch_angle_deg, NINE.spin_rate_rpm, **kwargs)
        for s, x, y in zip(speeds, xs, ys):
            assert (x, y) == flight.landing(s, NINE.launch_angle_deg, NINE.spin_rate_rpm, **kwargs)
