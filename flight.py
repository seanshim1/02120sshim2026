"""Ball flight physics: where does a shot land?

3-D flight with gravity, drag and spin lift, in metres internally:
x = right of the target line, y = down the line, z = up.
  - Drag pushes against the ball's velocity RELATIVE TO THE AIR (so wind matters).
  - Lift is perpendicular to both the spin axis and that relative velocity. With pure
    backspin the axis points along x and lift is straight up; tilting the axis makes part of
    the lift push sideways, which curves the ball (a fade or a draw).
Drag and lift coefficients come from US Patent 6,729,976, looked up by spin ratio.
Air density (rho) can be set from the weather with air_density(); the default RHO is the
standard atmosphere at sea level, 15 C.
Knows nothing about holes or scoring.

Data: data/golf_project_data.xlsx (run from the repo root).
"""
import math
import numpy as np
import pandas as pd

DATA = "data/golf_project_data.xlsx"
MASS, DIAM, RHO, G = 0.04593, 0.04267, 1.225, 9.81   # ball (kg, m), air (kg/m^3), gravity
AREA = math.pi * DIAM**2 / 4
MPH, YD = 0.44704, 0.9144                            # mph -> m/s, yard -> m
R_DRY, R_VAPOUR = 287.058, 461.495                   # gas constants of dry air, water vapour (J/(kg K))
KELVIN, HPA = 273.15, 100.0                          # deg C -> K offset, hPa -> Pa

aero = pd.read_excel(DATA, sheet_name="aero_coefficients")
aero = aero[aero.ball == "prior_art"].groupby("spin_ratio")[["lift_coefficient", "drag_coefficient"]].mean()
SR, CL, CD = aero.index.to_numpy(), aero.lift_coefficient.to_numpy(), aero.drag_coefficient.to_numpy()
clubs = pd.read_excel(DATA, sheet_name="tour_clubs_2019").set_index("club")


def air_density(temp_c, pressure_hpa, humidity_pct):
    """Density of humid air (kg/m^3): the ideal gas law for the dry air plus the water vapour,
        rho = p_dry / (R_DRY T) + p_vapour / (R_VAPOUR T).
    The vapour pressure is humidity x saturation pressure (Tetens' formula, in Pa).
    Water vapour is lighter than air (18 vs 29 g/mol), so humid air is THINNER than dry air."""
    t = temp_c + KELVIN
    p = pressure_hpa * HPA
    saturation = 610.78 * np.exp(17.27 * temp_c / (temp_c + 237.3))
    p_vapour = humidity_pct / 100 * saturation
    return (p - p_vapour) / (R_DRY * t) + p_vapour / (R_VAPOUR * t)


def trajectory(speed_mph, launch_deg, rpm, tilt_deg=0.0, wind_mph=(0.0, 0.0), rho=RHO, air=True, dt=0.002):
    """Step the ball through the air; return its path as three arrays in yards:
    right of the line, down the line, and height. The last point is where it lands.

    tilt_deg: spin-axis tilt. Positive tilts the lift to the right, so the ball curves right
              (a fade for a right-handed golfer); negative curves left (a draw).
    wind_mph: (right, forward) wind velocity. (5, 0) blows left-to-right at 5 mph;
              (0, -10) is a 10 mph headwind. Same wind at every height (an assumption).
    rho:      air density (kg/m^3); see air_density().
    """
    v = speed_mph * MPH
    launch = math.radians(launch_deg)
    vx, vy, vz = 0.0, v * math.cos(launch), v * math.sin(launch)
    x = y = z = 0.0
    wx, wy = wind_mph[0] * MPH, wind_mph[1] * MPH
    tilt = math.radians(tilt_deg)
    kx, kz = math.cos(tilt), -math.sin(tilt)         # unit spin axis (kx, 0, kz)
    w = rpm * 2 * math.pi / 60
    path = [(x, y, z)]
    while z >= 0:
        ax, ay, az = 0.0, 0.0, -G
        if air:
            ux, uy, uz = vx - wx, vy - wy, vz        # velocity relative to the air
            s = math.sqrt(ux * ux + uy * uy + uz * uz)
            sr = w * DIAM / 2 / s
            cl, cd = np.interp(sr, SR, CL), np.interp(sr, SR, CD)
            q = 0.5 * rho * AREA * s * s / MASS      # (force per unit coefficient) / mass
            # lift direction: spin axis x relative velocity = (-kz*uy, kz*ux - kx*uz, kx*uy)
            lx, ly, lz = -kz * uy, kz * ux - kx * uz, kx * uy
            n = math.sqrt(lx * lx + ly * ly + lz * lz)
            ax += q * (cl * lx / n - cd * ux / s)
            ay += q * (cl * ly / n - cd * uy / s)
            az += q * (cl * lz / n - cd * uz / s)
        vx, vy, vz = vx + ax * dt, vy + ay * dt, vz + az * dt
        x, y, z = x + vx * dt, y + vy * dt, z + vz * dt
        w *= 1 - 0.04 * dt                           # spin decays about 4% per second
        path.append((x, y, z))
    return np.array(path).T / YD


def landing(speed_mph, launch_deg, rpm, tilt_deg=0.0, wind_mph=(0.0, 0.0), rho=RHO, air=True, dt=0.002):
    """Where the ball lands: (yards right, yards forward). The last point of trajectory()."""
    xs, ys, _ = trajectory(speed_mph, launch_deg, rpm, tilt_deg, wind_mph, rho, air, dt)
    return xs[-1], ys[-1]


def landings(speeds_mph, launch_deg, rpm, tilt_deg=0.0, wind_mph=(0.0, 0.0), rho=RHO, dt=0.002):
    """Landing spots for MANY ball speeds at once: (yards right, yards forward) arrays.

    Same physics and time steps as trajectory(), but every variable is an array with one
    entry per ball, so numpy updates all the balls in one step instead of one Python loop
    per ball. `flying` marks the balls still in the air; a ball that lands stops moving."""
    v = np.asarray(speeds_mph, dtype=float) * MPH
    launch = math.radians(launch_deg)
    vx, vy, vz = np.zeros_like(v), v * math.cos(launch), v * math.sin(launch)
    x, y, z = np.zeros_like(v), np.zeros_like(v), np.zeros_like(v)
    wx, wy = wind_mph[0] * MPH, wind_mph[1] * MPH
    tilt = math.radians(tilt_deg)
    kx, kz = math.cos(tilt), -math.sin(tilt)
    w = rpm * 2 * math.pi / 60
    flying = np.ones(v.shape, dtype=bool)
    while flying.any():
        f = flying                                   # update only the balls still in the air
        ux, uy, uz = vx[f] - wx, vy[f] - wy, vz[f]
        s = np.sqrt(ux * ux + uy * uy + uz * uz)
        sr = w * DIAM / 2 / s
        cl, cd = np.interp(sr, SR, CL), np.interp(sr, SR, CD)
        q = 0.5 * rho * AREA * s * s / MASS
        lx, ly, lz = -kz * uy, kz * ux - kx * uz, kx * uy
        n = np.sqrt(lx * lx + ly * ly + lz * lz)
        vx[f] += q * (cl * lx / n - cd * ux / s) * dt
        vy[f] += q * (cl * ly / n - cd * uy / s) * dt
        vz[f] += (q * (cl * lz / n - cd * uz / s) - G) * dt
        x[f] += vx[f] * dt
        y[f] += vy[f] * dt
        z[f] += vz[f] * dt
        w *= 1 - 0.04 * dt                           # same spin for every ball (same club)
        flying = z >= 0
    return x / YD, y / YD


def carry_yards(speed_mph, launch_deg, rpm, rho=RHO, air=True, dt=0.002):
    """Carry (yards down the line) of a straight shot in still air."""
    return landing(speed_mph, launch_deg, rpm, rho=rho, air=air, dt=dt)[1]


def carry_curve(launch_deg, rpm, speeds, rho=RHO):
    """Carry (yards) at each ball speed in `speeds`, for one launch angle and spin."""
    return np.array([carry_yards(s, launch_deg, rpm, rho) for s in speeds])


def speed_for_carry(target_yards, speeds, carries):
    """Ball speed whose carry is target_yards. Needs carries to increase with speed."""
    return np.interp(target_yards, carries, speeds)
