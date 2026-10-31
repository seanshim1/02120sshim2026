# USDA NAIP orthoimagery (via USGS The National Map), South Park Golf Course

- **What it is:** Natural-color aerial orthophoto, NAIP 2022 (source tiles m_4007941_nw_17_060_20220509 / m_4008048_ne_17_060_20220509, acquired 2022-05-09, 0.6 m, USDA-FSA-APFO), clipped to the course bbox + ~0.001 deg buffer and reprojected to UTM 17N (EPSG:32617). 2360 x 2790 px, ~0.602 m/pixel. Suitable for tracing green/fairway/bunker/tree polygons (all clearly visible).
- **Files:** `south_park_naip_0p6m.jpg` (1,613,809 bytes); `south_park_naip_0p6m.jgw` (world file I wrote from the server-reported extent; pixel 0.6019253 m; upper-left pixel center 584196.171, 4465136.498, EPSG:32617); `export_metadata.json` (server extent: xmin 584195.870, ymin 4463457.428, xmax 585616.413, ymax 4465136.799).
- **Download URL:** https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer/exportImage?bbox=-80.00882,40.31740,-79.99232,40.33238&bboxSR=4326&imageSR=32617&size=2360,2790&format=jpg&compressionQuality=85&bandIds=0,1,2&f=image
- **Date downloaded:** 2026-10-29
- **Account / API key / application needed:** No.
- **License / terms:** Service description: "The National Map Downloader application allows free downloads of public domain, NAIP ... orthoimagery". NAIP is a USDA-FSA product in the US public domain; credit "USDA FSA NAIP, via USGS The National Map".
- **Verified:** yes — opened with PIL: 2790x2360x3, mean RGB (122, 132, 96), 0% black/nodata pixels; visually inspected: fairways, greens, bunkers, cart paths and clubhouse are clearly visible. Acquisition date from the ImageServer `identify` call at (40.3249, -80.0006).
- **Caveats:** JPEG (lossy, q=85); 2022 leaf-on spring imagery; projected coordinates (UTM 17N), not lat/lon. JPEG has no embedded georeference — use the .jgw.

## Re-run
```
Q="bbox=-80.00882,40.31740,-79.99232,40.33238&bboxSR=4326&imageSR=32617&size=2360,2790&format=jpg&compressionQuality=85&bandIds=0,1,2"
curl -sS -o south_park_naip_0p6m.jpg "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer/exportImage?${Q}&f=image"
curl -sS -o export_metadata.json "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer/exportImage?${Q}&f=json"
```
