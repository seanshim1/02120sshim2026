"""Report on the ball-flight layer.

Prints how the physics in flight.py compares with known answers: the no-air formula
and the Trackman PGA Tour carry for every club (sheet tour_clubs_2019). This is a
report for reading, not a test; the pass/fail checks are in tests/test_flight.py.

Run:  python flight_check.py      (from the repo root)
"""

import math
import flight


def main():
    # Check 1: with no air, the range must match v^2 sin(2 theta) / g.
    speed_mph, launch = 150.0, 30.0
    v = speed_mph * flight.MPH
    formula = v * v * math.sin(2 * math.radians(launch)) / flight.G / flight.YD
    simulated = flight.carry_yards(speed_mph, launch, 0, air=False)
    print(f"No air, {speed_mph:.0f} mph at {launch:.0f} deg: formula {formula:.1f} yd, simulated {simulated:.1f} yd")

    # Check 2: with air, compare against the Trackman tour averages.
    print(f"\n{'club':14s} {'published':>9s} {'simulated':>9s} {'diff':>6s}")
    for club, c in flight.clubs.iterrows():
        sim = flight.carry_yards(c["ball_speed_mph"], c["launch_angle_deg"], c["spin_rate_rpm"])
        print(f"{club:14s} {c['carry_yards']:9.0f} {sim:9.1f} {sim - c['carry_yards']:+6.1f}")


if __name__ == "__main__":
    main()
