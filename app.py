"""Web app (live at https://golf-aim.streamlit.app/): where to aim a 150-yd approach near water.

Pick a skill level, your usual miss shape, the conditions (wind, shot curve, air) and an
aim point. The app simulates the shots, scores them, and shows the best aim and how much
aiming at the flag costs. All the science comes from the other
modules (flight, shots, scoring, optimize, main); this file only wires them to widgets
and figures.

Run locally:  .venv/bin/streamlit run app.py      (from the repo root)
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import streamlit as st
import flight
import main
import optimize
import plots
import shots

AIMS = np.arange(-30, 31, 1.0)                       # wider than main.AIMS: wind and curve move the best aim
AIRS = {"Standard (sea level, 15 °C)": flight.RHO,
        # Median daytime air density at South Park, Apr-Oct 2021-2025, from the Open-Meteo
        # data via flight.air_density (see PLAN.md, Phase 2).
        "South Park, typical day (6.5% thinner)": 1.146}


@st.cache_data
def sweep(name, ratio, cross, head, tilt, rho):
    """optimize.sweep for one combination of inputs, computed once and remembered
    (Streamlit re-runs this whole file every time a widget changes)."""
    return optimize.sweep(AIMS, name, main.HOLE, ratio, tilt_deg=tilt, wind_mph=(cross, head), rho=rho)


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
with st.expander("Conditions: wind, shot curve, air", expanded=True):
    w1, w2, w3, w4 = st.columns(4)
    cross = w1.slider("Crosswind (mph)", -15, 15, 0,
                      help="Positive blows left to right, toward the water.")
    head = w2.slider("Into / with the wind (mph)", -15, 15, 0,
                     help="Negative is a headwind, positive a tailwind. You allow for it in distance "
                          "(more club into the wind), so it changes how far shots scatter, not where you aim.")
    tilt = w3.slider("Shot curve: draw (-) / fade (+)", -15, 15, 0,
                     help="Spin-axis tilt in degrees. 10 degrees curves a 150-yd 9-iron about 10 yd.")
    rho = AIRS[w4.radio("Air", list(AIRS))]
clouds, means = sweep(name, shots.SHAPES[shape], cross, head, tilt, rho)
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

st.caption("Model notes: ball flight from flight.py (3-D: drag, spin lift, wind, air density; "
           "9-iron launch and spin). The golfer is assumed to know the wind exactly; the same wind "
           "blows at every height. "
           "Scoring uses PGA Tour strokes-to-finish tables (Broadie 2012) for every skill level, "
           "which is an assumption for amateurs. Each skill level's overall accuracy matches Broadie "
           "(2008) Table 2 (median miss from 100-150 yd); 'Don't know' assumes a round miss pattern, "
           "because no published data gives its shape at this distance.")
