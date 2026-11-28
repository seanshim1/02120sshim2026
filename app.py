"""Web app, first version: where should a golfer aim a 150-yd approach next to water?

Pick a skill level and an aim point. The app simulates the shots, scores them, and shows
the best aim and how much aiming at the flag costs. All the science comes from the other
modules (flight, scoring, main); this file only wires them to sliders and figures.

Run locally:  .venv/bin/streamlit run app.py      (from the repo root)
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import streamlit as st
import flight
import main
import plots
import scoring

AIMS = np.arange(-20, 11, 1.0)                       # same aim grid as main.py


@st.cache_data
def nine_iron_carry():
    """Carry table for a 9-iron, and the ball speed that carries exactly to the pin."""
    nine = flight.clubs.loc["9 Iron"]
    speeds = np.linspace(80, 135, 23)
    carries = flight.carry_curve(nine.launch_angle_deg, nine.spin_rate_rpm, speeds)
    return speeds, carries, flight.speed_for_carry(main.PIN[1], speeds, carries)


@st.cache_data
def sweep(name):
    """Landing points and average strokes at every aim in AIMS, for one skill level.
    Same random shots (seed 1) for every aim, so the comparison is fair."""
    speeds, carries, base_speed = nine_iron_carry()
    carry_of_speed = lambda s: np.interp(s, speeds, carries)
    dir_sd, speed_sd = main.SKILLS[name]
    clouds = [main.landing_points(a, dir_sd, speed_sd, np.random.default_rng(1), carry_of_speed, base_speed)
              for a in AIMS]
    means = np.array([scoring.strokes_to_finish(p, main.HOLE).mean() for p in clouds])
    return clouds, means


st.set_page_config(page_title="Where should a golfer aim?", layout="wide")
st.title("Where should a golfer aim?")
st.write(f"A {main.PIN[1]:.0f}-yard approach to a round green (radius {main.GREEN_RADIUS:.0f} yd) "
         f"with water everywhere more than {main.WATER_X:.0f} yd right of the pin. "
         f"Each aim is tested with {main.SHOTS:,} simulated shots.")

name = st.selectbox("Skill level", list(main.SKILLS), index=len(main.SKILLS) - 1)
clouds, means = sweep(name)
best = means.argmin()
flag = means[AIMS == 0][0]
aim = st.slider("Your aim (yards from the pin; negative = left, away from the water)",
                int(AIMS[0]), int(AIMS[-1]), 0)
k = int(np.where(AIMS == aim)[0][0])

c1, c2, c3 = st.columns(3)
c1.metric("Best aim", f"{abs(AIMS[best]):.0f} yd {'left' if AIMS[best] < 0 else 'right'}")
c2.metric("Strokes at your aim", f"{means[k]:.3f}", f"{means[k] - means[best]:+.3f} vs best", delta_color="inverse")
c3.metric("Cost of aiming at the flag", f"{flag - means[best]:.3f} strokes")

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 5))
p = clouds[k][:plots.SHOW]
ax1.add_patch(plt.Circle(main.PIN, main.GREEN_RADIUS, color="green", alpha=0.15))
ax1.axvspan(main.WATER_X, 70, color="tab:cyan", alpha=0.2)
ax1.scatter(p[:, 0], p[:, 1], s=4, alpha=0.5, c=plots.lie_colours(p, main.HOLE))
ax1.plot(*main.PIN, "k^", ms=8)
ax1.plot(aim, main.PIN[1], "kx", ms=12, mew=3)
ax1.set(xlim=(-70, 70), ylim=(95, 205), aspect="equal", xlabel="yards left / right",
        ylabel="yards from ball", title=f"Where the shots land ({plots.SHOW:,} shown)")
ax2.plot(AIMS, means, "tab:purple", lw=2)
ax2.plot(AIMS[best], means[best], "k*", ms=14, label="best aim")
ax2.plot(aim, means[k], "o", color="tab:purple", ms=8, label="your aim")
ax2.axvline(0, color="grey", lw=0.8, ls=":")
ax2.set(xlabel="aim point (yards from pin; negative = left)", ylabel="average strokes to finish",
        title="Expected strokes vs aim")
ax2.legend()
fig.tight_layout()
st.pyplot(fig)

st.caption("Model notes: ball flight from flight.py (drag and backspin lift, 9-iron launch and spin). "
           "Scoring uses PGA Tour strokes-to-finish tables (Broadie 2012) for every skill level, "
           "which is an assumption for amateurs. The speed spread for each skill level is still a "
           "placeholder, not yet calibrated to Broadie (2008).")
