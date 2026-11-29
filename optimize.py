"""Optimize: try every aim point and find the one with the lowest average strokes.

Uses the same random shots (one seed) for every aim: common random numbers. Then the
differences between aims come from the aim, not from luck, and the curve is smooth.

Par 4s use Broadie & Ko's greedy one-shot lookahead: every tee-shot landing spot is worth
the expected strokes of the approach from there (approach_values, aimed at the flag), and
tee_sweep picks the tee aim with the lowest average.
"""
import functools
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
CHIP_LIMIT = 50                                      # closer than this, a "approach" is a chip (scoring.short_game)


@functools.lru_cache
def approach_values(skill, green_radius, ratio=None):
    """Expected strokes to hole out from the fairway and from the rough at every distance
    in scoring.DISTANCES, for one skill level and a round green of this radius.
    From CHIP_LIMIT yd out: simulate the approach (aimed at the flag; club chosen by
    distance; accuracy from the fairway or the rough, shots.calibrate) and score it with
    the golfer's own short game; 1 + that average. Closer in: the chip table (fairway is
    treated like rough there)."""
    rough_chip, _ = scoring.short_game(skill, green_radius)
    values = {}
    for lie in ("fairway", "rough"):
        sims = []
        for d in APPROACH_DISTANCES:
            hole = {"pin": np.array([0.0, d]), "green_radius": green_radius, "water_x": np.inf}
            dir_sd, speed_sd = shots.calibrate(skill, d, ratio, lie)
            carry_of_speed, base_speed = shots.nine_iron(d)
            p = shots.landing_points(0, d, dir_sd, speed_sd, np.random.default_rng(1), carry_of_speed, base_speed)
            sims.append(1 + scoring.strokes_to_finish(p, hole, skill).mean())
        far = np.interp(scoring.DISTANCES, APPROACH_DISTANCES, sims)
        values[lie] = np.where(scoring.DISTANCES < CHIP_LIMIT, rough_chip, far)
    return values["fairway"], values["rough"]


def tee_shot_values(points, hole, skill, ratio=None, bunker_skill=None):
    """Expected strokes to hole out from each tee-shot landing spot on a par 4: the approach
    values for fairway or rough; in the trees, punch out (1 stroke) and play from the fairway
    a third of the way closer (fits Broadie's PGA recovery column within ~0.08); on the green,
    putts; in a bunker, the short-game sand table."""
    d, on_green, _, in_sand = scoring.lies(points, hole)
    fairway, rough = approach_values(skill, hole["green_radius"], ratio)
    in_fairway = scoring.inside(points, [hole["fairway"]])
    in_trees = scoring.inside(points, hole["trees"]) & ~on_green
    grid = scoring.DISTANCES
    value = np.where(in_fairway, np.interp(d, grid, fairway), np.interp(d, grid, rough))
    value = np.where(in_trees, 1 + np.interp(d * 2 / 3, grid, fairway), value)
    _, sand = scoring.short_game(skill, hole["green_radius"], bunker_skill)
    value = np.where(in_sand, np.interp(d, grid, sand), value)
    return np.where(on_green, scoring.avg_putts(d * scoring.FEET_PER_YARD, skill), value)


def tee_sweep(aims, skill, hole, ratio=None, seed=1, bunker_skill=None):
    """Tee-shot landing spots and expected strokes for the WHOLE hole (1 for the tee shot +
    the value of where it lands) at each tee aim (yards left/right of the centreline, at
    the golfer's average drive)."""
    clouds = [shots.tee_points(a, skill, np.random.default_rng(seed), ratio=ratio) for a in aims]
    means = np.array([1 + tee_shot_values(p, hole, skill, ratio, bunker_skill).mean() for p in clouds])
    return clouds, means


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


def approach_sweep(ball, aims, skill, hole, lie="fairway", ratio=None, seed=1, bunker_skill=None):
    """The next shot from a ball anywhere on the hole: landing spots (hole coordinates) and
    expected strokes to hole out (1 for this shot + the value of where it lands) for each aim
    in `aims` (yards right (+) / left (-) of the pin, across the line from the ball to the pin).

    The shot model works with the ball at (0, 0) and the pin straight ahead at (0, d); each
    landing spot (side, along) is then turned into hole coordinates with the unit vectors of
    that line:  point = ball + side * right + along * forward."""
    ball = np.asarray(ball, dtype=float)
    to_pin = hole["pin"] - ball
    d = float(np.hypot(*to_pin))
    forward = to_pin / d
    right = np.array([forward[1], -forward[0]])      # forward turned 90 degrees clockwise
    d_table = round(d)                               # calibrate/conditions are cached per whole yard
    dir_sd, speed_sd = shots.calibrate(skill, d_table, ratio, lie)
    carry_of_speed, base_speed = shots.nine_iron(d_table)
    clouds, means = [], []
    for a in aims:
        local = shots.landing_points(a, d_table, dir_sd, speed_sd, np.random.default_rng(seed),
                                     carry_of_speed, base_speed) * (d / d_table)
        p = ball + local[:, :1] * right + local[:, 1:] * forward
        clouds.append(p)
        means.append(1 + scoring.strokes_to_finish(p, hole, skill, bunker_skill).mean())
    return clouds, np.array(means)
