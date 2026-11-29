"""Course: real South Park holes, traced from the NAIP aerial photo.

Each hole is turned into the same kind of dict scoring.py already uses, in yards with
x = right of the tee-to-green line and y = down the line from the tee:
    {"pin": (0, d), "green_radius": r, "water_x": w, "bunkers": [polygon, ...], "par": p}
Par 4s also get "trees" (polygons) and "fairway" (one polygon).

How a hole is traced (see TRACING):
  - Green: a circle fitted by eye on the photo (its colour is too close to the fringe).
  - Tee: walk back along the hole's OpenStreetMap centreline (which bends on doglegs) from
    the green centre, by the scorecard (white tee) distance. The map's own tee point can be a
    different tee box (hole 8's is 10 yd behind; hole 15's line starts at a back tee and
    bends, so we start from the bend).
  - Bunkers: pixels that are bright and beige (sand). Holes 6/8/18: inside a hand-drawn
    boundary that keeps out the cart paths (also pale). The other holes (auto_bunkers): sand
    blobs near the centreline, told apart from paths by shape (see MIN_BUNKER_WIDTH): paths
    are thin and long, bunkers wide or short. Average width = 2 x area / perimeter. Grey
    roads are left out by asking sand to be beige (red clearly above blue).
  - Trees (par 4s): the darkest pixels after blurring (canopy and shade), within TREE_CORRIDOR
    yards of the centreline.
  - Fairway (par 4s and 5s): its edges don't show in the photo, so it is an ASSUMED band
    FAIRWAY_WIDTH wide along the (bent) centreline, from FAIRWAY_START yards to the green.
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
# Automatic bunkers: cart paths are 2.2-2.7 m wide and 57-131 m long; bunkers 3-6 m wide (pot
# bunkers can be narrower but are short); roads and car parks are huge. Keep a sand blob if
# it is at least MIN_BUNKER_WIDTH wide OR shorter than POT_BUNKER, and shorter than
# MAX_BUNKER_LENGTH and smaller than MAX_BUNKER_M2.
MIN_BUNKER_WIDTH, POT_BUNKER, MAX_BUNKER_LENGTH, MAX_BUNKER_M2 = 3.0, 20.0, 70.0, 1000.0   # metres
AUTO_MIN_BUNKER_M2 = 25.0                            # smaller automatic blobs are mostly path fragments
# Check: on hole 6 (traced by hand) the automatic method finds 380/95/74/66 m^2 vs 387/77/74 by hand.
OSM = "data/south_park_osm_export.geojson"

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
# The other par 4s and 5s: green centre = OSM green point + green_offset (pixels), radius =
# the equal-area circle of the oval seen on the photo (pixels); bunkers found automatically.
for _n, _par, _off, _r in [(1, 4, (-8.1, 4.1), 28.4), (2, 4, (3.2, 0.9), 20.2), (3, 5, (6.3, -0.5), 20.5),
                           (4, 4, (1.4, -2.3), 22.0), (5, 5, (0.5, 0.9), 19.4), (7, 4, (1.8, -2.3), 20.8),
                           (9, 4, (-3.2, -1.4), 21.5), (10, 5, (0.9, -0.5), 21.5), (11, 4, (-2.7, 0.9), 19.8),
                           (12, 4, (-0.5, -2.3), 21.7), (14, 4, (-1.4, 0.0), 22.6), (16, 4, (-1.4, 0.9), 25.3),
                           (17, 5, (-1.4, -0.5), 22.0)]:
    TRACING[_n] = {"green_offset": _off, "green_radius": _r, "par": _par, "auto_bunkers": True}


def osm_line(number):
    """The hole's OpenStreetMap centreline, tee to green, as (lon, lat) points."""
    with open(OSM) as f:
        for feature in json.load(f)["features"]:
            if feature["properties"].get("name") == f"18 Hole Course - {number}":
                return feature["geometry"]["coordinates"]
    raise KeyError(number)


# OSM green end of each centreline (lon, lat): a check on the traced green centre.
OSM_GREEN = {n: tuple(osm_line(n)[-1]) for n in TRACING}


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


def green_centre(number):
    """Traced green centre (photo pixels)."""
    spec = TRACING[number]
    if "green_centre" in spec:
        return np.array(spec["green_centre"])
    x, y = utm17(*osm_line(number)[-1])
    return np.array([(x - PHOTO_X0) / PIXEL_M, (PHOTO_Y0 - y) / PIXEL_M]) + spec["green_offset"]


def centreline(number):
    """UTM points of the centreline from the tee to the green centre. Walks back from the
    green along the OSM line by the scorecard distance; if the line is shorter, its first
    segment is extended backwards."""
    spec = TRACING[number]
    if "line_start" in spec:                         # par 3s and hole 18: one straight segment
        pts = [utm17(*spec["line_start"])]
    else:
        pts = [utm17(*p) for p in osm_line(number)[:-1]]
    pts = np.array(pts + [pixel_to_utm([green_centre(number)])[0]])[::-1]   # green first
    left = scorecard_yards(number) * YD
    path = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        seg = np.linalg.norm(b - a)
        if seg >= left:
            path.append(a + (b - a) / seg * left)
            return np.array(path[::-1])
        path.append(b)
        left -= seg
    a, b = pts[-2], pts[-1]
    path[-1] = b + (b - a) / np.linalg.norm(b - a) * left
    return np.array(path[::-1])


def tee_position(number):
    """UTM of the tee: the start of centreline()."""
    return centreline(number)[0]


def distance_to_line(points, line):
    """Shortest distance from each point to a polyline (same units)."""
    best = np.full(len(points), np.inf)
    for a, b in zip(line[:-1], line[1:]):
        t = np.clip(((points - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
        best = np.minimum(best, np.linalg.norm(points - (a + t[:, None] * (b - a)), axis=1))
    return best


def band(line, start, end, width, step=5.0):
    """Polygon of a band `width` wide along a polyline, from path distance start to end."""
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)]
    at = np.arange(start, end, step).tolist() + [end]
    centre = np.column_stack([np.interp(at, s, line[:, 0]), np.interp(at, s, line[:, 1])])
    i = np.clip(np.searchsorted(s, at, side="right") - 1, 0, len(seg) - 1)
    direction = (line[i + 1] - line[i]) / seg[i][:, None]
    normal = np.column_stack([direction[:, 1], -direction[:, 0]])     # to the right
    return np.vstack([centre - normal * width / 2, (centre + normal * width / 2)[::-1]])


def corridor_box(line_utm, pad_yd):
    """Photo-pixel box (c0, r0, c1, r1) around a UTM polyline, padded by pad_yd."""
    cols = (line_utm[:, 0] - PHOTO_X0) / PIXEL_M
    rows = (PHOTO_Y0 - line_utm[:, 1]) / PIXEL_M
    pad = pad_yd * YD / PIXEL_M
    return int(cols.min() - pad), int(rows.min() - pad), int(cols.max() + pad), int(rows.max() + pad)


def auto_bunkers(line_utm):
    """Outlines (photo pixels) of wide, beige sand blobs near the centreline."""
    c0, r0, c1, r1 = corridor_box(line_utm, TREE_CORRIDOR)
    rgb = np.asarray(Image.open(PHOTO))[r0:r1, c0:c1]
    sand = find_sand(rgb) & (rgb[..., 0].astype(float) - rgb[..., 2] > 15)
    keep = []
    for line in contourpy.contour_generator(z=sand.astype(float)).lines(0.5):
        m = line * PIXEL_M                                # metres
        area = polygon_area(m)
        perimeter = np.linalg.norm(np.diff(np.vstack([m, m[:1]]), axis=0), axis=1).sum()
        length = np.max(np.linalg.norm(m[:, None, ::1] - m[None, :, ::1], axis=2)) if len(m) < 2000 else np.inf
        wide_or_short = 2 * area / perimeter >= MIN_BUNKER_WIDTH or length < POT_BUNKER
        if AUTO_MIN_BUNKER_M2 <= area <= MAX_BUNKER_M2 and length < MAX_BUNKER_LENGTH and wide_or_short:
            keep.append(line + [c0, r0])
    return keep


def trace_bunkers(spec, line_utm=None):
    """Outlines (photo pixels) of the sand blobs inside the hand-drawn boundary (or found
    automatically, see auto_bunkers)."""
    if spec.get("auto_bunkers"):
        return auto_bunkers(line_utm)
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


def trace_trees(line_utm):
    """Tree outlines (photo pixels): dark blobs in a box around the centreline."""
    c0, r0, c1, r1 = corridor_box(line_utm, TREE_CORRIDOR + 40)
    photo = Image.open(PHOTO).crop((c0, r0, c1, r1)).convert("L").filter(ImageFilter.GaussianBlur(TREE_BLUR))
    dark = np.asarray(photo).astype(float) < TREE_DARKNESS
    return [line + [c0, r0] for line in contourpy.contour_generator(z=dark.astype(float)).lines(0.5)]


def trace(number):
    """Trace one hole from the photo; returns its hole dict (lists, ready for JSON)."""
    spec = TRACING[number]
    line_utm = centreline(number)
    tee, green = line_utm[0], line_utm[-1]
    line = to_hole(line_utm, tee, green)                   # centreline in hole yards
    bunkers = []
    for outline in trace_bunkers(spec, line_utm):
        poly = to_hole(pixel_to_utm(outline), tee, green)
        near = distance_to_line(poly, line).min() < TREE_CORRIDOR
        if near and polygon_area(poly) * YD**2 >= MIN_BUNKER_M2:
            bunkers.append(np.round(poly, 2).tolist())
    pin_y = float(np.linalg.norm(green - tee)) / YD
    radius = spec["green_radius"] * PIXEL_M / YD
    hole = {"pin": [0.0, round(pin_y, 2)], "green_radius": round(radius, 2),
            "water_x": None,                               # no water on the traced holes yet
            "bunkers": bunkers, "par": spec.get("par", 3)}
    if hole["par"] > 3:
        trees = []
        for outline in trace_trees(line_utm):
            poly = to_hole(pixel_to_utm(outline), tee, green)
            near = distance_to_line(poly, line).min() < TREE_CORRIDOR
            if near and polygon_area(poly) * YD**2 >= MIN_TREE_M2:
                trees.append(np.round(poly, 1).tolist())
        length = np.linalg.norm(np.diff(line, axis=0), axis=1).sum()
        hole["trees"] = trees
        hole["fairway"] = np.round(band(line, FAIRWAY_START, length - radius, FAIRWAY_WIDTH), 2).tolist()
        hole["centreline"] = np.round(line, 2).tolist()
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
        hole["centreline"] = np.array(h["centreline"])
    return hole


if __name__ == "__main__":
    shapes = {str(n): trace(n) for n in TRACING}
    with open(SHAPES, "w") as f:
        json.dump(shapes, f)
    for n, h in shapes.items():
        d, r = h["pin"][1], h["green_radius"]
        off = math.dist(utm17(*OSM_GREEN[int(n)]), pixel_to_utm([green_centre(int(n))])[0]) / YD
        print(f"Hole {n} (par {h['par']}): {d:.0f} yd to the middle, green depth {2 * r:.1f} yd, "
              f"{len(h['bunkers'])} bunkers, {len(h.get('trees', []))} trees, "
              f"OSM green point {off:.1f} yd from the green centre")
    print(f"Saved {SHAPES}")
