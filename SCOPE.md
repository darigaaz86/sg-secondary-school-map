# Singapore Secondary School × Home Location Map — Scope

## Goal

A Google-Maps-like interactive map of all Singapore secondary schools, annotated with
2026 S1 posting cut-off points (COP), used to evaluate candidate home locations.

## 1. Terminology, pinned down

- **"2026 PSLE marks"** = the **2026 S1 Posting cut-off points**, derived from the
  **2025 PSLE** (results Nov 2025, posting results 19 Dec 2025). 2026's own PSLE
  results do not exist yet (Nov 2026). This is the newest data that exists.
- COPs are **AL aggregate scores, range 4–30, lower is better** (not percentages).
  MOE publishes a **range** per school (first-admitted → last-admitted student);
  the higher number is the cut-off.
- COPs are reported **per posting group**: `IP`, `PG3`, `PG2`, `PG1`, plus separate
  (lower) figures for **affiliated** students at affiliated schools.
- **JCs are excluded.** JC admission is O-Level L1R5, not PSLE. IP schools are the
  JC-track equivalent at Sec 1 and are flagged on the map instead.

## 2. Scope of schools

**All ~148 secondary schools**, with IP schools visually distinguished.

## 3. Data sources — and their real status

| Data | Source | Status |
|---|---|---|
| School names, addresses, postal codes, type, nature, MRT | [data.gov.sg collection 457](https://data.gov.sg/collections/457/view) — "General information of schools" (MOE, official) | ✅ Verified available, clean CSV/API |
| IP / programme flags | data.gov.sg "MOE Programmes" dataset (same collection) | ✅ Available |
| Lat/lng | OneMap geocoding of postal codes, **run once at build time** | ✅ Baked into static JSON — no runtime API key |
| **Cut-off points** | MOE SchoolFinder (`moe.gov.sg/schoolfinder`) | ⚠️ **No public API.** Next.js JS app, nothing machine-readable published. Not on data.gov.sg — I checked. |

### The COP problem, stated plainly

You pointed me at `schoolmatters.sg/secondary-cop-ranking`. Two issues:

1. Its table is **JavaScript-rendered** — there's no HTML table to read. Extracting it
   automatically would mean driving a headless browser against a third-party site.
2. I'm not going to build a scraper against it. Beyond the policy line I work under,
   it's the wrong engineering call: **COPs change once a year**. A scraper is a
   permanently-breaking dependency for data that updates annually.

**Proposed instead:** compile the COP table **once**, into a static, hand-checkable
`schools.json`, with `source` and `retrieved` fields per school. Options for getting
those 148 rows in:

- **(a)** You copy-paste the rendered table from schoolmatters (or export it) into a
  file — you have the browser, it's one paste. I structure and cross-check it.
- **(b)** I compile from MOE's published S1 posting figures as reproduced across
  multiple independent sources, and **flag every figure I can't corroborate against
  two sources** as `unverified` — visible as a warning badge on the map marker.
- **(c)** You give me any spreadsheet you already have.

⚠️ **This is a decision I need from you** — it's the one thing blocking the build.
Everything else I can do without further input. My recommendation: **(a)** — it's the
fastest path to data that's actually correct, and correctness matters most here since
you're making a housing decision on it.

## 4. Features — in scope

1. **Map + markers** — all 148 secondary schools. Marker colour = COP band for the
   selected posting group. Distinct marker shape/badge for IP schools.
2. **Filter by cut-off range**
   - Posting group selector: IP / PG3 / PG2 / PG1
   - Dual-handle AL score slider (4–30) — map thins to schools in the band
   - Secondary filters: IP-only toggle, school type (Govt / Autonomous / Independent),
     nature (Co-ed / Boys / Girls)
3. **Candidate home pins + distances**
   - Add a pin by clicking the map *or* entering a postal code
   - Multiple pins, each labelled (e.g. "Bishan resale", "Tengah BTO")
   - Sortable table: straight-line distance from each pin to every **currently
     filtered** school, ascending
   - Distance shown in each school popup too, per pin
4. **School popup** — name, address, COP range for every posting group, affiliated COP
   if applicable, IP badge, type/nature, website link, data-provenance line.

## 5. Out of scope

- **JCs and their L1R5 cut-offs** — different admission system.
- **Transit commute times** — you didn't select it; needs a routing API key. The
  distance table covers the "is this school near enough" question.
- **1 km / 2 km catchment rings** — not selected. Noted only because MOE balloting
  priority is tiered at <1 km / 1–2 km / >2 km, so the raw distance number in the
  table is doing this job; rings would just draw it. Cheap to add later if wanted.
- Primary schools, IB/private schools, historical COP trends, affiliation-eligibility
  logic beyond displaying the affiliated COP figure.

## 6. Technical shape

- **Single self-contained `index.html`** — Leaflet + OneMap Singapore basemap tiles,
  school data inlined as JSON. Double-click to open, no server, no build step,
  no API key at runtime.
  - *Why inlined:* `fetch()` of a sibling `.json` is CORS-blocked under `file://`.
    148 schools is a few tens of KB — inlining is free.
  - *Tile risk:* OneMap gates its *APIs* behind a free token; its *basemap tiles* have
    historically been open with attribution. I'll confirm at build time and fall back
    to OpenStreetMap tiles if they now require a token.
- A separate `build/` script for the one-time data assembly (data.gov.sg fetch +
  OneMap geocode + COP merge), so the dataset is regenerable next year.
- Committed artefacts: `index.html`, `data/schools.json`, `build/`, this file.

## 7. Build phases

1. Pull school directory + programmes from data.gov.sg; geocode postal codes.
2. Merge in COP data (**blocked on §3 decision**).
3. Map + markers + popups.
4. Filter panel.
5. Home pins + distance table.
6. Verification pass: spot-check ~10 schools' COPs and coordinates against MOE.

## 8. Explicit assumption

Distances are **straight-line (haversine)**, not road or transit distance. MOE's own
balloting uses straight-line distance from home to school, so this matches the metric
that actually governs admission priority.

---

# Built — deviations from the scope above

Delivered 2026-08-20. Option **(b)** was chosen for §3: compile from published
reproductions of MOE's figures, flagging anything not corroborated twice.

**Where the build differs from what was scoped:**

1. **Cut-off, not first→last range, is the headline figure.** §1 said MOE publishes a
   range and implied the map would show it. The sources publish the *cut-off* (last
   student admitted) as the headline, which is the figure that actually answers "can my
   child get in". The admitted range turned out to be available too, so **both** are
   shown — cut-off on the marker, range in the popup. Better than scoped.

2. **Two files, not one self-contained HTML.** §6 said a single `index.html` with the
   data inlined. It ships as `index.html` + `data/schools.js` instead: a `<script src>`
   is not CORS-blocked under `file://` the way `fetch()` of a JSON is, and keeping the
   data out of the markup leaves `index.html` hand-editable and the dataset
   regenerable. Still no server, no build step, no API key — just keep `data/` beside it.

3. **OneMap tiles need no token.** §6 flagged this as a risk with an OSM fallback.
   Verified: `Default`, `Night` and `Original` styles all serve without a token, and the
   search API sends `access-control-allow-origin: *`, so postal-code lookup works
   straight from a local file. No fallback needed.

4. **147 schools, not 148.** schoolmatters advertises 148; MOE's own directory has 147
   with a secondary level. The 147 reconcile exactly against both cut-off sources, so
   the extra one in that headline is theirs, not a gap here.

5. **`schoolmatters.sg` was not used.** Its table is JavaScript-rendered with nothing in
   the HTML. Three sources with real markup were used instead — one covering all 147
   schools per posting group, one adding admitted ranges, one covering affiliated
   figures. Two of the candidate sites returned HTTP 403; those were left alone rather
   than worked around.

6. **Dark mode added.** Not scoped. The OneMap `Night` basemap made it nearly free, and
   both marker ramps were validated against their actual tile surfaces.

7. **Still out, as scoped:** JCs, transit commute times, catchment rings. The distance
   table labels MOE's <1 km / 1–2 km / >2 km priority tiers in text, which is the job
   the rings would have done.

**Verification result:** 0 hard failures. All 147 coordinates land in Singapore and
resolve to the school's own name or street address. 311/313 cut-off/range pairs agree.
112 schools corroborated by two sources, 26 single-source, 8 correctly have no posting
cut-off, 1 genuine source conflict (Yishun Secondary, ±1 on PG2/PG1) badged in the app.
