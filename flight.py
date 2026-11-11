"""Ball flight physics: how far does a shot carry?

2-D flight (down the line and up) with gravity, drag and backspin lift.
Drag and lift coefficients come from US Patent 6,729,976, looked up by spin ratio.
Knows nothing about holes or scoring.

Data: data/golf_project_data.xlsx (run from the repo root).
"""
import math
import numpy as np
import pandas as pd

DATA = "data/golf_project_data.xlsx"
MASS, DIAM, RHO, G = 0.04593, 0.04267, 1.225, 9.81   # ball (kg, m), air (kg/m^3), gravity
AREA = math.pi * DIAM**2 / 4
MPH, YD = 0.44704, 0.9144                            # mph -> m/s, yard -> m

aero = pd.read_excel(DATA, sheet_name="aero_coefficients")
aero = aero[aero.ball == "prior_art"].groupby("spin_ratio")[["lift_coefficient", "drag_coefficient"]].mean()
SR, CL, CD = aero.index.to_numpy(), aero.lift_coefficient.to_numpy(), aero.drag_coefficient.to_numpy()
clubs = pd.read_excel(DATA, sheet_name="tour_clubs_2019").set_index("club")


def carry_yards(speed_mph, launch_deg, rpm, air=True, dt=0.002):
    """Step the ball through the air (gravity, drag, backspin lift); return carry in yards."""
    v = speed_mph * MPH
    vx, vy = v * math.cos(math.radians(launch_deg)), v * math.sin(math.radians(launch_deg))
    x = y = 0.0
    w = rpm * 2 * math.pi / 60
    while y >= 0:
        s = math.hypot(vx, vy)
        ax, ay = 0.0, -G
        if air:
            sr = w * DIAM / 2 / s
            cl, cd = np.interp(sr, SR, CL), np.interp(sr, SR, CD)
            q = 0.5 * RHO * AREA * s * s / MASS
            ax += -q * (cd * vx + cl * vy) / s
            ay += q * (cl * vx - cd * vy) / s
        vx, vy = vx + ax * dt, vy + ay * dt
        x, y = x + vx * dt, y + vy * dt
        w *= 1 - 0.04 * dt                           # spin decays about 4% per second
    return x / YD


def carry_curve(launch_deg, rpm, speeds):
    """Carry (yards) at each ball speed in `speeds`, for one launch angle and spin."""
    return np.array([carry_yards(s, launch_deg, rpm) for s in speeds])


def speed_for_carry(target_yards, speeds, carries):
    """Ball speed whose carry is target_yards. Needs carries to increase with speed."""
    return np.interp(target_yards, carries, speeds)
