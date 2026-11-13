"""Animation of the aim sweep: move the aim point across the hole and watch the score.

Left panel: the hole from above, with the simulated landing spots coloured by lie.
Right panel: average strokes to finish against aim point, drawn as the aim moves.
Uses the same random shots for every aim (common random numbers), so the cloud slides
instead of flickering.

Run:  python plots.py      (from the repo root; writes aim_sweep.gif)
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
import flight
import main

SHOW = 1500                      # landing spots drawn per frame (the curve uses all of them)
HOLD = 12                        # extra frames at the end, showing the best aim


def lie_colours(points):
    """Colour for each landing point: "tab:blue" in the water, "tab:green" on the green,
    "tab:orange" anywhere else (rough). Use the same rules as main.strokes_to_finish."""
    d = np.hypot(points[:, 0] - main.PIN[0], points[:, 1] - main.PIN[1])   # yards from the pin
    on_green = d <= main.GREEN_RADIUS
    in_water = points[:, 0] > main.WATER_X
    return np.where(in_water, "tab:blue", np.where(on_green, "tab:green", "tab:orange"))


def aim_sweep(name, out_path):
    """Animate the aim sweep for one skill level in main.SKILLS and save it as a GIF."""
    dir_sd, speed_sd = main.SKILLS[name]
    nine = flight.clubs.loc["9 Iron"]
    speeds = np.linspace(80, 135, 23)
    carries = flight.carry_curve(nine.launch_angle_deg, nine.spin_rate_rpm, speeds)
    carry_of_speed = lambda s: np.interp(s, speeds, carries)
    base_speed = flight.speed_for_carry(main.PIN[1], speeds, carries)

    aims = np.arange(-20, 11, 1.0)
    clouds, means = [], []
    for a in aims:
        p = main.landing_points(a, dir_sd, speed_sd, np.random.default_rng(1), carry_of_speed, base_speed)
        clouds.append(p)
        means.append(main.strokes_to_finish(p).mean())
    means = np.array(means)
    best = means.argmin()
    flag = means[aims == 0][0]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 5))
    ax1.add_patch(plt.Circle(main.PIN, main.GREEN_RADIUS, color="green", alpha=0.15))
    ax1.axvspan(main.WATER_X, 70, color="tab:cyan", alpha=0.2)
    ax1.text(main.WATER_X + 3, 200, "water", va="top", color="tab:blue")
    ax1.plot(*main.PIN, "k^", ms=8)
    dots = ax1.scatter(clouds[0][:SHOW, 0], clouds[0][:SHOW, 1], s=4, alpha=0.5)
    aim_mark, = ax1.plot([], [], "kx", ms=12, mew=3)
    ax1.set(xlim=(-70, 70), ylim=(95, 205), aspect="equal", xlabel="yards left / right",
            ylabel="yards from ball", title=f"{name}: {SHOW:,} of {main.SHOTS:,} shots")

    ax2.set(xlim=(aims[0] - 1, aims[-1] + 1), ylim=(means.min() - 0.02, means.max() + 0.02),
            xlabel="aim point (yards from pin; negative = left)", ylabel="average strokes to finish",
            title="Expected strokes vs aim")
    ax2.axvline(0, color="grey", lw=0.8, ls=":")
    curve, = ax2.plot([], [], "tab:purple", lw=2)
    now, = ax2.plot([], [], "o", color="tab:purple", ms=8)
    star, = ax2.plot([], [], "k*", ms=14)
    label = ax2.text(0.03, 0.95, "", transform=ax2.transAxes, va="top")
    fig.tight_layout()

    def update(i):
        done = min(i, len(aims) - 1)                 # how much of the curve is drawn
        k = i if i < len(aims) else best             # after the sweep, jump back to the best aim
        p = clouds[k][:SHOW]
        dots.set_offsets(p)
        dots.set_color(lie_colours(p))
        aim_mark.set_data([aims[k]], [main.PIN[1]])
        curve.set_data(aims[:done + 1], means[:done + 1])
        now.set_data([aims[k]], [means[k]])
        label.set_text(f"aim {aims[k]:+.0f} yd: {means[k]:.3f} strokes")
        if i >= len(aims):
            star.set_data([aims[best]], [means[best]])
            label.set_text(f"best: aim {abs(aims[best]):.0f} yd left, {means[best]:.3f} strokes\n"
                           f"aiming at the flag costs {flag - means[best]:+.3f} more")

    FuncAnimation(fig, update, frames=len(aims) + HOLD, interval=180).save(out_path, writer=PillowWriter(fps=6))
    plt.close(fig)
    return aims[best], means[best]


if __name__ == "__main__":
    best_aim, best_mean = aim_sweep("High amateur (97-120)", "aim_sweep.gif")
    print(f"Saved aim_sweep.gif (best aim {best_aim:+.0f} yd, {best_mean:.3f} strokes)")
