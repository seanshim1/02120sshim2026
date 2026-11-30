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
import pandas as pd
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

AIM_REACH = 45                                       # yards each side of where the curve says to aim (and of the flag)
TEE_AIMS = np.arange(-90, 91, 1.0)                   # a slice curves a drive 20-55 yd (shots.drive_curve), on top of a dogleg's aim
AIRS = {"Standard (sea level, 15 °C)": flight.RHO,
        # Median daytime air density at South Park, Apr-Oct 2021-2025, from the Open-Meteo
        # data via flight.air_density (see PLAN.md, Phase 2).
        "South Park, typical day (6.5% thinner)": 1.146}
DESCRIBE = {3: "par 3", 4: "par 4", 5: "par 5"}
HOLES = {"Test hole: 150-yd approach, water on the right": main.HOLE}
for _n in range(1, 19):
    _h = course.load(_n)
    HOLES[f"South Park hole {_n}: {DESCRIBE[_h['par']]}, {course.scorecard_yards(_n):.0f} yd"] = _h
LIE_COLOURS = {"fairway": "yellowgreen", "rough": "tab:orange", "trees": "darkgreen", "sand": "khaki", "green": "tab:green"}
# Whose bunker play to simulate; the sand save rates are Broadie (2008)'s for those groups.
# None = the same as the skill level.
BUNKER_PLAY = {"Don't know (typical for my skill level)": None,
               "Tour level (up and down 1 in 2)": "Tour pro",
               "Good (up and down 1 in 4)": "Low amateur (70-83)",
               "Average (up and down 1 in 6)": "Mid amateur (84-97)",
               "Poor (rarely up and down)": "High amateur (97-120)"}


def aims_for(drift):
    """Aim points (whole yards) for a shot that drifts `drift` yards right (curve and wind):
    AIM_REACH either side of both the flag (0) and aiming off by the drift (-drift), so the
    best aim is never off the end of the slider (a 30-degree slice with a 3-wood drifts
    85 yd) and the flag is always there to compare with."""
    c = round(drift)
    return np.arange(min(0, -c) - AIM_REACH, max(0, -c) + AIM_REACH + 1, 1.0)


@st.cache_data
def sweep(hole_name, name, ratio, cross, head, tilt, rho, bunker_skill, aims):
    """optimize.sweep for one combination of inputs, computed once and remembered
    (Streamlit re-runs this whole file every time a widget changes)."""
    return optimize.sweep(np.array(aims), name, HOLES[hole_name], ratio, tilt_deg=tilt, wind_mph=(cross, head),
                          rho=rho, bunker_skill=bunker_skill)


@st.cache_data
def tee_sweep(hole_name, name, ratio, bunker_skill, tilt):
    """optimize.tee_sweep (par 4: tee aims, whole-hole strokes, steady fade/draw), remembered like sweep."""
    return optimize.tee_sweep(TEE_AIMS, name, HOLES[hole_name], ratio, bunker_skill=bunker_skill, tilt_deg=tilt)


@st.cache_data
def next_shot_sweep(hole_name, name, ratio, bunker_skill, ball, lie, tilt, aims):
    """optimize.approach_sweep from the ball (par 4 'next shot' mode), remembered like sweep."""
    return optimize.approach_sweep(ball, np.array(aims), name, HOLES[hole_name], lie, ratio, bunker_skill=bunker_skill,
                                   tilt_deg=tilt)


def move_ball_to_last_aim():
    """Callback: put the ball where the previous shot was aimed (remembered in session_state,
    because Streamlit re-runs the whole script on every click), and aim the new shot at the
    flag. Only if that aim point was on the hole that is showing now."""
    last = st.session_state.get("last_aim_point")
    if last and last[2] == st.session_state.get("hole_name"):
        st.session_state["ball_x"] = int(np.clip(round(last[0]), -100, 100))
        st.session_state["ball_y"] = int(round(last[1]))
        st.session_state["aim"] = 0


def tee_lie_colours(points, hole):
    """Colour for each tee-shot landing spot (same lie rules as optimize.tee_shot_values)."""
    _, on_green, _, in_sand = scoring.lies(points, hole)
    lie = np.where(scoring.inside(points, [hole["fairway"]]), "fairway", "rough")
    lie = np.where(scoring.inside(points, hole["trees"]) & ~on_green, "trees", lie)
    lie = np.where(in_sand, "sand", np.where(on_green, "green", lie))
    return [LIE_COLOURS[x] for x in lie]


st.set_page_config(page_title="Where should a golfer aim?", layout="wide")
st.title("Where should a golfer aim?")
hole_name = st.selectbox("Hole", list(HOLES), key="hole_name")
hole = HOLES[hole_name]
pin = hole["pin"]
if np.isfinite(hole["water_x"]):
    st.write(f"A {pin[1]:.0f}-yard approach to a round green (radius {hole['green_radius']:.0f} yd) "
             f"with water everywhere more than {hole['water_x']:.0f} yd right of the pin. "
             f"Each aim is tested with {shots.SHOTS:,} simulated shots.")
elif hole.get("par", 3) > 3:
    st.write(f"Par {hole['par']}, {pin[1]:.0f} yd tee to green in a straight line. You choose where to "
             f"aim the TEE SHOT (left/right of the centreline at your average drive; doglegs aim along "
             f"the bend); after that every shot is aimed at the flag, laying up with your longest "
             f"fairway club when the green is out of reach (Broadie & Ko's one-shot lookahead). Green, bunker and {len(hole['trees'])} tree clusters "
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
with st.expander("Conditions: wind, shot curve, air", expanded=True):
    w1, w2, w3, w4 = st.columns(4)
    cross = w1.slider("Crosswind (mph)", -15, 15, 0,
                      help="Positive blows left to right, toward the water.")
    head = w2.slider("Into / with the wind (mph)", -15, 15, 0,
                     help="Negative is a headwind, positive a tailwind. You allow for it in distance "
                          "(more club into the wind), so it changes how far shots scatter, not where you aim.")
    tilt = w3.slider("Shot curve: draw/hook (-) / fade/slice (+)", -30, 30, 0,
                     help="Your usual spin-axis tilt in degrees. 10 degrees curves a 150-yd 9-iron about 10 yd "
                          "and a drive 10-19 yd; 20-30 degrees is a slice (drives curve 20-55 yd).")
    rho = AIRS[w4.radio("Air", list(AIRS))]
next_shot, ball = False, None
if par4:
    st.info("On par 4s and 5s only the shot curve is used (a steady fade or slice bends every tee shot "
            "and next shot the same way). Wind and air are not applied here yet.")
    next_shot = st.radio("Which shot?", ["Tee shot", "Next shot, from where my ball is"], horizontal=True,
                         on_change=move_ball_to_last_aim,
                         help="Switching to the next shot starts your ball where your tee shot finishes on average "
                              "(where you aimed it, moved by your fade or draw).") != "Tee shot"
if next_shot:
    # The ball starts where the last shot was aimed (move_ball_to_last_aim); keep it on the hole.
    st.session_state.setdefault("ball_y", 230)
    st.session_state.setdefault("ball_x", 0)
    st.session_state["ball_y"] = int(np.clip(st.session_state["ball_y"], 0, int(pin[1]) - 1))
    b1, b2, b3 = st.columns((2, 2, 1))
    ball_y = b1.slider("Your ball: yards from the tee", 0, int(pin[1]) - 1, key="ball_y")
    ball_x = b2.slider("Your ball: yards left (-) / right (+) of the straight tee-to-green line", -100, 100,
                       key="ball_x")
    b3.button("Hit it: next shot from where it lands", on_click=move_ball_to_last_aim,
              help="Moves your ball to where this shot finishes on average (your aim point, moved by "
                   "your fade or draw), for the shot after this one.")
    ball = (float(ball_x), float(ball_y))
    lie = optimize.ball_lie(ball, hole)
    d_pin = float(np.hypot(*(pin - np.array(ball))))
    fairway_v, rough_v = optimize.approach_values(name, hole["green_radius"], shots.SHAPES[shape])
    rough_chip, sand_chip, fairway_chip = scoring.short_game(name, hole["green_radius"], bunker_skill)
    if lie == "green":
        st.success(f"On the green, {d_pin * scoring.FEET_PER_YARD:.0f} ft from the hole: "
                   f"{float(scoring.avg_putts(d_pin * scoring.FEET_PER_YARD, name)):.2f} putts on average.")
        st.stop()
    if lie == "trees":
        st.warning(f"In the trees, {d_pin:.0f} yd out. The model punches out to the fairway, a third of "
                   f"the way closer: {1 + np.interp(d_pin * 2 / 3, optimize.LONG_DISTANCES, fairway_v):.2f} "
                   f"strokes to hole out on average.")
        st.stop()
    reach = shots.longest_fairway_shot(name, shots.SHAPES[shape])
    if d_pin > reach and lie in ("fairway", "rough"):
        # Out of reach: the next shot is a lay-up, valued as in the tee-shot lookahead
        # (optimize.approach_values: lay up to where the green is in reach).
        value = np.interp(d_pin, optimize.LONG_DISTANCES, fairway_v if lie == "fairway" else rough_v)
        st.info(f"Your ball is in the **{lie}**, {d_pin:.0f} yd from the pin: out of reach (your longest "
                f"club from the fairway goes about {reach:.0f} yd). Lay up down the middle: "
                f"{value:.2f} strokes to hole out on average. Move the ball within {reach:.0f} yd of the pin "
                f"to see where to aim at the green.")
        st.stop()
    if lie == "sand" or d_pin < optimize.CHIP_LIMIT:
        table = {"sand": sand_chip, "fairway": fairway_chip}.get(lie, rough_chip)
        st.success(f"{'Bunker shot' if lie == 'sand' else 'Chip'} from {d_pin:.0f} yd: play at the flag. "
                   f"{np.interp(d_pin, scoring.DISTANCES, table):.2f} strokes to hole out on average.")
        st.stop()
    st.write(f"Your ball is in the **{lie}**, {d_pin:.0f} yd from the pin.")
    aims = aims_for(optimize.approach_curve(d_pin, tilt))
    clouds, means = next_shot_sweep(hole_name, name, shots.SHAPES[shape], bunker_skill, ball, lie, tilt,
                                    tuple(aims))
    target, middle_label, score_label = "aim", "aiming at the flag", "Strokes to hole out from here"
elif par4:
    clouds, means = tee_sweep(hole_name, name, shots.SHAPES[shape], bunker_skill, tilt)
    aims = TEE_AIMS
    target, middle_label, score_label = "tee aim", "aiming down the middle", "Strokes for the hole"
else:
    _, drift_of_speed, base_speed = shots.conditions(pin[1], tilt, (cross, head), rho)
    aims = aims_for(float(drift_of_speed(base_speed)))
    clouds, means = sweep(hole_name, name, shots.SHAPES[shape], cross, head, tilt, rho, bunker_skill,
                          tuple(aims))
    target, middle_label, score_label = "aim", "aiming at the flag", "Strokes at your aim"
best = means.argmin()
flag = means[aims == 0][0]
st.session_state["aim"] = int(np.clip(st.session_state.get("aim", 0), aims[0], aims[-1]))
aim = st.slider(f"Your {target} (yards; negative = left, positive = right)", int(aims[0]), int(aims[-1]), key="aim")
k = int(np.where(aims == aim)[0][0])

c1, c2, c3 = st.columns(3)
c1.metric(f"Best {target}", f"{abs(aims[best]):.0f} yd {'left' if aims[best] < 0 else 'right'}")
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
colours = tee_lie_colours(p, hole) if par4 and not next_shot else plots.lie_colours(p, hole)
ax1.scatter(p[:, 0], p[:, 1], s=3 if par4 else 4, alpha=0.5, c=colours)
ax1.plot(*pin, "k^", ms=8)
if par4:
    ax1.plot(0, 0, "kv", ms=8)
    # finish: where the shot ends up on average = the aim point moved sideways by the curve.
    if next_shot:
        to_pin = (pin - np.array(ball)) / d_pin
        right_of_line = np.array([to_pin[1], -to_pin[0]])
        aim_point = pin + aim * right_of_line
        finish = aim_point + optimize.approach_curve(d_pin, tilt) * right_of_line
        ax1.plot(*ball, "o", color="white", mec="black", ms=9)
        ax1.plot([ball[0], aim_point[0]], [ball[1], aim_point[1]], "k:", lw=1)
    else:
        aim_point = optimize.tee_target(aim, name, hole, shots.SHAPES[shape])
        finish = optimize.tee_target(aim + shots.drive_curve(name, tilt, shots.SHAPES[shape]), name, hole,
                                     shots.SHAPES[shape])
    ax1.plot(*aim_point, "kx", ms=12, mew=3)
    if tilt:
        ax1.plot(*finish, "o", color="none", mec="black", ms=12, mew=2)
        ax1.annotate("", finish, aim_point, arrowprops=dict(arrowstyle="->", color="black", lw=1))
    # The next shot starts where this one finishes on average (= the aim point when it doesn't curve).
    st.session_state["last_aim_point"] = (float(finish[0]), float(finish[1]), hole_name)
    xs = np.r_[hole["centreline"][:, 0], pin[0], aim_point[0]]
    ax1.set(xlim=(min(-70, xs.min() - 50), max(70, xs.max() + 50)), ylim=(-10, pin[1] + 40), aspect="equal",
            xlabel="yards left / right",
            ylabel="yards from the tee",
            title=f"Where the {'next shots' if next_shot else 'drives'} land ({plots.SHOW:,} shown)")
else:
    ax1.plot(aim, pin[1], "kx", ms=12, mew=3)
    ax1.set(xlim=(min(-70, aim - 15), max(70, aim + 15)), ylim=(pin[1] - 55, pin[1] + 55), aspect="equal",
            xlabel="yards left / right",
            ylabel="yards from ball", title=f"Where the shots land ({plots.SHOW:,} shown)")
ax2.plot(aims, means, "tab:purple", lw=2)
ax2.plot(aims[best], means[best], "k*", ms=14, label=f"best {target}")
ax2.plot(aim, means[k], "o", color="tab:purple", ms=8, label=f"your {target}")
ax2.axvline(0, color="grey", lw=0.8, ls=":")
ax2.set(xlabel=f"{target} (yards; negative = left)",
        ylabel="average strokes for the hole" if par4 and not next_shot else "average strokes to finish",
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
           "and oval greens are replaced by the circle of the same area. Par 4s and 5s: drives follow "
           "Broadie & Ko's model with Broadie (2008) tee-shot data (no topped or out-of-bounds drives); a steady "
           "fade or draw turns every drive by the curve flight.py gives the tour driver at your carry, so you aim "
           "the other way by that much (no distance lost at impact, no extra curve while rolling); "
           "the fairway is an assumed 30-yd band along the centreline (its edges are not visible in the photo); "
           "more than 40 yd from the centreline counts as trouble (untraced trees, other holes); from the trees "
           "you punch out a third of the way; approach accuracy measured at 100-150 yd is used at every "
           "distance between 100 yd and your reach (your longest fairway club = the tour 3-wood scaled by your "
           "drive); beyond reach you lay up and land in the fairway half the time. A few wide cart-path "
           "sections may show up as bunkers.  Next shot: aims are measured across the line from your "
           "ball to the pin; shots that land in trees near the green are scored as rough.")

st.divider()
st.subheader("The whole round at South Park: what does the best aim save?")
round_table = pd.read_csv("results/round.csv")
saved = round_table.pivot(index="hole", columns="skill", values="saved")[list(shots.SKILLS)]
totals = round_table.groupby("skill").agg(score=("greedy_strokes", "sum"), saved=("saved", "sum")).loc[list(shots.SKILLS)]
t1, t2 = st.columns((1, 2))
t1.dataframe(totals.rename(columns={"score": "score (greedy aims)", "saved": "strokes saved per round"}).round(2))
t2.dataframe(saved.round(3), height=280)
st.caption("Strokes saved by the best aim compared with the 'greedy' aim Broadie & Ko assume (the flag on par "
           "3s, the middle of the fairway off the tee on par 4s and 5s), default miss shape, straight shots (no "
           "fade or draw), no wind. The best "
           "aim is chosen with one set of random shots and its saving measured with a fresh set, so luck in the "
           "choice doesn't inflate it; repeated over 5 fresh sets the round totals vary by about 0.008 strokes. "
           "Small negative values are holes where aim doesn't matter. Made by results.py.")
