"""Course: real South Park holes, traced from the NAIP aerial photo.

Each hole is turned into the same kind of dict scoring.py already uses, in yards with
x = right of the tee-to-green line and y = down the line from the tee:
    {"pin": (0, d), "green_radius": r, "water_x": w, "bunkers": [polygon, ...], "par": p}
Par 4s also get "trees" (polygons) and "fairway" (one polygon).

How a hole is traced (see TRACING):
  - Green: a circle fitted by eye on the photo (its colour is too close to the fringe).
  - Tee: on the hole's OpenStreetMap centreline, at the scorecard (white tee) distance from
    the green centre. The map's own tee point can be a different tee box (hole 8's is 10 yd
    behind; hole 15's line starts at a back tee and bends, so we use its last segment).
  - Bunkers: pixels that are bright and beige (sand), inside a hand-drawn boundary that
    keeps out the cart paths (also pale). Each sand blob's outline becomes a polygon.
  - Trees (par 4s): the darkest pixels after blurring (canopy and shade), within TREE_CORRIDOR
    yards of the centreline.
  - Fairway (par 4s): its edges don't show in the photo, so it is an ASSUMED band
    FAIRWAY_WIDTH wide along the centreline, from FAIRWAY_START yards to the green.
  - Oval greens are replaced by the circle with the same area (scoring needs a circle).
Run `python course.py` to re-trace and rewrite data/south_park_shapes.json; the rest of the
code only reads that file. Green depths are checked against the 18Birdies front/back
markers, but nothing is traced from those screenshots (Google's imagery terms). Their
markers are measured from wherever the app's ball icon sits, which is not always the
scorecard tee (hole 13: 37 yd forward), so only back minus front is used.

The photo is USDA NAIP 2022 (public domain), in UTM zone 17N; see its SOURCE.md.
"""
import json
import math
import numpy as np
import contourpy
import pandas as pd
from matplotlib.path import Path
from PIL import Image, ImageFilter

PHOTO = "data/external/naip_imagery/south_park_naip_0p6m.jpg"
SHAPES = "data/south_park_shapes.json"
PIXEL_M = 0.6019253                                  # metres per photo pixel (from the .jgw file)
PHOTO_X0, PHOTO_Y0 = 584196.171, 4465136.498         # UTM of the top-left pixel's centre (.jgw)
YD = 0.9144                                          # yard -> metres
DATA = "data/golf_project_data.xlsx"
MIN_BUNKER_M2 = 4.0                                  # smaller sand blobs are noise
TREE_DARKNESS, TREE_BLUR = 108, 3                    # brightness (0-255) below which a blurred pixel is tree
MIN_TREE_M2 = 20.0                                   # smaller dark blobs are noise
TREE_CORRIDOR = 60                                   # yards either side of the centreline
FAIRWAY_START, FAIRWAY_WIDTH = 100, 30               # yards; an assumption (not visible in the photo)

# Hand-made inputs. green_centre, green_radius and boundary are in photo pixels (column,
# row); boundary is None when the hole has no bunkers. line_start (lon, lat) is the OSM
# centreline point before the green: it only sets the direction of play.
TRACING = {
    6: {"line_start": (-80.0008753, 40.3218421),
        "green_centre": (1347.2, 1763.7), "green_radius": 19.2,
        "boundary": [(1305, 1711), (1380, 1711), (1392, 1726), (1395, 1744), (1393, 1769),
                     (1387, 1787), (1380, 1797), (1370, 1804), (1305, 1804)]},
    8: {"line_start": (-80.0033959, 40.3212052),
        "green_centre": (652.2, 1905.5), "green_radius": 16.2,
        "boundary": [(612, 1911), (657, 1911), (657, 1949), (612, 1949)]},
    13: {"line_start": (-80.0046736, 40.3287905),
         "green_centre": (250.0, 578.0), "green_radius": 19.5, "boundary": None},
    15: {"line_start": (-80.0045442, 40.3297536),        # the bend: the white tee
         "green_centre": (405.7, 371.2), "green_radius": 20.0, "boundary": None},
    # Par 4. Oval green ~32 x 27 yd (48 x 41 px); radius = the equal-area circle (22 px).
    18: {"line_start": (-80.0031207, 40.3250956),
         "green_centre": (1353.0, 1494.0), "green_radius": 22.0,
         "boundary": [(1338, 1506), (1372, 1506), (1372, 1526), (1338, 1526)], "par": 4},
}
# OSM green end of each centreline (lon, lat): a check on the traced green centre.
OSM_GREEN = {6: (-79.9993891, 40.3228721), 8: (-80.0043452, 40.3221488),
             13: (-80.0070861, 40.3293752), 15: (-80.0059841, 40.330487),
             18: (-79.9993059, 40.3243004)}


def scorecard_yards(number):
    """White-tee length of a hole from the south_park_holes sheet."""
    sheet = pd.read_excel(DATA, sheet_name="south_park_holes").set_index("hole")
    return float(sheet.loc[number, "white_tee_yards"])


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


def tee_position(number):
    """UTM of the tee: on the line from the green centre toward the OSM line_start, at the
    scorecard distance."""
    green = pixel_to_utm([TRACING[number]["green_centre"]])[0]
    back = np.array(utm17(*TRACING[number]["line_start"])) - green
    return green + back / np.linalg.norm(back) * scorecard_yards(number) * YD


def trace_bunkers(spec):
    """Outlines (photo pixels) of the sand blobs inside the hand-drawn boundary."""
    if spec["boundary"] is None:
        return []
    photo = np.asarray(Image.open(PHOTO))
    boundary = np.array(spec["boundary"])
    c0, r0 = boundary.min(axis=0)
    c1, r1 = boundary.max(axis=0) + 1
    rows, cols = np.mgrid[r0:r1, c0:c1]
    inside = Path(boundary).contains_points(np.column_stack([cols.ravel(), rows.ravel()]))
    sand = find_sand(photo[r0:r1, c0:c1]) & inside.reshape(rows.shape)
    return [line + [c0, r0] for line in contourpy.contour_generator(z=sand.astype(float)).lines(0.5)]


def trace_trees(tee, green):
    """Tree outlines (photo pixels): dark blobs within TREE_CORRIDOR yards of the line."""
    corner = pixel_to_utm([[0, 0]])[0]
    ends = np.array([tee, green])
    pad = (TREE_CORRIDOR + 40) * YD / PIXEL_M
    cols = (ends[:, 0] - corner[0]) / PIXEL_M
    rows = (corner[1] - ends[:, 1]) / PIXEL_M
    c0, r0 = int(cols.min() - pad), int(rows.min() - pad)
    c1, r1 = int(cols.max() + pad), int(rows.max() + pad)
    photo = Image.open(PHOTO).crop((c0, r0, c1, r1)).convert("L").filter(ImageFilter.GaussianBlur(TREE_BLUR))
    dark = np.asarray(photo).astype(float) < TREE_DARKNESS
    return [line + [c0, r0] for line in contourpy.contour_generator(z=dark.astype(float)).lines(0.5)]


def trace(number):
    """Trace one hole from the photo; returns its hole dict (lists, ready for JSON)."""
    spec = TRACING[number]
    tee = tee_position(number)
    green = pixel_to_utm([spec["green_centre"]])[0]
    bunkers = []
    for line in trace_bunkers(spec):
        poly = to_hole(pixel_to_utm(line), tee, green)
        if polygon_area(poly) * YD**2 >= MIN_BUNKER_M2:
            bunkers.append(np.round(poly, 2).tolist())
    pin_y = float(np.linalg.norm(green - tee)) / YD
    radius = spec["green_radius"] * PIXEL_M / YD
    hole = {"pin": [0.0, round(pin_y, 2)], "green_radius": round(radius, 2),
            "water_x": None,                               # no water on the traced holes yet
            "bunkers": bunkers, "par": spec.get("par", 3)}
    if hole["par"] > 3:
        trees = []
        for line in trace_trees(tee, green):
            poly = to_hole(pixel_to_utm(line), tee, green)
            near = (np.abs(poly[:, 0]) < TREE_CORRIDOR) & (poly[:, 1] > 0) & (poly[:, 1] < pin_y + 40)
            if near.any() and polygon_area(poly) * YD**2 >= MIN_TREE_M2:
                trees.append(np.round(poly, 1).tolist())
        half, front = FAIRWAY_WIDTH / 2, pin_y - radius
        hole["trees"] = trees
        hole["fairway"] = [[-half, FAIRWAY_START], [half, FAIRWAY_START], [half, front], [-half, front]]
    return hole


def load(number):
    """Hole dict for scoring.py, read from data/south_park_shapes.json."""
    with open(SHAPES) as f:
        h = json.load(f)[str(number)]
    hole = {"pin": np.array(h["pin"]), "green_radius": h["green_radius"],
            "water_x": np.inf if h["water_x"] is None else h["water_x"],
            "bunkers": [np.array(b) for b in h["bunkers"]], "par": h.get("par", 3)}
    if "trees" in h:
        hole["trees"] = [np.array(t) for t in h["trees"]]
        hole["fairway"] = np.array(h["fairway"])
    return hole


if __name__ == "__main__":
    shapes = {str(n): trace(n) for n in TRACING}
    with open(SHAPES, "w") as f:
        json.dump(shapes, f)
    for n, h in shapes.items():
        d, r = h["pin"][1], h["green_radius"]
        off = math.dist(utm17(*OSM_GREEN[int(n)]), pixel_to_utm([TRACING[int(n)]["green_centre"]])[0]) / YD
        print(f"Hole {n} (par {h['par']}): {d:.0f} yd to the middle, green depth {2 * r:.1f} yd, "
              f"{len(h['bunkers'])} bunkers, {len(h.get('trees', []))} trees, "
              f"OSM green point {off:.1f} yd from the green centre")
    print(f"Saved {SHAPES}")
