"""Shots: random landing spots for a golfer of a given skill.

Knows nothing about scoring. Uses flight.py only to turn ball speed into carry.

Shot errors by skill: direction spread (degrees) is Broadie (2008) Table 1 for tee shots,
used here as a stand-in for approach shots. The speed spread (fraction of ball speed) is a
PLACEHOLDER guess; it still has to be calibrated to Broadie (2008) Table 2.
"""
import math
import numpy as np
import flight

SHOTS = 4000
SKILLS = {"Tour pro": (4.0, 0.03), "Low amateur (70-83)": (5.4, 0.045),
          "Mid amateur (84-97)": (6.4, 0.055), "High amateur (97-120)": (8.1, 0.07)}


def nine_iron(pin_y):
    """Carry as a function of ball speed for a 9-iron's launch and spin, and the ball
    speed whose carry is exactly pin_y yards."""
    nine = flight.clubs.loc["9 Iron"]
    speeds = np.linspace(80, 135, 23)
    carries = flight.carry_curve(nine.launch_angle_deg, nine.spin_rate_rpm, speeds)
    carry_of_speed = lambda s: np.interp(s, speeds, carries)
    return carry_of_speed, flight.speed_for_carry(pin_y, speeds, carries)


def circular_points(pin, sigma, rng, n=SHOTS):
    """n landing spots scattered around the pin: x and y errors are each normal with
    standard deviation sigma (yards). Used for reproducing Broadie's baseline (R1)."""
    return np.column_stack([pin[0] + rng.normal(0, sigma, n), pin[1] + rng.normal(0, sigma, n)])


def landing_points(aim_x, pin_y, dir_sd, speed_sd, rng, carry_of_speed, base_speed, n=SHOTS):
    """n random shots aimed at (aim_x, pin_y), with errors in direction and ball speed."""
    aim_angle = math.atan2(aim_x, pin_y)
    angle = aim_angle + np.radians(rng.normal(0, dir_sd, n))
    dist = carry_of_speed(base_speed * (1 + rng.normal(0, speed_sd, n)))
    return np.column_stack([dist * np.sin(angle), dist * np.cos(angle)])
