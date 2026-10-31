"""First draft: where should a golfer aim an approach shot next to water?

Smallest version from the proposal. One 150-yard approach shot to a round green with
water on the right. For each skill level, simulate thousands of shots with random
errors, score each landing spot with Broadie's strokes-to-finish data, and find the
aim point that gives the lowest average score.

Run:  python main.py      (needs numpy, pandas, matplotlib, openpyxl)
Data: data/golf_project_data.xlsx (run from the repo root).
"""
import math
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA = "data/golf_project_data.xlsx"
MASS, DIAM, RHO, G = 0.04593, 0.04267, 1.225, 9.81   # ball (kg, m), air (kg/m^3), gravity
AREA = math.pi * DIAM**2 / 4
MPH, YD = 0.44704, 0.9144                            # mph -> m/s, yard -> m

# ---- the test hole (yards; x = left/right, y = down the line from the ball) ----
PIN = np.array([0.0, 150.0])
GREEN_RADIUS = 14.0                                  # round green around the pin
WATER_X = 18.0                                       # water everywhere right of this line
SHOTS = 4000

# Shot errors by skill. Direction spread (degrees) is Broadie (2008) Table 1 for tee
# shots, used here as a stand-in for approach shots. The speed spread is a PLACEHOLDER
# guess for this draft; the real model should derive it from the data.
SKILLS = {"Tour pro": (4.0, 0.03), "Low amateur (70-83)": (5.4, 0.045),
          "Mid amateur (84-97)": (6.4, 0.055), "High amateur (97-120)": (8.1, 0.07)}

aero = pd.read_excel(DATA, sheet_name="aero_coefficients")
aero = aero[aero.ball == "prior_art"].groupby("spin_ratio")[["lift_coefficient", "drag_coefficient"]].mean()
SR, CL, CD = aero.index.to_numpy(), aero.lift_coefficient.to_numpy(), aero.drag_coefficient.to_numpy()
clubs = pd.read_excel(DATA, sheet_name="tour_clubs_2019").set_index("club")
strokes = pd.read_excel(DATA, sheet_name="broadie_strokes")
putts = pd.read_excel(DATA, sheet_name="putting_pga")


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


def strokes_to_finish(points):
    """Average strokes to hole out from each landing point (water costs a penalty)."""
    d = np.hypot(*(points - PIN).T)                  # yards from the pin
    on_green = d <= GREEN_RADIUS
    in_water = points[:, 0] > WATER_X
    rough = np.interp(d, strokes.distance_yards, strokes.rough)
    green = np.interp(d * 3, putts.distance_feet, putts.avg_putts)
    drop = np.interp(np.hypot(WATER_X - PIN[0], points[:, 1] - PIN[1]), strokes.distance_yards, strokes.rough)
    return np.where(in_water, 1 + drop, np.where(on_green, green, rough))


def landing_points(aim_x, dir_sd, speed_sd, rng, carry_of_speed, base_speed):
    """Random shots aimed at (aim_x, pin distance): errors in direction and ball speed."""
    aim_angle = math.atan2(aim_x, PIN[1])
    angle = aim_angle + np.radians(rng.normal(0, dir_sd, SHOTS))
    dist = carry_of_speed(base_speed * (1 + rng.normal(0, speed_sd, SHOTS)))
    return np.column_stack([dist * np.sin(angle), dist * np.cos(angle)])


def main():
    # Check 1: no air -> textbook projectile range v^2 sin(2 theta) / g
    v = 150 * MPH
    print(f"No-air check: simulated {carry_yards(150, 30, 0, air=False):.1f} yd, "
          f"formula {v * v * math.sin(math.radians(60)) / G / YD:.1f} yd")
    # Check 2: average PGA Tour drive should carry about 275 yd
    d = clubs.loc["Driver"]
    print(f"Tour drive check: simulated {carry_yards(d.ball_speed_mph, d.launch_angle_deg, d.spin_rate_rpm):.1f} yd, "
          f"published {d.carry_yards} yd")

    # Use a 9-iron launch and spin; tabulate carry against ball speed once, then interpolate.
    nine = clubs.loc["9 Iron"]
    speeds = np.linspace(80, 135, 23)
    carries = np.array([carry_yards(s, nine.launch_angle_deg, nine.spin_rate_rpm) for s in speeds])
    carry_of_speed = lambda s: np.interp(s, speeds, carries)
    base_speed = np.interp(PIN[1], carries, speeds)  # speed whose carry is exactly the pin distance
    print(f"Ball speed for a {PIN[1]:.0f}-yd carry with 9-iron launch and spin: {base_speed:.1f} mph\n")

    aims = np.arange(-20, 11, 1.0)                   # aim points, yards left (-) or right (+) of the pin
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    best = {}
    for name, (dir_sd, speed_sd) in SKILLS.items():
        rng = np.random.default_rng(1)
        means = []
        for a in aims:
            rng = np.random.default_rng(1)           # same random shots for every aim: a fair comparison
            means.append(strokes_to_finish(landing_points(a, dir_sd, speed_sd, rng, carry_of_speed, base_speed)).mean())
        means = np.array(means)
        i, flag = means.argmin(), means[aims == 0][0]
        best[name] = aims[i]
        print(f"{name:22s} best aim {abs(aims[i]):4.0f} yd {'left' if aims[i] < 0 else 'right'} of pin: "
              f"{means[i]:.3f} strokes; aiming at the flag costs {flag - means[i]:.3f} more")
        ax1.plot(aims, means, label=name)
        ax1.plot(aims[i], means[i], "ko", ms=4)

    ax1.axvline(0, color="grey", lw=0.8, ls=":")
    ax1.set_xlabel("aim point (yards from pin; negative = left, away from water)")
    ax1.set_ylabel("average strokes still needed after the shot")
    ax1.set_title("Best aim point by skill level")
    ax1.legend(fontsize=8)

    # Right panel: where a high-handicap golfer's shots land, aiming at the flag vs the best target
    name = "High amateur (97-120)"
    dir_sd, speed_sd = SKILLS[name]
    for a, color, lab in [(0, "tab:red", "aim at flag"), (best[name], "tab:blue", f"aim {abs(best[name]):.0f} yd left")]:
        p = landing_points(a, dir_sd, speed_sd, np.random.default_rng(1), carry_of_speed, base_speed)[:600]
        ax2.scatter(p[:, 0], p[:, 1], s=4, alpha=0.4, color=color, label=lab)
    ax2.add_patch(plt.Circle(PIN, GREEN_RADIUS, color="green", alpha=0.25))
    ax2.axvspan(WATER_X, 60, color="tab:cyan", alpha=0.2, label="water")
    ax2.plot(*PIN, "k^")
    ax2.set_xlim(-60, 60)
    ax2.set_ylim(100, 200)
    ax2.set_aspect("equal")
    ax2.set_xlabel("yards left / right")
    ax2.set_ylabel("yards from ball")
    ax2.set_title(f"{name}: landing spots")
    ax2.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig("best_aim.png", dpi=130)
    print("\nSaved figure: best_aim.png")


if __name__ == "__main__":
    main()
