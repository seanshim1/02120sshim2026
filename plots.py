"""Figures for the demo, the video and the README. Saves everything in figures/.

aim_sweep: an animation that moves the aim point across the hole. Left panel: the hole from above, with the simulated landing spots coloured by lie.
Right panel: average strokes to finish against aim point, drawn as the aim moves.
Uses the same random shots for every aim (common random numbers), so the cloud slides
instead of flickering.

bk_shot_model: a diagram of the Broadie & Ko shot model (how direction and distance
errors decide where a shot lands).

flight_paths: 3-D flight paths (side view and from above) with wind and fade/draw.

Run:  python plots.py      (from the repo root; writes everything in figures/)
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
import flight
import main
import optimize
import scoring
import shots

SHOW = 1500                      # landing spots drawn per frame (the curve uses all of them)
HOLD = 12                        # extra frames at the end, showing the best aim


def lie_colours(points, hole):
    """Colour for each landing point: "tab:blue" in the water, "tab:green" on the green,
    "khaki" in a bunker, "tab:orange" anywhere else (rough). Uses scoring.lies, so colours
    always match the scoring."""
    _, on_green, in_water, in_sand = scoring.lies(points, hole)
    return np.where(in_water, "tab:blue", np.where(on_green, "tab:green",
                    np.where(in_sand, "khaki", "tab:orange")))


def aim_sweep(name, out_path):
    """Animate the aim sweep for one skill level in shots.SKILLS and save it as a GIF."""
    aims = main.AIMS
    clouds, means = optimize.sweep(aims, name, main.HOLE)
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
            ylabel="yards from ball", title=f"{name}: {SHOW:,} of {shots.SHOTS:,} shots")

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
        dots.set_color(lie_colours(p, main.HOLE))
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


def bk_shot_model(out_path, distance=125):
    """Diagram of Broadie & Ko's shot model (eqs. 11-12), built from shots.bk_points.
    Panel 1 works one shot by hand; panels 2-4 show direction error only, distance error
    only, and both. Errors in panels 2-4 are bigger than a pro's so the shapes are visible."""
    blue, orange, aqua, ink, muted = "#2a78d6", "#eb6834", "#1baf7a", "#0b0b0b", "#8a8984"
    fig, axs = plt.subplots(1, 4, figsize=(17, 6.4))

    # 1. one shot: 8 degrees right, 10% long
    ax = axs[0]
    a_deg, frac = 8, 0.10
    length = distance * (1 + frac)
    x, y = length * np.sin(np.radians(a_deg)), length * np.cos(np.radians(a_deg))
    ax.plot([0, 0], [0, distance + 20], ls=":", color=muted, lw=1.2)
    ax.plot(0, distance, "^", color=ink, ms=9)
    ax.text(-3, distance - 8, f"target\n(0, {distance})", ha="right", va="center")
    ax.plot(0, 0, "o", color=ink, ms=7)
    ax.text(3, -4, "ball (0, 0)", va="top")
    ax.annotate("", (x, y), (0, 0), arrowprops=dict(arrowstyle="-|>", color=blue, lw=2))
    ax.plot(x, y, "o", color=blue, ms=9)
    ax.text(x + 3, y - 6, f"lands at\n({x:.1f}, {y:.1f})", va="top")
    ax.plot([x, x], [0, y], ls="--", color=orange, lw=1.5)
    ax.text(x + 3, 45, f"y = l·cos α\n= {y:.1f} yd")
    ax.plot([0, x], [y, y], ls="--", color=aqua, lw=1.5)
    ax.text(x / 2, y + 6, f"x = l·sin α\n= {x:.1f} yd", ha="center", va="bottom")
    t = np.linspace(np.pi / 2 - np.radians(a_deg), np.pi / 2, 30)
    ax.plot(25 * np.cos(t), 25 * np.sin(t), color=ink, lw=1)
    ax.text(5, 28, f"α = {a_deg}°")
    ax.text(x / 2 + 3, y / 2 - 20, f"l = {length:.1f} yd", color=blue, rotation=82)
    ax.set(xlim=(-35, 65), ylim=(-15, 175), aspect="equal", xlabel="yards left / right",
           ylabel="yards from ball", title=f"1. One shot\nα = {a_deg}° right, flew 10% long (l = {length})")

    # 2-4. many shots (same random draws in each panel)
    cases = [("2. Direction error only\nσα = 6°, σd = 0", 6, 0.0,
              "an arc: every shot flies\nexactly the distance, at\ndifferent angles"),
             ("3. Distance error only\nσα = 0, σd = 10%", 0, 0.10,
              "a line: straight at\nthe target, but\ntoo short or too long"),
             ("4. Both together (B&K)\nσα = 6°, σd = 10%", 6, 0.10, "an oval: the two\nerrors combined")]
    for ax, (title, sigma_dir, sigma_dist, note) in zip(axs[1:], cases):
        p = shots.bk_points(distance, sigma_dir, sigma_dist, np.random.default_rng(1), n=400)
        ax.add_patch(plt.Circle((0, distance), main.GREEN_RADIUS, color=aqua, alpha=0.18, lw=0))
        ax.plot([0, 0], [0, distance + 40], ls=":", color=muted, lw=1.2)
        ax.scatter(p[:, 0], p[:, 1], s=10, color=blue, alpha=0.55, lw=0)
        ax.plot(0, distance, "^", color=ink, ms=9)
        ax.text(0 if sigma_dir else 3, distance + 25, note, ha="center" if sigma_dir else "left")
        ax.set(xlim=(-40, 40), ylim=(distance - 45, distance + 40), aspect="equal",
               xlabel="yards left / right", title=title)

    fig.suptitle("How direction and distance errors decide where a shot lands "
                 "(Broadie & Ko 2009, eqs. 11–12):   x = l·sin α,   y = l·cos α,   l = d·(1 + σd·X)\n"
                 f"Panels 2–4 use bigger errors than a pro's so the shapes are easy to see. "
                 f"Green circle: {main.GREEN_RADIUS:.0f} yd radius.", fontsize=11)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)


def flight_paths(out_path, speed_mph=106.4):
    """Flight paths of a 150-yd 9-iron from above and from the side: wind on the left,
    spin-axis tilt (fade/draw) on the right. Built from flight.trajectory."""
    ink, blue, orange, aqua = "#0b0b0b", "#2a78d6", "#eb6834", "#1baf7a"
    nine = flight.clubs.loc["9 Iron"]
    columns = [("Wind (10 mph)", [("still air", {}, ink),
                                  ("crosswind, blowing right", {"wind_mph": (10, 0)}, blue),
                                  ("headwind", {"wind_mph": (0, -10)}, orange),
                                  ("tailwind", {"wind_mph": (0, 10)}, aqua)]),
               ("Spin-axis tilt", [("straight (no tilt)", {}, ink),
                                   ("fade: tilt +10°", {"tilt_deg": 10}, blue),
                                   ("draw: tilt −10°", {"tilt_deg": -10}, orange)])]
    fig, axs = plt.subplots(2, 2, figsize=(13, 7.5), sharex=True,
                            gridspec_kw={"height_ratios": [1, 1.1]})
    for col, (title, cases) in enumerate(columns):
        side, top = axs[0, col], axs[1, col]
        for label, kwargs, colour in cases:
            x, y, z = flight.trajectory(speed_mph, nine.launch_angle_deg, nine.spin_rate_rpm, **kwargs)
            side.plot(y, z, color=colour, lw=2)
            top.plot(y, x, color=colour, lw=2, label=f"{label}: lands {x[-1]:+.1f} right, {y[-1]:.1f} out")
            top.plot(y[-1], x[-1], "o", color=colour, ms=6)
        side.set(title=f"{title}: side view", ylabel="height (yards)", ylim=(0, None))
        top.set(title=f"{title}: from above", xlabel="yards down the line",
                ylabel="yards right of the line", ylim=(14, -14))      # right is below the line,
        top.axhline(0, color="#8a8984", lw=0.8, ls=":")                 # as seen walking forward
        top.legend(fontsize=8, loc="lower left")
        for ax in (side, top):
            ax.grid(color="#e4e3df", lw=0.6)
    fig.suptitle(f"3-D ball flight: a {speed_mph} mph 9-iron (150 yd in still air)", fontsize=12)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    bk_shot_model("figures/bk_shot_model.png")
    flight_paths("figures/flight_paths.png")
    print("Saved figures/flight_paths.png")
    print("Saved figures/bk_shot_model.png")
    best_aim, best_mean = aim_sweep("High amateur (97-120)", "figures/aim_sweep.gif")
    print(f"Saved figures/aim_sweep.gif (best aim {best_aim:+.0f} yd, {best_mean:.3f} strokes)")
