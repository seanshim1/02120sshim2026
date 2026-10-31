# NOAA NCEI Global Hourly (ISD) observations, Allegheny County Airport (KAGC)

- **What it is:** Hourly (plus special) surface observations from station USAF 725205 / WBAN 14762, "ALLEGHENY COUNTY AIRPORT", KAGC, lat 40.355, lon -79.921, elev 379.2 m (from https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv). About 7.5 km NE of the course.
- **File:** `kagc_isd_2021_2025.csv` (7,801,596 bytes, 59,953 data rows). Requested 2021-01-01..2025-12-31; **records end 2025-08-25T11:53** (the isd-history file also lists the station's end date as 20250825).
- **Columns (ISD encoded, comma-packed inside quotes):** DATE (UTC), REPORT_TYPE, TMP = air temp deg C x10 + quality flag; DEW = dew point deg C x10; WND = direction deg, dir quality, type code, speed m/s x10, speed quality (999 / 9999 = missing); SLP = sea-level pressure hPa x10; MA1 = altimeter setting hPa x10, quality, station pressure hPa x10, quality; OC1 = wind gust m/s x10 (often empty). Format docs: https://www.ncei.noaa.gov/data/global-hourly/doc/isd-format-document.pdf
- **Download URL:** https://www.ncei.noaa.gov/access/services/data/v1?dataset=global-hourly&stations=72520514762&startDate=2021-01-01&endDate=2025-12-31T23:59:59&dataTypes=TMP,DEW,WND,SLP,MA1,OC1&format=csv
- **Date downloaded:** 2026-10-29
- **Account / API key / application needed:** No (NCEI Access Data Service, no token).
- **License / terms:** US Government (NOAA) data; NCEI distributes US station data without use restrictions (WMO Resolution 40 restrictions apply only to some non-US data). Not re-checked on a terms page this session.
- **Verified:** yes. Sample row: `"72520514762","2021-01-01T01:53:00",...,"-0028,5"(dew -2.8 C),"10278,5,09815,5"(station pressure 981.5 hPa),,"10296,5","+0000,5"(0.0 C),"060,5,N,0015,5"(060 deg, 1.5 m/s)`. Over all rows: temp -20.6 .. 35.6 C (mean 11.7), mean wind 3.33 m/s, max 21.1 m/s.
- **Caveats:** needs decoding/scaling; includes duplicate FM-15/FM-16 reports at some hours; airport (open, ~379 m) not the course; ends Aug 2025. The bulk-file path in the brief (`https://www.ncei.noaa.gov/data/global-hourly/access/2024/72520514762.csv`) returned `HTTP 301` redirect to an AWS S3 index page; the S3 file `https://noaa-global-hourly-pds.s3.amazonaws.com/2024/72520514762.csv` works (7.2 MB for one year, all ~90 columns) but was not kept — the Access Service subset above is smaller.

## Re-run
```
curl -sS -o kagc_isd_2021_2025.csv "https://www.ncei.noaa.gov/access/services/data/v1?dataset=global-hourly&stations=72520514762&startDate=2021-01-01&endDate=2025-12-31T23:59:59&dataTypes=TMP,DEW,WND,SLP,MA1,OC1&format=csv"
```
