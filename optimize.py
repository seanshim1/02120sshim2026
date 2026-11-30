"""Optimize: try every aim point and find the one with the lowest average strokes.

Uses the same random shots (one seed) for every aim: common random numbers. Then the
differences between aims come from the aim, not from luck, and the curve is smooth.

Par 4s use Broadie & Ko's greedy one-shot lookahead: every tee-shot landing spot is worth
the expected strokes of the approach from there (approach_values, aimed at the flag), and
tee_sweep picks the tee aim with the lowest average.
"""
import functools
import statistics
import numpy as np
import flight
import scoring
import shots


def sweep(aims, skill, hole, ratio=None, seed=1, tilt_deg=0.0, wind_mph=(0.0, 0.0), rho=flight.RHO,
          bunker_skill=None):
    """Landing points and average strokes to finish at each aim in `aims` (yards left/right
    of the pin), for one skill level in shots.SKILLS on `hole`. `ratio` is the miss shape
    (depth / width); None uses shots.DEFAULT_RATIO. tilt_deg, wind_mph and rho are the shot
    curve and the weather (see flight.trajectory); the skill calibration stays in still air.
    Scoring uses this skill level's own short game and putting (scoring.short_game);
    bunker_skill is whose bunker play to use (None = the same skill level)."""
    pin_y = hole["pin"][1]
    dir_sd, speed_sd = shots.calibrate(skill, pin_y, ratio)
    carry_of_speed, drift_of_speed, base_speed = shots.conditions(pin_y, tilt_deg, tuple(wind_mph), rho)
    clouds = [shots.landing_points(a, pin_y, dir_sd, speed_sd, np.random.default_rng(seed),
                                   carry_of_speed, base_speed, drift_of_speed=drift_of_speed)
              for a in aims]
    means = np.array([scoring.strokes_to_finish(p, hole, skill, bunker_skill).mean() for p in clouds])
    return clouds, means


def best_aim(aims, means):
    """The aim with the lowest average strokes, and that average."""
    i = means.argmin()
    return aims[i], means[i]


APPROACH_DISTANCES = np.arange(50, 301, 10.0)        # yards from the pin
CHIP_LIMIT = 50                                      # closer than this, the app treats the next shot as a chip
# Each dataset where it was measured: chip accuracy (Broadie 20-60 yd) up to CHIP_DATA_END,
# approach accuracy (100-150 yd) from APPROACH_DATA_START, a straight-line blend in between.
CHIP_DATA_END, APPROACH_DATA_START = 60, 100
LONG_DISTANCES = np.arange(0, 651.0)                 # yards: par 5s start up to ~600 yd out
TROUBLE = 40                                         # yards from the centreline: beyond this, untraced trees,
                                                     # other holes, out of bounds: scored like the trees
LAYUP_FAIRWAY = 0.5                                  # chance a lay-up finishes in the fairway (assumption;
                                                     # simulated drives hit the fairway 41-55%)


@functools.lru_cache
def approach_values(skill, green_radius, ratio=None):
    """Expected strokes to hole out from the fairway and from the rough at every distance
    in scoring.DISTANCES, for one skill level and a round green of this radius.
    Approaches: simulate the shot (aimed at the flag; club chosen by distance; accuracy from
    the fairway or the rough, shots.calibrate) and score it with the golfer's own short game;
    1 + that average. Close in: the chip tables (Broadie's 20-60 yd accuracy from the fairway
    or the rough). Blended between 60 and 100 yd (CHIP_DATA_END, APPROACH_DATA_START)."""
    rough_chip, _, fairway_chip = scoring.short_game(skill, green_radius)
    reach = shots.longest_fairway_shot(skill, ratio)
    values = {}
    for lie in ("fairway", "rough"):
        sims = []
        for d in APPROACH_DISTANCES[APPROACH_DISTANCES <= reach + 10]:
            hole = {"pin": np.array([0.0, d]), "green_radius": green_radius, "water_x": np.inf}
            dir_sd, speed_sd = shots.calibrate(skill, d, ratio, lie)
            carry_of_speed, base_speed = shots.nine_iron(d)
            p = shots.landing_points(0, d, dir_sd, speed_sd, np.random.default_rng(1), carry_of_speed, base_speed)
            sims.append(1 + scoring.strokes_to_finish(p, hole, skill).mean())
        near = APPROACH_DISTANCES[:len(sims)]
        chip = np.interp(LONG_DISTANCES, scoring.DISTANCES, fairway_chip if lie == "fairway" else rough_chip)
        w = np.clip((LONG_DISTANCES - CHIP_DATA_END) / (APPROACH_DATA_START - CHIP_DATA_END), 0, 1)
        values[lie] = (1 - w) * chip + w * np.interp(LONG_DISTANCES, near, sims)
    # Beyond reach: lay up. The longest club goes reach x (1 + sigma X) at a direction error
    # alpha (the golfer's tee-shot spreads), aimed at the green; from where it stops, play on
    # (fairway or rough, LAYUP_FAIRWAY). Worked outward one yard at a time: what is left is
    # always closer than where we started. Averages over evenly spaced normal quantiles.
    _, sigma = shots.drive_spread(skill, ratio)
    z = np.array([statistics.NormalDist().inv_cdf((i + 0.5) / 40) for i in range(40)])
    length = (reach * (1 + sigma * z))[:, None]
    alpha = np.radians(shots.TEE_DIR_SD[skill] * z)[None, :]
    # From the rough the lay-up costs the same extra as an approach from the rough at reach.
    last = np.nonzero(LONG_DISTANCES <= reach)[0][-1]
    rough_extra = values["rough"][last] - values["fairway"][last]
    for i in np.nonzero(LONG_DISTANCES > reach)[0]:
        left = np.hypot(LONG_DISTANCES[i] - length * np.cos(alpha), length * np.sin(alpha))
        mix = LAYUP_FAIRWAY * values["fairway"] + (1 - LAYUP_FAIRWAY) * values["rough"]
        values["fairway"][i] = 1 + np.interp(left, LONG_DISTANCES, mix).mean()
        values["rough"][i] = values["fairway"][i] + rough_extra
    return values["fairway"], values["rough"]


def in_trouble(points, hole):
    """True for points more than TROUBLE yards from the hole's centreline."""
    if "centreline" not in hole:
        return np.zeros(len(points), dtype=bool)
    line = hole["centreline"]
    best = np.full(len(points), np.inf)
    for a, b in zip(line[:-1], line[1:]):
        t = np.clip(((points - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
        best = np.minimum(best, np.linalg.norm(points - (a + t[:, None] * (b - a)), axis=1))
    return best > TROUBLE


def tee_shot_values(points, hole, skill, ratio=None, bunker_skill=None):
    """Expected strokes to hole out from each tee-shot landing spot on a par 4: the approach
    values for fairway or rough; in the trees (or in trouble, more than TROUBLE yards from
    the centreline, where nothing was traced), punch out (1 stroke) and play from the fairway
    a third of the way closer (fits Broadie's PGA recovery column within ~0.08); on the green,
    putts; in a bunker, the short-game sand table."""
    d, on_green, _, in_sand = scoring.lies(points, hole)
    fairway, rough = approach_values(skill, hole["green_radius"], ratio)
    in_fairway = scoring.inside(points, [hole["fairway"]])
    in_trees = (scoring.inside(points, hole["trees"]) | in_trouble(points, hole)) & ~on_green
    grid = LONG_DISTANCES
    value = np.where(in_fairway, np.interp(d, grid, fairway), np.interp(d, grid, rough))
    value = np.where(in_trees, 1 + np.interp(d * 2 / 3, grid, fairway), value)
    _, sand, _ = scoring.short_game(skill, hole["green_radius"], bunker_skill)
    value = np.where(in_sand, np.interp(d, scoring.DISTANCES, sand), value)
    return np.where(on_green, scoring.avg_putts(d * scoring.FEET_PER_YARD, skill), value)


def tee_heading(hole, skill, ratio=None):
    """Direction (radians right of straight down the hole) from the tee to the point on the
    centreline at the golfer's average drive distance (or the pin if that is closer). On a
    straight hole this is 0; on a dogleg the drive is aimed along the bend."""
    d, _ = shots.drive_spread(skill, ratio)
    line = hole.get("centreline")
    if line is None:
        return 0.0
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    s = np.arange(0, seg.sum(), 1.0)
    cum = np.r_[0, np.cumsum(seg)]
    pts = np.column_stack([np.interp(s, cum, line[:, 0]), np.interp(s, cum, line[:, 1])])
    beyond = np.nonzero(np.hypot(pts[:, 0], pts[:, 1]) >= d)[0]
    x, y = pts[beyond[0]] if len(beyond) else hole["pin"]
    return float(np.arctan2(x, y))


def tee_target(aim, skill, hole, ratio=None):
    """Where a tee aim points: aim yards right of the centreline point at the average drive."""
    d, _ = shots.drive_spread(skill, ratio)
    turn = tee_heading(hole, skill, ratio) + np.arctan2(aim, d)
    return np.hypot(aim, d) * np.array([np.sin(turn), np.cos(turn)])


def tee_sweep(aims, skill, hole, ratio=None, seed=1, bunker_skill=None, tilt_deg=0.0):
    """Tee-shot landing spots and expected strokes for the WHOLE hole (1 for the tee shot +
    the value of where it lands) at each tee aim (yards left/right of the centreline point
    at the golfer's average drive). tilt_deg: the golfer's steady fade (+) / draw (-)."""
    heading = tee_heading(hole, skill, ratio)
    curve = shots.drive_curve(skill, tilt_deg, ratio)
    clouds = [shots.tee_points(a, skill, np.random.default_rng(seed), ratio=ratio, heading=heading, curve=curve)
              for a in aims]
    means = np.array([1 + tee_shot_values(p, hole, skill, ratio, bunker_skill).mean() for p in clouds])
    return clouds, means


def approach_curve(distance, tilt_deg):
    """Yards right (negative = left) that a shot of `distance` yards curves with this spin-axis
    tilt, at its average ball speed: the drift_of_speed that approach_sweep uses, scaled the
    same way (d / d_table). Used to show where a curved next shot finishes on average."""
    if tilt_deg == 0:
        return 0.0
    d_table = round(distance)
    _, drift_of_speed, base_speed = shots.conditions(d_table, tilt_deg)
    return float(drift_of_speed(base_speed)) * distance / d_table


def ball_lie(ball, hole):
    """Lie of a ball at (x, y) on a par 4: "green", "sand", "trees", "fairway" or "rough"."""
    p = np.array([ball], dtype=float)
    _, on_green, _, in_sand = scoring.lies(p, hole)
    if on_green[0]:
        return "green"
    if in_sand[0]:
        return "sand"
    if scoring.inside(p, hole.get("trees", []))[0]:
        return "trees"
    return "fairway" if scoring.inside(p, [hole["fairway"]])[0] else "rough"


def approach_sweep(ball, aims, skill, hole, lie="fairway", ratio=None, seed=1, bunker_skill=None, tilt_deg=0.0):
    """The next shot from a ball anywhere on the hole: landing spots (hole coordinates) and
    expected strokes to hole out (1 for this shot + the value of where it lands) for each aim
    in `aims` (yards right (+) / left (-) of the pin, across the line from the ball to the pin).

    The shot model works with the ball at (0, 0) and the pin straight ahead at (0, d); each
    landing spot (side, along) is then turned into hole coordinates with the unit vectors of
    that line:  point = ball + side * right + along * forward.
    tilt_deg: the golfer's steady fade (+) / draw (-), as in sweep: each shot curves right of
    its start line by the flight.py drift for its ball speed (shots.conditions)."""
    ball = np.asarray(ball, dtype=float)
    to_pin = hole["pin"] - ball
    d = float(np.hypot(*to_pin))
    forward = to_pin / d
    right = np.array([forward[1], -forward[0]])      # forward turned 90 degrees clockwise
    d_table = round(d)                               # calibrate/conditions are cached per whole yard
    dir_sd, speed_sd = shots.calibrate(skill, d_table, ratio, lie)
    carry_of_speed, drift_of_speed, base_speed = shots.conditions(d_table, tilt_deg)
    clouds, means = [], []
    for a in aims:
        local = shots.landing_points(a, d_table, dir_sd, speed_sd, np.random.default_rng(seed),
                                     carry_of_speed, base_speed, drift_of_speed=drift_of_speed) * (d / d_table)
        p = ball + local[:, :1] * right + local[:, 1:] * forward
        clouds.append(p)
        means.append(1 + scoring.strokes_to_finish(p, hole, skill, bunker_skill).mean())
    return clouds, np.array(means)
