"""Shots: random landing spots for a golfer of a given skill.

Knows nothing about scoring. Uses flight.py only to turn ball speed into carry.

How the shot errors are set (calibrate):
  - SIZE comes from the skill level: Broadie (2008) Table 2, median remaining distance after
    approaches from the fairway, 100-150 yd. Every shape below keeps this the same.
  - SHAPE is how the error splits between sideways (direction) and long/short (distance):
    depth spread / width spread. The user can pick it; "Don't know" uses DEFAULT_RATIO.
    No published number gives the shape at 100-150 yd (Broadie's greens-hit stats can't pin
    it down either), so the default is a round pattern (1.0): a neutral placeholder, to be
    replaced by values measured from Broadie (2008) Figure 5.
"""
import functools
import math
import numpy as np
import flight

SHOTS = 4000
CALIBRATION_SHOTS = 20_000

# Median remaining distance / starting distance, fairway, 100-150 yd (Broadie 2008, Table 2).
SKILLS = {"Tour pro": 0.054, "Low amateur (70-83)": 0.087,
          "Mid amateur (84-97)": 0.120, "High amateur (97-120)": 0.173}

DEFAULT_RATIO = 1.0
SHAPES = {"Don't know": None, "Mostly left/right": 0.7, "About even": 1.0,
          "Mostly short/long": 2.0, "Very short/long": 3.0}

# Measured "dist/dir" ratio for 20-60 yd shots (Broadie 2008, Table 2). Not used yet: it is
# for the short game, once whole holes are simulated (Phase 3).
SHORT_GAME_RATIO = {"Tour pro": 1.5, "Low amateur (70-83)": 3.2,
                    "Mid amateur (84-97)": 3.3, "High amateur (97-120)": 3.1}


@functools.lru_cache
def conditions(pin_y, tilt_deg=0.0, wind_mph=(0.0, 0.0), rho=flight.RHO):
    """A 9-iron in these conditions, tabulated against ball speed once, then interpolated:
    carry_of_speed (yards down the line), drift_of_speed (yards right, from wind and curve),
    and base_speed, the speed whose carry in these conditions is exactly pin_y yards (the
    golfer allows for the wind in distance, e.g. more club into a headwind)."""
    nine = flight.clubs.loc["9 Iron"]
    speeds = np.linspace(40, 160, 49)                # 2.5 mph steps; wide enough that wild shots are not clamped
    landings = np.array([flight.landing(s, nine.launch_angle_deg, nine.spin_rate_rpm, tilt_deg, wind_mph, rho)
                         for s in speeds])
    drifts, carries = landings[:, 0], landings[:, 1]
    carry_of_speed = lambda s: np.interp(s, speeds, carries)
    drift_of_speed = lambda s: np.interp(s, speeds, drifts)
    return carry_of_speed, drift_of_speed, flight.speed_for_carry(pin_y, speeds, carries)


def nine_iron(pin_y):
    """Carry as a function of ball speed for a 9-iron in still, standard air, and the ball
    speed whose carry is exactly pin_y yards."""
    carry_of_speed, _, base_speed = conditions(pin_y)
    return carry_of_speed, base_speed


def circular_points(pin, sigma, rng, n=SHOTS):
    """n landing spots scattered around the pin: x and y errors are each normal with
    standard deviation sigma (yards). Used for reproducing Broadie's baseline (R1)."""
    return np.column_stack([pin[0] + rng.normal(0, sigma, n), pin[1] + rng.normal(0, sigma, n)])


def bk_points(distance, sigma_dir_deg, sigma_dist, rng, n=SHOTS):
    """Broadie & Ko (2009) eqs. 11-12: n shots from the ball at (0, 0) aimed at (0, distance).
    Direction error alpha ~ N(0, sigma_dir_deg) degrees (positive = right of target).
    Distance travelled l = distance * (1 + sigma_dist * X), with X a standard normal.
    (B&K use a mixture of "good" and "bad" shots for X; they leave out its details, so we
    use a plain normal.)"""
    alpha = np.radians(rng.normal(0, sigma_dir_deg, n))
    length = distance * (1 + sigma_dist * rng.normal(0, 1, n))
    return np.column_stack([length * np.sin(alpha), length * np.cos(alpha)])


def landing_points(aim_x, pin_y, dir_sd, speed_sd, rng, carry_of_speed, base_speed, n=SHOTS,
                   drift_of_speed=None):
    """n random shots aimed at (aim_x, pin_y), with errors in direction and ball speed.
    Each shot flies `dist` along its starting direction and drifts `side` yards to the right
    of it (wind, curve); then that (side, dist) is rotated by the starting angle. The wind is
    taken relative to the target line for every shot (start angles are only a few degrees)."""
    aim_angle = math.atan2(aim_x, pin_y)
    angle = aim_angle + np.radians(rng.normal(0, dir_sd, n))
    speed = base_speed * (1 + rng.normal(0, speed_sd, n))
    dist = carry_of_speed(speed)
    side = 0.0 if drift_of_speed is None else drift_of_speed(speed)
    return np.column_stack([dist * np.sin(angle) + side * np.cos(angle),
                            dist * np.cos(angle) - side * np.sin(angle)])


@functools.lru_cache
def calibrate(skill, pin_y, ratio=None):
    """Direction spread (degrees) and speed spread (fraction) for landing_points, so that
      1. the median miss is SKILLS[skill] of the distance (Broadie's accuracy), and
      2. depth spread = ratio x width spread (the shape; None means DEFAULT_RATIO).

    Width spread is about pin_y * tan(dir_sd). A small change in ball speed changes the carry
    by `slope` yards per mph, so the speed spread that gives depth = ratio x width is
    ratio * width / (slope * base_speed). Then bisection finds the dir_sd whose median miss
    matches, using the same random shots every time (common random numbers)."""
    ratio = DEFAULT_RATIO if ratio is None else ratio
    carry_of_speed, base_speed = nine_iron(pin_y)
    slope = (carry_of_speed(base_speed + 0.5) - carry_of_speed(base_speed - 0.5)) / 1.0   # yd per mph

    def speed_sd_for(dir_sd):
        width = pin_y * math.tan(math.radians(dir_sd))
        return ratio * width / (slope * base_speed)

    def median_left(dir_sd):
        p = landing_points(0, pin_y, dir_sd, speed_sd_for(dir_sd), np.random.default_rng(1),
                           carry_of_speed, base_speed, n=CALIBRATION_SHOTS)
        return np.median(np.hypot(p[:, 0], p[:, 1] - pin_y)) / pin_y

    lo, hi = 0.01, 20.0
    for _ in range(30):
        mid = (lo + hi) / 2
        if median_left(mid) < SKILLS[skill]:
            lo = mid                                 # too accurate: answer is above mid
        else:
            hi = mid                                 # too wild: answer is below mid
    dir_sd = (lo + hi) / 2
    return dir_sd, speed_sd_for(dir_sd)
