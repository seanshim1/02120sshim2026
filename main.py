"""Main script: where should a golfer aim an approach shot next to water?

The test hole from the proposal. One 150-yard approach shot to a round green with
water on the right. For each skill level, simulate thousands of shots with random
errors, score each landing spot with Broadie's strokes-to-finish data, and find the
aim point that gives the lowest average score.

Ball flight lives in flight.py, random shots in shots.py, scoring in scoring.py, and the
search over aim points in optimize.py. This file runs the checks, prints the best aim
for each skill level, and saves figures/best_aim.png.

Run:  python main.py      (needs numpy, pandas, matplotlib, openpyxl)
Data: data/golf_project_data.xlsx (run from the repo root).
"""
import math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import flight
import optimize
import shots

# ---- the test hole (yards; x = left/right, y = down the line from the ball) ----
PIN = np.array([0.0, 150.0])
GREEN_RADIUS = 14.0                                  # round green around the pin
WATER_X = 18.0                                       # water everywhere right of this line
HOLE = {"pin": PIN, "green_radius": GREEN_RADIUS, "water_x": WATER_X}
AIMS = np.arange(-20, 11, 1.0)                       # aim points, yards left (-) or right (+) of the pin


def main():
    # Check 1: no air -> textbook projectile range v^2 sin(2 theta) / g
    v = 150 * flight.MPH
    print(f"No-air check: simulated {flight.carry_yards(150, 30, 0, air=False):.1f} yd, "
          f"formula {v * v * math.sin(math.radians(60)) / flight.G / flight.YD:.1f} yd")
    # Check 2: average PGA Tour drive should carry about 275 yd
    d = flight.clubs.loc["Driver"]
    print(f"Tour drive check: simulated {flight.carry_yards(d.ball_speed_mph, d.launch_angle_deg, d.spin_rate_rpm):.1f} yd, "
          f"published {d.carry_yards} yd")

    # Use a 9-iron launch and spin; tabulate carry against ball speed once, then interpolate.
    _, base_speed = shots.nine_iron(PIN[1])          # speed whose carry is exactly the pin distance
    print(f"Ball speed for a {PIN[1]:.0f}-yd carry with 9-iron launch and spin: {base_speed:.1f} mph\n")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    best = {}
    for name in shots.SKILLS:
        clouds, means = optimize.sweep(AIMS, name, HOLE)
        aim, low = optimize.best_aim(AIMS, means)
        flag = means[AIMS == 0][0]
        best[name] = aim
        print(f"{name:22s} best aim {abs(aim):4.0f} yd {'left' if aim < 0 else 'right'} of pin: "
              f"{low:.3f} strokes; aiming at the flag costs {flag - low:.3f} more")
        ax1.plot(AIMS, means, label=name)
        ax1.plot(aim, low, "ko", ms=4)

    ax1.axvline(0, color="grey", lw=0.8, ls=":")
    ax1.set_xlabel("aim point (yards from pin; negative = left, away from water)")
    ax1.set_ylabel("average strokes still needed after the shot")
    ax1.set_title("Best aim point by skill level")
    ax1.legend(fontsize=8)

    # Right panel: where a high-handicap golfer's shots land, aiming at the flag vs the best target
    name = "High amateur (97-120)"
    clouds, _ = optimize.sweep(AIMS, name, HOLE)
    for a, color, lab in [(0, "tab:red", "aim at flag"), (best[name], "tab:blue", f"aim {abs(best[name]):.0f} yd left")]:
        p = clouds[int(np.where(AIMS == a)[0][0])][:600]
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
    fig.savefig("figures/best_aim.png", dpi=130)
    print("\nSaved figure: figures/best_aim.png")


if __name__ == "__main__":
    main()
