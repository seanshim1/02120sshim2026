# US Patent 6,186,002 B1 (USGA) — measured CD/CL vs Reynolds number and spin ratio

- **Citation:** Lieberman, B. B.; Smits, A. J.; Quintavalla, S. J.; Thomas, F. W.; Winfield, D. "Method for determining coefficients of lift and drag of a golf ball." US Patent 6,186,002 B1, issued 2001-02-13, assignee United States Golf Association.
- **What it is:** The patent's worked example lists measured (indoor test range) data rows for a "TEST_BALL": Reynolds number (x 1e5), spin ratio, CD, CL, plus fitted model coefficients (e.g. Model 1: CD = 0.2183 + 1.7514*SR^2, CL = 0.0632 + 0.9700*SR; Model 3/4 add Re terms; R^2 0.90-0.99). Also cites Smits & Smith (1994) Science and Golf II pp. 340-347.
- **Files:**
  - `US6186002B1_google_patents.html` (518,756 bytes) — Google Patents full-text page.
  - `us6186002_test_ball_cd_cl.csv` (1,412 bytes) — the 43 unique TEST_BALL rows parsed from the HTML (the text lists 55 rows, some repeated; the patent's fit says 42 points, so one row may be a duplicate/variant).
- **Download URL:** https://patents.google.com/patent/US6186002B1/en  (scanned PDF also available: https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6186002 — not kept)
- **Date downloaded:** 2026-10-29
- **Account / API key / application needed:** No.
- **License:** US patent text is public domain (US government publication); Google Patents page is a rendering of it.
- **Verified:** yes. Sample rows (Re x1e5, SR, CD, CL): 0.80654, 0.22082, 0.30604, 0.2819; 1.99766, 0.09176, 0.25389, 0.1644; 1.99051, 0.04233, 0.23247, 0.1204.
- **Caveats:** **Spin ratio range is only 0.042-0.221** — does NOT cover wedge spin ratios (0.3-0.45). One unspecified ball, 1990s. Use only as a second source for the low/mid range.

## Re-run
```
curl -sSL -o US6186002B1_google_patents.html "https://patents.google.com/patent/US6186002B1/en"
# parse rows to CSV (run from outside this folder):
python3 -I -c '
import re,html,csv,sys
t=open(sys.argv[1],encoding="utf-8",errors="ignore").read()
t=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",t)))
rows=re.findall(r"TEST_BALL,? ([0-9.]+) ([0-9.]+) ([0-9.]+) ([0-9.]+)",t)
u=list(dict.fromkeys(rows))
w=csv.writer(open(sys.argv[2],"w",newline="")); w.writerow(["reynolds_number_x1e5","spin_ratio","cd","cl"]); w.writerows(u)
' US6186002B1_google_patents.html us6186002_test_ball_cd_cl.csv
```
