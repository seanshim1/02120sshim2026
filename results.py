"""Results: strokes saved per hole and per round at South Park (sub-question 3).

For every hole and skill level: the best aim (par 3: approach aim; par 4/5: tee aim, with
the one-shot lookahead after it) against the "greedy" aim Broadie & Ko assume (the flag on
a par 3, the middle of the fairway on a par 4/5).

Choosing the lowest of many noisy averages picks up luck, so "strokes saved" would come out
too big even where aiming doesn't matter. So the best aim is CHOSEN with one set of random
shots (CHOOSE_SEED) and its saving is MEASURED with a fresh set (MEASURE_SEED), using the
same fresh shots for both aims (common random numbers).

Run:  python results.py      (about 2 minutes; writes results/round.csv, which the app reads)
Settings: default miss shape, bunker play = the skill level's, no wind.
"""
import numpy as np
import pandas as pd
import course
import optimize
import shots

AIMS = np.arange(-30, 31, 1.0)
CHOOSE_SEED, MEASURE_SEED = 1, 2
OUT = "results/round.csv"


def hole_result(number, skill):
    """Best aim (yards), strokes at the greedy aim and at the best aim (measured with fresh
    shots), and the saving, for one hole and skill level."""
    hole = course.load(number)
    sweep = optimize.tee_sweep if hole["par"] > 3 else optimize.sweep
    _, means = sweep(AIMS, skill, hole, seed=CHOOSE_SEED)
    best = AIMS[means.argmin()]
    _, fresh = sweep(np.array([0.0, best]), skill, hole, seed=MEASURE_SEED)
    return {"hole": number, "par": hole["par"], "skill": skill, "best_aim_yd": best,
            "greedy_strokes": fresh[0], "best_strokes": fresh[1], "saved": fresh[0] - fresh[1]}


def main():
    rows = [hole_result(n, skill) for skill in shots.SKILLS for n in range(1, 19)]
    table = pd.DataFrame(rows)
    table.to_csv(OUT, index=False)
    summary = table.groupby("skill", sort=False).agg(score=("greedy_strokes", "sum"), saved=("saved", "sum"))
    print(summary.round(3).to_string())
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()
