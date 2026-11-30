"""Shots: random landing spots for a golfer of a given skill.

Knows nothing about scoring. Uses flight.py only to turn ball speed into carry.
The club is the one whose PGA Tour carry is closest to the distance (club_for); no driver
from the fairway. Tee shots on par 4s use Broadie & Ko's model directly (tee_points).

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

# Same, from the rough (Broadie 2008, Table 2). Tour pro = Pro1, as above.
ROUGH_SKILLS = {"Tour pro": 0.111, "Low amateur (70-83)": 0.104,
                "Mid amateur (84-97)": 0.135, "High amateur (97-120)": 0.184}

# Tee shots (Broadie 2008, Table 1): 75th-percentile drive (yd) and direction spread (deg).
DRIVE_75 = {"Tour pro": 297, "Low amateur (70-83)": 248, "Mid amateur (84-97)": 237, "High amateur (97-120)": 216}
TEE_DIR_SD = {"Tour pro": 4.0, "Low amateur (70-83)": 5.4, "Mid amateur (84-97)": 6.4, "High amateur (97-120)": 8.1}
Z75 = 0.674                                          # standard normal 75th percentile
# Share of a tour drive that is carry (the rest is roll): Trackman driver carry / tour drive.
DRIVE_CARRY_SHARE = flight.clubs.loc["Driver", "carry_yards"] / DRIVE_75["Tour pro"]

DEFAULT_RATIO = 1.0
SHAPES = {"Don't know": None, "Mostly left/right": 0.7, "About even": 1.0,
          "Mostly short/long": 2.0, "Very short/long": 3.0}

# Measured "dist/dir" ratio for 20-60 yd shots (Broadie 2008, Table 2). Not used yet: it is
# for the short game, once whole holes are simulated (Phase 3).
SHORT_GAME_RATIO = {"Tour pro": 1.5, "Low amateur (70-83)": 3.2,
                    "Mid amateur (84-97)": 3.3, "High amateur (97-120)": 3.1}


def club_for(distance):
    """The club (not the driver) whose PGA Tour carry is closest to `distance` yards."""
    clubs = flight.clubs.drop("Driver")
    return (clubs.carry_yards - distance).abs().idxmin()


@functools.lru_cache
def conditions(pin_y, tilt_deg=0.0, wind_mph=(0.0, 0.0), rho=flight.RHO):
    """The club for pin_y yards (club_for) in these conditions, tabulated against ball speed
    once, then interpolated:
    carry_of_speed (yards down the line), drift_of_speed (yards right, from wind and curve),
    and base_speed, the speed whose carry in these conditions is exactly pin_y yards (the
    golfer allows for the wind in distance, e.g. more club into a headwind)."""
    club = flight.clubs.loc[club_for(pin_y)]
    speeds = np.linspace(40, 240, 81)                # 2.5 mph steps; wide enough for wild shots and long approaches
    drifts, carries = flight.landings(speeds, club.launch_angle_deg, club.spin_rate_rpm,
                                      tilt_deg, wind_mph, rho)   # all 81 flights at once
    carry_of_speed = lambda s: np.interp(s, speeds, carries)
    drift_of_speed = lambda s: np.interp(s, speeds, drifts)
    return carry_of_speed, drift_of_speed, flight.speed_for_carry(pin_y, speeds, carries)


def nine_iron(pin_y):
    """Carry as a function of ball speed for the club for pin_y (a 9-iron at 150 yd) in still,
    standard air, and the ball speed whose carry is exactly pin_y yards."""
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


def drive_spread(skill, ratio=None):
    """Average drive (yards) and its distance spread sigma_dist (fraction). Distance spread =
    ratio x direction spread (in radians), the same shape rule as approaches. The 75th-
    percentile drive is d (1 + Z75 x sigma_dist), so d = DRIVE_75 / (1 + Z75 x sigma_dist)."""
    ratio = DEFAULT_RATIO if ratio is None else ratio
    sigma_dist = ratio * math.radians(TEE_DIR_SD[skill])
    return DRIVE_75[skill] / (1 + Z75 * sigma_dist), sigma_dist


def longest_fairway_shot(skill, ratio=None):
    """How far the golfer's longest club from the fairway goes (yards): the tour 3-wood
    carry scaled by how far they drive compared with a tour pro (an assumption)."""
    return flight.clubs.loc["3-wood", "carry_yards"] * drive_spread(skill, ratio)[0] / drive_spread("Tour pro", ratio)[0]


@functools.lru_cache
def drive_curve(skill, tilt_deg, ratio=None):
    """How far (yards right; negative = left) a drive with this spin-axis tilt curves: the
    tour driver's launch and spin (Trackman) flown by flight.py at the speed that carries
    this golfer's average carry (drive x DRIVE_CARRY_SHARE). Roll after landing is not
    curved (it would add a little more), and amateurs are assumed to launch like tour pros."""
    if tilt_deg == 0:
        return 0.0
    club = flight.clubs.loc["Driver"]
    carry = drive_spread(skill, ratio)[0] * DRIVE_CARRY_SHARE
    speeds = np.linspace(80, 200, 121)
    drifts, carries = flight.landings(speeds, club.launch_angle_deg, club.spin_rate_rpm, tilt_deg)
    return float(np.interp(carry, carries, drifts))


def tee_points(aim_x, skill, rng, n=SHOTS, ratio=None, heading=0.0, curve=0.0):
    """n drives, Broadie & Ko eqs. 11-12 (bk_points), aimed aim_x yards right of the point
    at the golfer's average drive d in direction `heading` (radians right of straight down
    the hole; doglegs aim along the bend). Direction spread from Table 1. curve: the
    golfer's steady fade (+) / draw (-) in yards at the average drive (drive_curve): the
    drives finish exactly where a straight hitter's would if aimed `curve` yards further
    right (same length and pattern, turned about the tee, so a shorter drive curves less, in
    proportion, as in flight.py). The random part of a slice is already in Table 1's spread."""
    d, sigma_dist = drive_spread(skill, ratio)
    finish_x = aim_x + curve                         # where the ball is played to finish
    p = bk_points(math.hypot(finish_x, d), TEE_DIR_SD[skill], sigma_dist, rng, n)
    turn = heading + math.atan2(finish_x, d)         # rotate from "straight up" to that point
    return np.column_stack([p[:, 0] * math.cos(turn) + p[:, 1] * math.sin(turn),
                            -p[:, 0] * math.sin(turn) + p[:, 1] * math.cos(turn)])


@functools.lru_cache
def calibrate(skill, pin_y, ratio=None, lie="fairway"):
    """Direction spread (degrees) and speed spread (fraction) for landing_points, so that
      1. the median miss is SKILLS[skill] (ROUGH_SKILLS from the rough) of the distance
         (Broadie's accuracy), and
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

    target = (ROUGH_SKILLS if lie == "rough" else SKILLS)[skill]
    lo, hi = 0.01, 20.0
    for _ in range(30):
        mid = (lo + hi) / 2
        if median_left(mid) < target:
            lo = mid                                 # too accurate: answer is above mid
        else:
            hi = mid                                 # too wild: answer is below mid
    dir_sd = (lo + hi) / 2
    return dir_sd, speed_sd_for(dir_sd)
