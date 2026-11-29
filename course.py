"""Course: real South Park holes, traced from the NAIP aerial photo.

Each hole is turned into the same kind of dict scoring.py already uses, in yards with
x = right of the tee-to-green line and y = down the line from the tee:
    {"pin": (0, d), "green_radius": r, "water_x": w, "bunkers": [polygon, ...]}

How a hole is traced (see TRACING):
  - Tee: the start of the hole's OpenStreetMap centreline (lat/lon, converted to UTM metres).
  - Green: a circle fitted by eye on the photo (its colour is too close to the fringe).
  - Bunkers: pixels that are bright and beige (sand), inside a hand-drawn boundary that
    keeps out the cart paths (also pale). Each sand blob's outline becomes a polygon.
Run `python course.py` to re-trace and rewrite data/south_park_shapes.json; the rest of the
code only reads that file. Yardages are checked against the 18Birdies markers, but nothing
is traced from those screenshots (Google's imagery terms).

The photo is USDA NAIP 2022 (public domain), in UTM zone 17N; see its SOURCE.md.
"""
import json
import math
import numpy as np
import contourpy
from matplotlib.path import Path
from PIL import Image

PHOTO = "data/external/naip_imagery/south_park_naip_0p6m.jpg"
SHAPES = "data/south_park_shapes.json"
PIXEL_M = 0.6019253                                  # metres per photo pixel (from the .jgw file)
PHOTO_X0, PHOTO_Y0 = 584196.171, 4465136.498         # UTM of the top-left pixel's centre (.jgw)
YD = 0.9144                                          # yard -> metres
MIN_BUNKER_M2 = 4.0                                  # smaller sand blobs are noise

# Hand-made inputs, all in photo pixels (column, row). Tee = OSM centreline start (lon, lat).
TRACING = {
    6: {"tee": (-80.0008753, 40.3218421),
        "green_centre": (1347.2, 1763.7), "green_radius": 19.2,
        "boundary": [(1305, 1711), (1380, 1711), (1392, 1726), (1395, 1744), (1393, 1769),
                     (1387, 1787), (1380, 1797), (1370, 1804), (1305, 1804)]},
}


def utm17(lon, lat):
    """WGS84 longitude/latitude (degrees) -> UTM zone 17N easting, northing (metres).
    The standard transverse Mercator series (Snyder 1987, USGS Professional Paper 1395)."""
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996       # WGS84 ellipsoid, UTM scale
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    phi, lam, lam0 = math.radians(lat), math.radians(lon), math.radians(-81)   # zone 17 centre
    n = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    t, c = math.tan(phi) ** 2, ep2 * math.cos(phi) ** 2
    A = math.cos(phi) * (lam - lam0)
    m = a * ((1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256) * phi
             - (3 * e2 / 8 + 3 * e2**2 / 32 + 45 * e2**3 / 1024) * math.sin(2 * phi)
             + (15 * e2**2 / 256 + 45 * e2**3 / 1024) * math.sin(4 * phi)
             - (35 * e2**3 / 3072) * math.sin(6 * phi))
    x = k0 * n * (A + (1 - t + c) * A**3 / 6 + (5 - 18 * t + t * t + 72 * c - 58 * ep2) * A**5 / 120) + 500000
    y = k0 * (m + n * math.tan(phi) * (A * A / 2 + (5 - t + 9 * c + 4 * c * c) * A**4 / 24
                                       + (61 - 58 * t + t * t + 600 * c - 330 * ep2) * A**6 / 720))
    return x, y


def pixel_to_utm(pixels):
    """Photo pixels (column, row) -> UTM metres. Rows count DOWN, northing counts up."""
    p = np.asarray(pixels, dtype=float)
    return np.column_stack([PHOTO_X0 + p[:, 0] * PIXEL_M, PHOTO_Y0 - p[:, 1] * PIXEL_M])


def to_hole(utm, tee, green):
    """UTM metres -> hole yards: x = right of the tee-to-green line, y = down the line."""
    forward = (np.asarray(green) - tee) / np.linalg.norm(np.asarray(green) - tee)
    right = np.array([forward[1], -forward[0]])            # forward turned 90 deg clockwise
    rel = np.asarray(utm) - tee
    return np.column_stack([rel @ right, rel @ forward]) / YD


def find_sand(rgb):
    """True where a pixel looks like sand: bright, with some blue, and not greener than red."""
    r, g, b = (rgb[..., i].astype(float) for i in range(3))
    return (r > 150) & (b > 120) & (r >= g - 10)


def polygon_area(poly):
    """Area of a polygon (same units squared), by the shoelace formula."""
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))


def trace(number):
    """Trace one hole from the photo; returns its hole dict (lists, ready for JSON)."""
    spec = TRACING[number]
    photo = np.asarray(Image.open(PHOTO))
    boundary = np.array(spec["boundary"])
    c0, r0 = boundary.min(axis=0)
    c1, r1 = boundary.max(axis=0) + 1
    rows, cols = np.mgrid[r0:r1, c0:c1]
    inside = Path(boundary).contains_points(np.column_stack([cols.ravel(), rows.ravel()]))
    sand = find_sand(photo[r0:r1, c0:c1]) & inside.reshape(rows.shape)
    outlines = contourpy.contour_generator(z=sand.astype(float)).lines(0.5)

    tee = np.array(utm17(*spec["tee"]))
    green = pixel_to_utm([spec["green_centre"]])[0]
    bunkers = []
    for line in outlines:
        poly = to_hole(pixel_to_utm(line + [c0, r0]), tee, green)
        if polygon_area(poly) * YD**2 >= MIN_BUNKER_M2:
            bunkers.append(np.round(poly, 2).tolist())
    return {"pin": [0.0, round(float(np.linalg.norm(green - tee)) / YD, 2)],
            "green_radius": round(spec["green_radius"] * PIXEL_M / YD, 2),
            "water_x": None,                               # no water on the traced holes yet
            "bunkers": bunkers}


def load(number):
    """Hole dict for scoring.py, read from data/south_park_shapes.json."""
    with open(SHAPES) as f:
        h = json.load(f)[str(number)]
    return {"pin": np.array(h["pin"]), "green_radius": h["green_radius"],
            "water_x": np.inf if h["water_x"] is None else h["water_x"],
            "bunkers": [np.array(b) for b in h["bunkers"]]}


if __name__ == "__main__":
    shapes = {str(n): trace(n) for n in TRACING}
    with open(SHAPES, "w") as f:
        json.dump(shapes, f)
    for n, h in shapes.items():
        d, r = h["pin"][1], h["green_radius"]
        print(f"Hole {n}: green front {d - r:.1f} / middle {d:.1f} / back {d + r:.1f} yd, "
              f"{len(h['bunkers'])} bunkers")
    print(f"Saved {SHAPES}")
