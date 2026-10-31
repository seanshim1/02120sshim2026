"""Trial run of the ball-flight layer.

Simulates a golf shot under gravity, drag, and spin lift, using the measured
lift and drag coefficients in data/golf_project_data.xlsx (sheet aero_coefficients,
prior-art ball from US Patent 6,729,976), and compares the carry distance with
the Trackman PGA Tour averages (sheet tour_clubs_2019).

Run:  python flight_check.py
Needs: pandas, numpy, openpyxl
"""

import math

import numpy as np
import pandas as pd

DATA_FILE = "data/golf_project_data.xlsx"

BALL_MASS = 0.04593       # kg
BALL_DIAMETER = 0.04267   # m
AIR_DENSITY = 1.225       # kg/m^3, sea level, 15 C
GRAVITY = 9.81            # m/s^2
SPIN_DECAY = 0.04         # fraction of spin lost per second
TIME_STEP = 0.001         # s

AREA = math.pi * BALL_DIAMETER**2 / 4
MPH_TO_MPS = 0.44704
YARDS_PER_METER = 1 / 0.9144


def load_coefficients():
    """Return spin ratio, lift, and drag arrays, averaged over ball orientation."""
    aero = pd.read_excel(DATA_FILE, sheet_name="aero_coefficients")
    ball = aero[aero["ball"] == "prior_art"]
    table = ball.groupby("spin_ratio")[["lift_coefficient", "drag_coefficient"]].mean()
    return table.index.to_numpy(), table["lift_coefficient"].to_numpy(), table["drag_coefficient"].to_numpy()


def carry_yards(ball_speed_mph, launch_deg, spin_rpm, coefficients, air=True):
    """Step the ball forward in time until it lands; return the carry in yards."""
    spin_ratios, lifts, drags = coefficients
    speed = ball_speed_mph * MPH_TO_MPS
    angle = math.radians(launch_deg)
    vx, vy = speed * math.cos(angle), speed * math.sin(angle)
    x, y = 0.0, 0.0
    spin = spin_rpm * 2 * math.pi / 60  # rad/s

    while y >= 0:
        v = math.hypot(vx, vy)
        ax, ay = 0.0, -GRAVITY
        if air:
            spin_ratio = spin * (BALL_DIAMETER / 2) / v
            lift = np.interp(spin_ratio, spin_ratios, lifts)
            drag = np.interp(spin_ratio, spin_ratios, drags)
            q = 0.5 * AIR_DENSITY * AREA * v * v / BALL_MASS
            # drag acts against the velocity, lift at a right angle to it
            ax += -q * drag * vx / v - q * lift * vy / v
            ay += -q * drag * vy / v + q * lift * vx / v
        vx += ax * TIME_STEP
        vy += ay * TIME_STEP
        x += vx * TIME_STEP
        y += vy * TIME_STEP
        spin *= 1 - SPIN_DECAY * TIME_STEP
    return x * YARDS_PER_METER


def main():
    coefficients = load_coefficients()

    # Check 1: with no air, the range must match v^2 sin(2 theta) / g.
    speed_mph, launch = 150.0, 30.0
    v = speed_mph * MPH_TO_MPS
    formula = v * v * math.sin(2 * math.radians(launch)) / GRAVITY * YARDS_PER_METER
    simulated = carry_yards(speed_mph, launch, 0, coefficients, air=False)
    print(f"No air, {speed_mph:.0f} mph at {launch:.0f} deg: formula {formula:.1f} yd, simulated {simulated:.1f} yd")

    # Check 2: with air, compare against the Trackman tour averages.
    clubs = pd.read_excel(DATA_FILE, sheet_name="tour_clubs_2019")
    print(f"\n{'club':14s} {'published':>9s} {'simulated':>9s} {'diff':>6s}")
    for _, c in clubs.iterrows():
        sim = carry_yards(c["ball_speed_mph"], c["launch_angle_deg"], c["spin_rate_rpm"], coefficients)
        print(f"{c['club']:14s} {c['carry_yards']:9.0f} {sim:9.1f} {sim - c['carry_yards']:+6.1f}")


if __name__ == "__main__":
    main()
