"""Web app (live at https://golf-aim.streamlit.app/): where should a golfer aim?

Pick a hole (the 150-yd test hole with water, or a South Park par 3 traced from the aerial
photo), a skill level, your usual miss shape, how good you are out of bunkers, the
conditions (wind, shot curve, air) and an aim point. The app simulates the shots, scores them, and shows the best aim and how much
aiming at the flag costs. All the science comes from the other
modules (flight, shots, scoring, optimize, course, main); this file only wires them to widgets
and figures.

Run locally:  .venv/bin/streamlit run app.py      (from the repo root)
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import streamlit as st
import course
import flight
import main
import optimize
import plots
import scoring
import shots

AIMS = np.arange(-30, 31, 1.0)                       # wider than main.AIMS: wind and curve move the best aim
AIRS = {"Standard (sea level, 15 °C)": flight.RHO,
        # Median daytime air density at South Park, Apr-Oct 2021-2025, from the Open-Meteo
        # data via flight.air_density (see PLAN.md, Phase 2).
        "South Park, typical day (6.5% thinner)": 1.146}
HOLES = {"Test hole: 150-yd approach, water on the right": main.HOLE,
         "South Park hole 6: par 3, bunkers around the green": course.load(6),
         "South Park hole 8: par 3, one bunker front-left": course.load(8),
         "South Park hole 13: par 3, 233 yd, no bunkers": course.load(13),
         "South Park hole 15: par 3, no bunkers": course.load(15),
         "South Park hole 18: par 4, 357 yd, trees both sides": course.load(18)}
LIE_COLOURS = {"fairway": "yellowgreen", "rough": "tab:orange", "trees": "darkgreen", "sand": "khaki", "green": "tab:green"}
# Whose bunker play to simulate; the sand save rates are Broadie (2008)'s for those groups.
# None = the same as the skill level.
BUNKER_PLAY = {"Don't know (typical for my skill level)": None,
               "Tour level (up and down 1 in 2)": "Tour pro",
               "Good (up and down 1 in 4)": "Low amateur (70-83)",
               "Average (up and down 1 in 6)": "Mid amateur (84-97)",
               "Poor (rarely up and down)": "High amateur (97-120)"}


@st.cache_data
def sweep(hole_name, name, ratio, cross, head, tilt, rho, bunker_skill):
    """optimize.sweep for one combination of inputs, computed once and remembered
    (Streamlit re-runs this whole file every time a widget changes)."""
    return optimize.sweep(AIMS, name, HOLES[hole_name], ratio, tilt_deg=tilt, wind_mph=(cross, head),
                          rho=rho, bunker_skill=bunker_skill)


@st.cache_data
def tee_sweep(hole_name, name, ratio, bunker_skill):
    """optimize.tee_sweep (par 4: tee aims, whole-hole strokes), remembered like sweep."""
    return optimize.tee_sweep(AIMS, name, HOLES[hole_name], ratio, bunker_skill=bunker_skill)


def tee_lie_colours(points, hole):
    """Colour for each tee-shot landing spot (same lie rules as optimize.tee_shot_values)."""
    _, on_green, _, in_sand = scoring.lies(points, hole)
    lie = np.where(scoring.inside(points, [hole["fairway"]]), "fairway", "rough")
    lie = np.where(scoring.inside(points, hole["trees"]) & ~on_green, "trees", lie)
    lie = np.where(in_sand, "sand", np.where(on_green, "green", lie))
    return [LIE_COLOURS[x] for x in lie]


st.set_page_config(page_title="Where should a golfer aim?", layout="wide")
st.title("Where should a golfer aim?")
hole_name = st.selectbox("Hole", list(HOLES))
hole = HOLES[hole_name]
pin = hole["pin"]
if np.isfinite(hole["water_x"]):
    st.write(f"A {pin[1]:.0f}-yard approach to a round green (radius {hole['green_radius']:.0f} yd) "
             f"with water everywhere more than {hole['water_x']:.0f} yd right of the pin. "
             f"Each aim is tested with {shots.SHOTS:,} simulated shots.")
elif hole.get("par", 3) > 3:
    st.write(f"Par {hole['par']}, {pin[1]:.0f} yd. You choose where to aim the TEE SHOT (left/right of "
             f"the centreline, at your average drive); every approach is then aimed at the flag "
             f"(Broadie & Ko's one-shot lookahead). Green, bunker and {len(hole['trees'])} tree clusters "
             f"traced from the USDA NAIP aerial photo. Each aim is tested with {shots.SHOTS:,} drives.")
else:
    st.write(f"{pin[1]:.0f} yd from the white tee to the middle of the green (radius "
             f"{hole['green_radius']:.1f} yd), with {len(hole['bunkers'])} bunker(s), traced from the "
             f"USDA NAIP aerial photo. Each aim is tested with {shots.SHOTS:,} simulated shots.")

left, mid, right = st.columns(3)
name = left.selectbox("Skill level", list(shots.SKILLS), index=len(shots.SKILLS) - 1)
shape = mid.selectbox("Your usual miss", list(shots.SHAPES),
                      help="Do your misses usually go left/right, or short/long? Your overall "
                           "accuracy stays the same; this only changes which way the misses go.")
bunker = right.selectbox("How are you out of bunkers?", list(BUNKER_PLAY),
                         help="How often you get up and down (out and in with one putt) from a "
                              "greenside bunker. Tour pros: about half the time.")
bunker_skill = BUNKER_PLAY[bunker]
par4 = hole.get("par", 3) > 3
with st.expander("Conditions: wind, shot curve, air (par 3s and the test hole only)", expanded=not par4):
    w1, w2, w3, w4 = st.columns(4)
    cross = w1.slider("Crosswind (mph)", -15, 15, 0,
                      help="Positive blows left to right, toward the water.")
    head = w2.slider("Into / with the wind (mph)", -15, 15, 0,
                     help="Negative is a headwind, positive a tailwind. You allow for it in distance "
                          "(more club into the wind), so it changes how far shots scatter, not where you aim.")
    tilt = w3.slider("Shot curve: draw (-) / fade (+)", -15, 15, 0,
                     help="Spin-axis tilt in degrees. 10 degrees curves a 150-yd 9-iron about 10 yd.")
    rho = AIRS[w4.radio("Air", list(AIRS))]
if par4:
    st.info("Wind, curve and air are not applied to tee shots yet; on this hole they are ignored.")
    clouds, means = tee_sweep(hole_name, name, shots.SHAPES[shape], bunker_skill)
    target, middle_label, score_label = "tee aim", "aiming down the middle", "Strokes for the hole"
else:
    clouds, means = sweep(hole_name, name, shots.SHAPES[shape], cross, head, tilt, rho, bunker_skill)
    target, middle_label, score_label = "aim", "aiming at the flag", "Strokes at your aim"
best = means.argmin()
flag = means[AIMS == 0][0]
aim = st.slider(f"Your {target} (yards; negative = left, positive = right)", int(AIMS[0]), int(AIMS[-1]), 0)
k = int(np.where(AIMS == aim)[0][0])

c1, c2, c3 = st.columns(3)
c1.metric(f"Best {target}", f"{abs(AIMS[best]):.0f} yd {'left' if AIMS[best] < 0 else 'right'}")
c2.metric(score_label, f"{means[k]:.3f}", f"{means[k] - means[best]:+.3f} vs best", delta_color="inverse")
c3.metric(f"Cost of {middle_label}", f"{flag - means[best]:.3f} strokes")

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 6 if par4 else 5), width_ratios=(1, 1.4) if par4 else (1, 1))
p = clouds[k][:plots.SHOW]
if par4:
    ax1.add_patch(plt.Polygon(hole["fairway"], color="yellowgreen", alpha=0.3))
    for t in hole["trees"]:
        ax1.add_patch(plt.Polygon(t, color="darkgreen", alpha=0.6))
ax1.add_patch(plt.Circle(pin, hole["green_radius"], color="green", alpha=0.15))
if np.isfinite(hole["water_x"]):
    ax1.axvspan(hole["water_x"], 70, color="tab:cyan", alpha=0.2)
for b in hole.get("bunkers", []):
    ax1.add_patch(plt.Polygon(b, color="tan", alpha=0.6))
colours = tee_lie_colours(p, hole) if par4 else plots.lie_colours(p, hole)
ax1.scatter(p[:, 0], p[:, 1], s=3 if par4 else 4, alpha=0.5, c=colours)
ax1.plot(*pin, "k^", ms=8)
if par4:
    drive = np.median(clouds[k][:, 1])
    ax1.plot(0, 0, "kv", ms=8)
    ax1.plot(aim, drive, "kx", ms=12, mew=3)
    ax1.set(xlim=(-70, 70), ylim=(-10, pin[1] + 40), aspect="equal", xlabel="yards left / right",
            ylabel="yards from the tee", title=f"Where the drives land ({plots.SHOW:,} shown)")
else:
    ax1.plot(aim, pin[1], "kx", ms=12, mew=3)
    ax1.set(xlim=(-70, 70), ylim=(pin[1] - 55, pin[1] + 55), aspect="equal", xlabel="yards left / right",
            ylabel="yards from ball", title=f"Where the shots land ({plots.SHOW:,} shown)")
ax2.plot(AIMS, means, "tab:purple", lw=2)
ax2.plot(AIMS[best], means[best], "k*", ms=14, label=f"best {target}")
ax2.plot(aim, means[k], "o", color="tab:purple", ms=8, label=f"your {target}")
ax2.axvline(0, color="grey", lw=0.8, ls=":")
ax2.set(xlabel=f"{target} (yards; negative = left)",
        ylabel="average strokes for the hole" if par4 else "average strokes to finish",
        title=f"Expected strokes vs {target}")
ax2.legend()
fig.tight_layout()
st.pyplot(fig)

st.caption("Model notes: ball flight from flight.py (3-D: drag, spin lift, wind, air density; "
           "the club whose tour carry is closest to the distance). The golfer is assumed to know the wind exactly; the same wind "
           "blows at every height. "
           "Scoring simulates your own short game: a missed green is a chip or bunker shot whose "
           "accuracy, and the putting after it, come from Broadie (2008) for your skill group (with "
           "pro numbers this reproduces the PGA strokes-to-finish table). Chip accuracy measured at "
           "20-60 yd is used at every distance. Each skill level's overall accuracy matches Broadie "
           "(2008) Table 2 (median miss from 100-150 yd); 'Don't know' assumes a round miss pattern, "
           "because no published data gives its shape at this distance. South Park holes: everything that is "
           "not green, sand, trees or fairway counts as rough, the pin is in the middle of the green, "
           "and oval greens are replaced by the circle of the same area. Par 4 (hole 18): drives follow "
           "Broadie & Ko's model with Broadie (2008) tee-shot data (no topped or out-of-bounds drives); "
           "the fairway is an assumed 30-yd band (its edges are not visible in the photo); from the trees "
           "you punch out a third of the way; approach accuracy measured at 100-150 yd is used at every "
           "distance (too optimistic beyond ~200 yd).")
