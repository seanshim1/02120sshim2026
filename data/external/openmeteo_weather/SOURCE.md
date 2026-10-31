# Open-Meteo historical weather, South Park Golf Course (hourly, 2021-2025)

- **What it is:** Hourly modeled weather (reanalysis, ERA5 / ERA5-Land "best match" from Open-Meteo's Historical Weather API) for the grid cell containing South Park Golf Course. NOT a station observation. Open-Meteo snapped the request (40.3249, -80.0006) to grid point lat 40.31634, lon -80.0, grid elevation 352 m.
- **Variables:** temperature_2m (deg F), relative_humidity_2m (%), surface_pressure (hPa), wind_speed_10m (mph), wind_direction_10m (deg), wind_gusts_10m (mph). Times are local (America/New_York).
- **File:** `open_meteo_south_park_hourly_2021_2025.csv` (1,918,878 bytes). First 2 lines are location metadata, line 3 blank, line 4 header, then 43,824 hourly rows (2021-01-01T00:00 .. 2025-12-31T23:00).
- **Download URL:** https://archive-api.open-meteo.com/v1/archive?latitude=40.3249&longitude=-80.0006&start_date=2021-01-01&end_date=2025-12-31&hourly=temperature_2m,relative_humidity_2m,surface_pressure,wind_speed_10m,wind_direction_10m,wind_gusts_10m&timezone=America%2FNew_York&wind_speed_unit=mph&temperature_unit=fahrenheit&format=csv
- **Date downloaded:** 2026-10-29
- **Account / API key / application needed:** No.
- **License / terms (from https://open-meteo.com/en/terms):** "The data obtained through the API is provided under the terms of the CC-BY 4.0 licence." Free API is for non-commercial use only; limit < 10,000 calls/day. Attribute "Weather data by Open-Meteo.com" (underlying reanalysis: Copernicus ERA5 / ECMWF).
- **Verified:** yes. Sample rows: `2021-01-01T00:00,27.9,85,986.3,5.9,53,9.8`; `2025-12-31T23:00,30.0,87,962.9,14.7,238,29.3`. Over all rows: temp -13.5 .. 95.3 F (mean 53.2), wind speed mean 6.7 mph (max 25.5), surface pressure 942.5 .. 998.6 hPa, no missing temperatures.
- **Caveats:** Reanalysis grid (~9-25 km) smooths local terrain; hourly mean 10 m wind, not wind at ball-flight height on a specific hole.

## Re-run
```
curl -sS -o open_meteo_south_park_hourly_2021_2025.csv "https://archive-api.open-meteo.com/v1/archive?latitude=40.3249&longitude=-80.0006&start_date=2021-01-01&end_date=2025-12-31&hourly=temperature_2m,relative_humidity_2m,surface_pressure,wind_speed_10m,wind_direction_10m,wind_gusts_10m&timezone=America%2FNew_York&wind_speed_unit=mph&temperature_unit=fahrenheit&format=csv"
```
