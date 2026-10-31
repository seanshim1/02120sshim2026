# R&A / USGA "A Review of Driving Distance – 2023" (PDF)

- **What it is:** Annual R&A/USGA driving-distance report (29 pages, data as of 14-12-2023). Mostly pro-tour data, but **Table 6** gives UK male amateur "club" golfer driving distance by CONGU handicap band (2019, final year of that survey), and Figures 15-17 show 1996-2019 trends by handicap.
- **File:** `2023_Distance_Report.pdf` (2,141,371 bytes)
- **Download URL:** https://assets.randa.org/c42c7bf4-dca7-00ea-4f2e-373223f80f76/1a6cb987-5a90-4dcf-b7a3-13fb2e385deb/2023%20Distance%20Report.pdf (linked from https://www.randa.org/distance-insights)
- **Date downloaded:** 2026-10-29
- **Account / API key / application needed:** No.
- **License / terms:** No license statement in the PDF; publicly posted by The R&A. Treat as copyrighted (R&A/USGA) — cite, quote numbers, don't redistribute beyond course use.
- **Verified:** yes (text extracted with pypdf). Table 6, 2019 amateurs (mean drive distance, yds +/- SE): HCP <6: 239.2 +/- 2.7; 6-12: 219.8 +/- 1.8; 13-20: 200.0 +/- 2.5; 21+: 176.6 +/- 6.8; overall 215.6 +/- 1.4 (n = 207 / 499 / 375 / 60 / 1141 shots; driver usage 84.5 / 88.6 / 89.3 / 96.7 / 88.2 %).
- **Caveats:** Driving distance only (total distance incl. roll, measured on course), UK venues, 2019 sample; no launch/spin, no dispersion, no iron data. Numbers are in a PDF table, must be hand-entered.

## Re-run
```
curl -sSL -o 2023_Distance_Report.pdf "https://assets.randa.org/c42c7bf4-dca7-00ea-4f2e-373223f80f76/1a6cb987-5a90-4dcf-b7a3-13fb2e385deb/2023%20Distance%20Report.pdf"
```
