import numpy as np
import main
import optimize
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
    # Water on the right: every skill level should aim left (negative), and a wider
    # dispersion should never aim closer to the water than a tighter one.
    bests = []
    for name in SKILLS:
        _, means = optimize.sweep(main.AIMS, name, main.HOLE)
        bests.append(optimize.best_aim(main.AIMS, means)[0])
    assert all(b < 0 for b in bests), bests
    assert all(np.diff(bests) <= 0), bests
    assert bests[-1] < bests[0], bests
