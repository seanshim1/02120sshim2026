"""Tests for flight.py: the ball-flight physics.

No-air formula, PGA Tour driver carry, and the 9-iron speed lookup round trip.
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
