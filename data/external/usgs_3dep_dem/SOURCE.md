# USGS 3DEP bare-earth DEM, South Park Golf Course (~1 m)

- **What it is:** Bare-earth elevation (meters, NAVD88) from the USGS 3D Elevation Program dynamic ImageServer, clipped to the course bbox plus ~0.001 deg buffer (lon -80.00882..-79.99232, lat 40.31740..40.33238), reprojected to WGS84 / UTM zone 17N (EPSG:32617), 1400 x 1670 px, pixel 1.0147 m, Float32 GeoTIFF (georeferencing tags embedded).
- **Files:**
  - `south_park_3dep_dem_1m.tif` (10,094,896 bytes). Extent (from `export_metadata.json`): xmin 584195.870, ymin 4463449.861, xmax 585616.413, ymax 4465144.366 (EPSG:32617).
  - `export_metadata.json` (same request with f=json; gives extent).
  - `epqs_point_check.jsonl` — USGS EPQS point elevations (3 points) for cross-check.
  - `open_meteo_elevation_check.json` — Open-Meteo elevation API (Copernicus 90 m DEM) for the same 3 points.
- **Download URL:** https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox=-80.00882,40.31740,-79.99232,40.33238&bboxSR=4326&imageSR=32617&size=1400,1670&format=tiff&pixelType=F32&noDataInterpretation=esriNoDataMatchAny&interpolation=RSP_BilinearInterpolation&f=image
- **Date downloaded:** 2026-10-29
- **Account / API key / application needed:** No.
- **License / terms:** USGS / The National Map data is US public domain (service copyright text: "USGS National Map 3D Elevation Program (3DEP)"). Credit USGS 3DEP.
- **Verified:** yes (opened with PIL/numpy). Whole clip: 305.98 .. 372.78 m, mean 343.70 m, no nodata. **Inside the exact hole bbox: 306.9 .. 372.8 m (1007 .. 1223 ft), i.e. ~66 m / ~216 ft of relief.**
  Cross-check at 3 points (DEM pixel / EPQS / Open-Meteo 90 m):
  - (40.31840, -80.00782): 310.34 / 310.32 / 316 m
  - (40.33138, -79.99332): 334.48 / 334.49 / 339 m
  - (40.32490, -80.00060): 353.83 / 353.82 / 352 m
  EPQS reports `"resolution":1` (1 m lidar source).
- **Caveats:** Bilinear resampling from the native 1 m product; bare-earth (trees/buildings removed). Pixel row/col to UTM: x = 584195.870 + (col+0.5)*1.014674, y = 4465144.366 - (row+0.5)*1.014674.

## Re-run
```
curl -sS -o south_park_3dep_dem_1m.tif "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox=-80.00882,40.31740,-79.99232,40.33238&bboxSR=4326&imageSR=32617&size=1400,1670&format=tiff&pixelType=F32&noDataInterpretation=esriNoDataMatchAny&interpolation=RSP_BilinearInterpolation&f=image"
curl -sS -o export_metadata.json "<same URL with f=json instead of f=image>"
for u in "x=-80.00782&y=40.31840" "x=-79.99332&y=40.33138" "x=-80.0006&y=40.3249"; do curl -sS "https://epqs.nationalmap.gov/v1/json?${u}&wkid=4326&units=Meters&includeDate=false"; echo; done > epqs_point_check.jsonl
curl -sS -o open_meteo_elevation_check.json "https://api.open-meteo.com/v1/elevation?latitude=40.31840,40.33138,40.3249&longitude=-80.00782,-79.99332,-80.0006"
```
