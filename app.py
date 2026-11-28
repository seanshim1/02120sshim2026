"""Web app (live at https://golf-aim.streamlit.app/): where to aim a 150-yd approach near water.

Pick a skill level, your usual miss shape, and an aim point. The app simulates the shots, scores them, and shows
the best aim and how much aiming at the flag costs. All the science comes from the other
modules (flight, shots, scoring, optimize, main); this file only wires them to widgets
and figures.

Run locally:  .venv/bin/streamlit run app.py      (from the repo root)
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import streamlit as st
import main
import optimize
import plots
import shots

AIMS = main.AIMS


@st.cache_data
def sweep(name, ratio):
    """optimize.sweep for one skill level and miss shape, computed once and remembered
    (Streamlit re-runs this whole file every time a widget changes)."""
    return optimize.sweep(AIMS, name, main.HOLE, ratio)


st.set_page_config(page_title="Where should a golfer aim?", layout="wide")
st.title("Where should a golfer aim?")
st.write(f"A {main.PIN[1]:.0f}-yard approach to a round green (radius {main.GREEN_RADIUS:.0f} yd) "
         f"with water everywhere more than {main.WATER_X:.0f} yd right of the pin. "
         f"Each aim is tested with {shots.SHOTS:,} simulated shots.")

left, right = st.columns(2)
name = left.selectbox("Skill level", list(shots.SKILLS), index=len(shots.SKILLS) - 1)
shape = right.selectbox("Your usual miss", list(shots.SHAPES),
                        help="Do your misses usually go left/right, or short/long? Your overall "
                             "accuracy stays the same; this only changes which way the misses go.")
clouds, means = sweep(name, shots.SHAPES[shape])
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
           "which is an assumption for amateurs. Each skill level's overall accuracy matches Broadie "
           "(2008) Table 2 (median miss from 100-150 yd); 'Don't know' assumes a round miss pattern, "
           "because no published data gives its shape at this distance.")
