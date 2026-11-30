"""Tests for optimize.py: behaviour the best aim must show.

No water -> aim at the centre; water on one side -> aim moves away as scatter grows, and
more so for sideways misses; common random numbers make neighbouring aims precise;
crosswind and fade/draw shift the best aim by the amount of drift; worse bunker players aim
further from a one-sided bunker. Par 4s: pro approach values match Broadie, a symmetric
hole aims down the middle, one-sided trees push the tee aim away, and the pro's score
matches Broadie's length formula.
"""
import numpy as np
import main
import optimize
import scoring
import shots

# Skill levels from tightest to widest dispersion.
SKILLS = list(shots.SKILLS)


def test_no_water_aims_at_centre():
    # With no hazard, the hole is symmetric left/right, so the best aim should be the pin.
    # The curve is very flat near 0 (1 yd of aim changes the average by about 0.001 strokes,
    # less than the Monte Carlo noise), so the best aim can land 1-2 yd off centre by chance.
    dry = {"pin": (0, 150), "green_radius": 14, "water_x": np.inf}
    aims = np.arange(-10, 11, 1.0)
    for name in SKILLS:
        _, means = optimize.sweep(aims, name, dry)
        aim, _ = optimize.best_aim(aims, means)
        assert abs(aim) <= 2, f"{name}: best aim {aim} yd on a symmetric hole"


def test_aim_moves_away_from_water_as_scatter_grows():
    # Water on the right: no skill level should aim toward it (right of the pin), a wider
    # dispersion should never aim closer to the water than a tighter one, and the widest
    # should aim strictly further left than the tightest. (A tour pro may aim straight at
    # the flag: their sideways spread is ~7 yd and the water is 18 yd away.)
    bests = []
    for name in SKILLS:
        _, means = optimize.sweep(main.AIMS, name, main.HOLE)
        bests.append(optimize.best_aim(main.AIMS, means)[0])
    assert all(b <= 0 for b in bests), bests
    assert all(np.diff(bests) <= 0), bests
    assert bests[-1] < bests[0], bests


def test_common_random_numbers_make_neighbouring_aims_precise():
    # Why sweep() reuses one seed for every aim: the difference between two aims 1 yd apart
    # should vary much less from seed to seed with the same shots than with new shots for
    # each aim. Measured over 20 seeds: 4-8x less spread for every skill level (but only
    # ~1.2-1.6x for aims 10 yd apart, where most shots change lie anyway). Threshold 3x.
    aims = np.array([-5.0, -6.0])
    for name in SKILLS:
        same, new = [], []
        for seed in range(1, 21):
            means = optimize.sweep(aims, name, main.HOLE, seed=seed)[1]
            same.append(means[0] - means[1])
            first = optimize.sweep(aims[:1], name, main.HOLE, seed=seed)[1][0]
            second = optimize.sweep(aims[1:], name, main.HOLE, seed=1000 + seed)[1][0]
            new.append(first - second)
        assert np.std(new) > 3 * np.std(same), (name, np.std(new), np.std(same))


def test_sideways_misses_aim_further_from_side_water():
    # Same accuracy, different shape: the water is to the side, so a golfer whose misses go
    # more left/right must aim at least as far from it as one whose misses go short/long,
    # and the most sideways shape strictly further than the most short/long one.
    skill = "High amateur (97-120)"
    ratios = sorted(r for r in shots.SHAPES.values() if r is not None)   # sideways -> short/long
    bests = []
    for ratio in ratios:
        _, means = optimize.sweep(main.AIMS, skill, main.HOLE, ratio)
        bests.append(optimize.best_aim(main.AIMS, means)[0])
    assert all(np.diff(bests) >= 0), list(zip(ratios, bests))
    assert bests[0] < bests[-1], list(zip(ratios, bests))


def test_curve_and_crosswind_shift_aim_by_the_drift():
    # Sub-question 2 check: on a symmetric hole (no water), the best aim must cancel the
    # ball's sideways drift, so it moves by the amount of curve, the other way. Tolerance
    # 2 yd: the curve is flat near its bottom (see the no-water test above).
    dry = {"pin": (0, 150), "green_radius": 14, "water_x": np.inf}
    aims = np.arange(-30, 31, 1.0)
    for kwargs in ({"wind_mph": (10, 0)}, {"wind_mph": (-10, 0)}, {"tilt_deg": 10}, {"tilt_deg": -10}):
        _, drift_of_speed, base_speed = shots.conditions(150, kwargs.get("tilt_deg", 0.0),
                                                         kwargs.get("wind_mph", (0.0, 0.0)))
        drift = float(drift_of_speed(base_speed))
        for name in SKILLS:
            _, means = optimize.sweep(aims, name, dry, **kwargs)
            aim, _ = optimize.best_aim(aims, means)
            assert abs(aim + drift) <= 2, (kwargs, name, aim, drift)


def test_worse_bunker_players_aim_further_from_a_bunker():
    # A bunker on one side only (where the test hole has water): as bunker play gets worse
    # (tour -> high amateur), the high amateur (widest scatter, so most shots reach the
    # bunker) must aim at least as far from it, and the worst strictly further than with
    # tour-level bunker play. Measured: 1, -1, -3, -3 yd.
    bunker = np.array([[14.0, 130.0], [30.0, 130.0], [30.0, 170.0], [14.0, 170.0]])
    hole = {"pin": np.array([0.0, 150.0]), "green_radius": 14, "water_x": np.inf, "bunkers": [bunker]}
    bests = [optimize.best_aim(main.AIMS, optimize.sweep(main.AIMS, "High amateur (97-120)", hole,
                                                         bunker_skill=b)[1])[0]
             for b in SKILLS]
    assert all(np.diff(bests) <= 0), bests
    assert bests[-1] < bests[0], bests


# ---- par 4s: tee shot + greedy approach ----
STRAIGHT_PAR4 = {"pin": np.array([0.0, 360.0]), "green_radius": 14, "water_x": np.inf, "bunkers": [],
                 "par": 4, "trees": [], "fairway": np.array([[-15, 100], [15, 100], [15, 346], [-15, 346]])}


def test_pro_approach_values_match_broadie():
    # Simulated pro approaches (Table 2 accuracy, pro short game) must reproduce Broadie's PGA
    # fairway and rough columns where the accuracy data was measured (100-180 yd). Measured
    # error <= 0.10. Beyond ~200 yd the model is too optimistic (0.2-0.4), a stated limit.
    # Tolerance 0.12.
    fairway, rough = optimize.approach_values("Tour pro", 12)
    for d in (100, 120, 140, 160, 180):
        row = scoring.strokes[scoring.strokes.distance_yards == d].iloc[0]
        assert abs(fairway[d] - row.fairway) < 0.12, (d, fairway[d], row.fairway)
        assert abs(rough[d] - row.rough) < 0.12, (d, rough[d], row.rough)


def test_symmetric_par4_aims_down_the_middle():
    # No trees, a fairway centred on the line: by symmetry the middle is best. The high
    # amateur's curve is so flat (0.002 strokes from -10 to +10 yd: drives spread ~ +-28 yd)
    # that its minimum wanders +-3 yd with the seed, so the check for both is that aiming
    # down the middle costs < 0.002 strokes; the pro's sharper curve must also bottom out
    # within 2 yd of the middle.
    aims = np.arange(-10, 11, 1.0)
    for name in ("Tour pro", "High amateur (97-120)"):
        _, means = optimize.tee_sweep(aims, name, STRAIGHT_PAR4)
        assert means[aims == 0][0] - means.min() < 0.002, name
        if name == "Tour pro":
            assert abs(optimize.best_aim(aims, means)[0]) <= 2


def test_trees_on_one_side_push_the_tee_aim_away():
    # Trees all along the right edge of the fairway: nobody should aim right, and the pro
    # (who hits it furthest and straightest, so aims precisely) should aim strictly left.
    hole = dict(STRAIGHT_PAR4, trees=[np.array([[16.0, 150], [60, 150], [60, 340], [16, 340]])])
    aims = np.arange(-20, 11, 1.0)
    bests = {name: optimize.best_aim(aims, optimize.tee_sweep(aims, name, hole)[1])[0]
             for name in ("Tour pro", "High amateur (97-120)")}
    assert all(b <= 0 for b in bests.values()), bests
    assert bests["Tour pro"] < 0, bests


def test_pro_par4_score_matches_broadie_formula():
    # Broadie (2012): a PGA pro averages 2.38 + 0.0041 x length on a par 4/5 (skill_benchmarks
    # sheet). Straight 360-yd hole, no trees: 3.856. Measured ~3.81 on hole 18 (357 yd).
    # Tolerance 0.1 (approach values within ~0.1 of Broadie's table).
    aims = np.array([0.0])
    _, means = optimize.tee_sweep(aims, "Tour pro", STRAIGHT_PAR4)
    assert abs(means[0] - (2.38 + 0.0041 * 360)) < 0.1, means[0]


def test_next_shot_from_the_centreline_equals_approach_table():
    # Code check: from a ball on the centreline 150 yd out, approach_sweep (any ball position)
    # must give exactly what approach_values (distance only) gives: same shots, just moved.
    fairway, _ = optimize.approach_values("Tour pro", 14)
    _, means = optimize.approach_sweep((0, 210), np.array([0.0]), "Tour pro", STRAIGHT_PAR4)
    assert abs(means[0] - fairway[150]) < 1e-9


def test_next_shot_from_the_side_lands_around_the_pin():
    # Geometry check of the rotation: from balls off the centreline, shots aimed at the pin
    # must be centred on the ball-to-pin line (sideways offset < 0.5 yd) and land near the
    # pin along it (within 3%: the curved carry curve makes the average carry ~1-2% short).
    for ball in [(-40.0, 210.0), (30.0, 250.0)]:
        clouds, _ = optimize.approach_sweep(ball, np.array([0.0]), "High amateur (97-120)", STRAIGHT_PAR4)
        rel = clouds[0].mean(axis=0) - ball
        to_pin = STRAIGHT_PAR4["pin"] - ball
        d = np.hypot(*to_pin)
        sideways = (rel[0] * to_pin[1] - rel[1] * to_pin[0]) / d
        along = (rel @ to_pin) / d
        assert abs(sideways) < 0.5, (ball, sideways)
        assert abs(along / d - 1) < 0.03, (ball, along, d)


def test_further_from_the_green_is_never_easier():
    # A behaviour the science requires: expected strokes rise with distance. This caught two
    # seams between models (chip -> approach at 50 yd, approach -> lay-up at the golfer's
    # reach). Allowed dip 0.06: the high amateur's lay-up seam leaves a 0.05 step.
    for name in SKILLS:
        fairway, rough = optimize.approach_values(name, 12)
        for values in (fairway, rough):
            assert np.diff(values[20:600]).min() > -0.06, name


def test_steady_fade_moves_the_tee_aim_by_the_curve():
    # Sub-question 2 for drives: a steady 20-degree fade curves every drive right
    # (shots.drive_curve: 38 / 26 / 24 / 19 yd at each group's average drive). A curve the
    # golfer knows only changes WHERE they aim, not how well they can score: on the
    # symmetric par 4 the best score must equal a straight hitter's (measured equal to
    # 0.0001), and aiming left by the curve must be as good as the best (measured cost
    # <= 0.0008; the flat bottom lets the argmin wander a few yards, so we test the cost).
    aims = np.arange(-60, 21, 1.0)
    for name in SKILLS:
        curve = shots.drive_curve(name, 20)
        assert curve > 0, name                               # fade = curves right
        _, means = optimize.tee_sweep(aims, name, STRAIGHT_PAR4, tilt_deg=20)
        _, straight = optimize.tee_sweep(aims, name, STRAIGHT_PAR4)
        assert abs(means.min() - straight.min()) < 0.002, name
        assert means[aims == round(-curve)][0] - means.min() < 0.002, (name, curve)


def test_no_tilt_leaves_drives_unchanged():
    # Code check: with no tilt the curve is exactly 0, so every tee result is as before.
    assert shots.drive_curve("Mid amateur (84-97)", 0) == 0.0
    a = shots.tee_points(5, "Mid amateur (84-97)", np.random.default_rng(1))
    b = shots.tee_points(5, "Mid amateur (84-97)", np.random.default_rng(1), curve=0.0)
    assert np.array_equal(a, b)


# Three balls exactly 150 yd from STRAIGHT_PAR4's pin: on the centreline, and 90 yd to each side.
BALLS_150 = [(0.0, 210.0), (-90.0, 240.0), (90.0, 240.0)]


def test_next_shot_with_curve_equals_par3_code():
    # Code check of the rotation and the curve together: from any ball 150 yd from the pin,
    # with no hazards near the green, the next shot is the par-3 problem turned to face the
    # pin. So approach_sweep must equal optimize.sweep on a 150-yd hole, plus exactly 1 (the
    # stroke being played), for every aim, with no curve, a fade and a draw. Measured: equal
    # to 1e-15.
    dry = {"pin": (0, 150), "green_radius": 14, "water_x": np.inf}
    aims = np.arange(-30, 31, 1.0)
    for tilt in (0, 10, -20):
        for name in ("Tour pro", "High amateur (97-120)"):
            _, par3 = optimize.sweep(aims, name, dry, tilt_deg=tilt)
            for ball in BALLS_150:
                _, means = optimize.approach_sweep(ball, aims, name, STRAIGHT_PAR4, tilt_deg=tilt)
                assert np.allclose(means, par3 + 1, atol=1e-9), (tilt, name, ball)


def test_next_shot_fade_curves_right_of_the_ball_to_pin_line():
    # Direction check: whichever way the ball faces the pin, a fade must land right of the
    # ball-to-pin line and a draw left, by about the flight.py drift at the average ball speed
    # (10.65 yd for 10 degrees at 150 yd; measured average 10.46: slower shots curve less).
    _, drift_of_speed, base_speed = shots.conditions(150, 10)
    drift = float(drift_of_speed(base_speed))
    for tilt, sign in ((10, 1), (-10, -1)):
        for ball in BALLS_150:
            clouds, _ = optimize.approach_sweep(ball, np.array([0.0]), "Mid amateur (84-97)", STRAIGHT_PAR4,
                                                tilt_deg=tilt)
            rel = clouds[0].mean(axis=0) - ball
            to_pin = STRAIGHT_PAR4["pin"] - np.array(ball)
            sideways = (rel[0] * to_pin[1] - rel[1] * to_pin[0]) / np.hypot(*to_pin)   # + = right
            assert abs(sideways - sign * drift) < 0.5, (tilt, ball, sideways, drift)


def test_curved_shots_finish_where_the_app_puts_the_next_ball():
    # The app moves the ball to where a shot finishes on average: the aim point moved by the
    # curve (tee: tee_target(aim + drive_curve); next shot: approach_curve sideways). That
    # point must be the centre of the simulated landing spots. Measured: tee within 2.5 yd
    # (the same small shortfall as straight drives: direction scatter makes the average land
    # a little short), next shot within 1 yd sideways.
    import course
    hole = course.load(10)                                   # the dogleg
    for name in ("Tour pro", "High amateur (97-120)"):
        for tilt in (0, 25, -25):
            clouds, _ = optimize.tee_sweep(np.array([-10.0]), name, hole, tilt_deg=tilt)
            finish = optimize.tee_target(-10 + shots.drive_curve(name, tilt), name, hole)
            assert np.hypot(*(clouds[0].mean(axis=0) - finish)) < 3, (name, tilt)
    assert optimize.approach_curve(150, 0) == 0.0
    for tilt in (15, -15):
        for ball in BALLS_150:
            clouds, _ = optimize.approach_sweep(ball, np.array([5.0]), "Mid amateur (84-97)", STRAIGHT_PAR4,
                                                tilt_deg=tilt)
            to_pin = (STRAIGHT_PAR4["pin"] - np.array(ball)) / 150
            right = np.array([to_pin[1], -to_pin[0]])
            finish = STRAIGHT_PAR4["pin"] + (5 + optimize.approach_curve(150, tilt)) * right
            assert abs((clouds[0].mean(axis=0) - finish) @ right) < 1, (tilt, ball)
