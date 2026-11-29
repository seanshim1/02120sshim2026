"""Optimize: try every aim point and find the one with the lowest average strokes.

Uses the same random shots (one seed) for every aim: common random numbers. Then the
differences between aims come from the aim, not from luck, and the curve is smooth.
"""
import numpy as np
import flight
import scoring
import shots


def sweep(aims, skill, hole, ratio=None, seed=1, tilt_deg=0.0, wind_mph=(0.0, 0.0), rho=flight.RHO,
          sand_save=scoring.PRO_SAND_SAVE):
    """Landing points and average strokes to finish at each aim in `aims` (yards left/right
    of the pin), for one skill level in shots.SKILLS on `hole`. `ratio` is the miss shape
    (depth / width); None uses shots.DEFAULT_RATIO. tilt_deg, wind_mph and rho are the shot
    curve and the weather (see flight.trajectory); the skill calibration stays in still air.
    sand_save is the golfer's bunker skill (see scoring.SAND_SAVE)."""
    pin_y = hole["pin"][1]
    dir_sd, speed_sd = shots.calibrate(skill, pin_y, ratio)
    carry_of_speed, drift_of_speed, base_speed = shots.conditions(pin_y, tilt_deg, tuple(wind_mph), rho)
    clouds = [shots.landing_points(a, pin_y, dir_sd, speed_sd, np.random.default_rng(seed),
                                   carry_of_speed, base_speed, drift_of_speed=drift_of_speed)
              for a in aims]
    means = np.array([scoring.strokes_to_finish(p, hole, sand_save).mean() for p in clouds])
    return clouds, means


def best_aim(aims, means):
    """The aim with the lowest average strokes, and that average."""
    i = means.argmin()
    return aims[i], means[i]
