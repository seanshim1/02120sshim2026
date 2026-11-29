"""Tests for scoring.py: strokes to finish from a landing spot.

One landing spot per lie (green, rough, water, sand), each worked out by hand from the tables;
then the simulated short game: it must reproduce the PGA table with pro numbers and
Broadie's sand save rates, and amateur putting must hit Broadie's putting facts.
"""
import numpy as np
import scoring

# A tiny made-up hole: pin 150 yd away, green radius 14 yd, water right of x = 18 yd.
HOLE = {"pin": (0, 150), "green_radius": 14, "water_x": 18}


def test_on_green_uses_putting_table():
    # 10 ft (= 10/3 yd) past the pin is on the green; the putting table says 1.614 putts from 10 ft.
    points = np.array([[0, 150 + 10 / 3]])
    assert abs(scoring.strokes_to_finish(points, HOLE)[0] - 1.614) < 1e-9


def test_rough_uses_broadie_table():
    # 20 yd past the pin is off the green (radius 14) and dry (x = 0 < 18), so it is rough.
    # Broadie's rough column at exactly 20 yd is 2.59, so no interpolation is needed.
    points = np.array([[0, 150 + 20]])
    assert abs(scoring.strokes_to_finish(points, HOLE)[0] - 2.59) < 1e-9


def test_water_adds_penalty_and_drop():
    # x = 30 > 18, so the ball is in the water. Drop on the water line, level with the
    # landing spot: (18, 150), which is 18 yd from the pin. Rough at 18 yd, interpolated
    # between 10 yd (2.34) and 20 yd (2.59): 2.34 + 0.8 * 0.25 = 2.54. Plus 1 penalty = 3.54.
    points = np.array([[30, 150]])
    assert abs(scoring.strokes_to_finish(points, HOLE)[0] - 3.54) < 1e-9


# ---- the simulated short game ----

def test_pro_short_game_matches_table_9():
    # With pro chip accuracy and PGA putting, the simulated short game must reproduce Broadie's
    # PGA rough and sand columns at 20-60 yd (where the chip data was measured). Measured
    # error <= 0.14 (one median accuracy for the whole 20-60 yd range; green size 10-14 yd
    # changes it by ~0.03). Tolerance 0.15.
    rough, sand, _ = scoring.short_game("Tour pro", 12)
    for d in (20, 30, 40, 50, 60):
        row = scoring.strokes[scoring.strokes.distance_yards == d].iloc[0]
        assert abs(rough[d] - row.rough) < 0.15, (d, rough[d], row.rough)
        assert abs(sand[d] - row.sand) < 0.15, (d, sand[d], row.sand)


def test_sand_save_matches_broadie():
    # Independent check: the model never sees the sand save %. From a 15-yd greenside bunker,
    # up and down = bunker shot on the green, then a one-putt. Simulated 59/25/14/6% vs
    # Broadie 50/26/17/7%. Tolerance 10 points.
    r = scoring.median_leave
    for skill, group in scoring.GROUP.items():
        leave = r(skill, "sand") * 15 / scoring.MEDIAN_TO_SIGMA * scoring.RAYLEIGH
        sim = np.where(leave <= 12, scoring.one_putt_prob(leave * scoring.FEET_PER_YARD, skill), 0).mean()
        assert abs(sim - scoring.groups.loc[group, "sand_save_pct"] / 100) < 0.10, (skill, sim)


def test_amateur_putting_hits_broadie_facts():
    # Code check (true by construction): after stretching, each group makes 50% from its
    # 50% distance and averages 2 putts from its 2-putt distance. Worse groups putt worse.
    for skill, group in scoring.GROUP.items():
        if skill == "Tour pro":
            continue
        g = scoring.groups.loc[group]
        assert abs(scoring.one_putt_prob(g.putt_50pct_distance_ft, skill) - 0.5) < 0.01
        assert abs(scoring.avg_putts(g.avg_two_putt_distance_ft, skill) - 2.0) < 0.01
    from_10ft = [float(scoring.avg_putts(10, s)) for s in scoring.GROUP]
    assert all(np.diff(from_10ft) > 0), from_10ft


def test_table_matches_chip_until_on_green_trials():
    # Sean's idea, as a second way to compute the same thing: play out random trials (chip
    # until the ball is on the green, then putt) and average. short_game gets the same answer
    # with no randomness by repeating the table calculation until it stops changing.
    # 10,000 trials have standard error ~0.003; tolerance 0.015 (5 standard errors).
    skill, radius = "High amateur (97-120)", 12
    leave = scoring.median_leave(skill, "rough")
    rng = np.random.default_rng(1)
    for start in (20, 40):
        results = []
        for _ in range(10_000):
            d, shots = start, 0
            while True:
                shots += 1
                d = leave * d / scoring.MEDIAN_TO_SIGMA * np.sqrt(-2 * np.log(1 - rng.random()))
                if d <= radius:
                    break
            results.append(shots + float(scoring.avg_putts(d * scoring.FEET_PER_YARD, skill)))
        assert abs(np.mean(results) - scoring.short_game(skill, radius)[0][start]) < 0.015, start
