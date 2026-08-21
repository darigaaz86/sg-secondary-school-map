# Singapore secondary schools × home location map

An offline map of all 147 Singapore secondary schools with their **2026 S1 posting
cut-off points**, built to compare candidate home locations.

**Open `index.html`.** No server, no build step, no API key. Keep `data/` beside it.

![](docs/screenshot.png)

## What it does

- Every secondary school pinned, with its cut-off point (AL aggregate) printed on the
  marker — colour encodes the same number, so the map is readable without the legend.
- **Posting group** switch: Any / IP / PG3 / PG2 / PG1. Markers, filters and the table
  all follow the selected group. **Any** falls back per school to its most selective
  published cut-off (IP, else PG3, else PG2, else PG1) and labels which track each
  figure came from — use it to compare schools that run different tracks, since not
  every school has a figure in every group.
- **Cut-off range** sliders (AL 4–30) to thin the map to realistic targets.
- **Filters**: IP, GEP, SAP, Autonomous, school type, single-sex/co-ed, name/area search.
- **Groups a school offers** — exact-combination filter, for the fact that not every
  school runs every track:

  | Profile | Schools | |
  |---|---|---|
  | PG3 + PG2 + PG1 | 115 | the standard full-range school |
  | IP only | 8 | RI, RGS, Hwa Chong, Dunman High, Nanyang, NJC, Temasek JC, River Valley |
  | IP + PG3 | 8 | ACS(I), Catholic High, CHIJ St Nicholas, Victoria, Cedar, MGS, SCGS, SJI |
  | PG3 only | 5 | all SAP schools — Anglican High, Chung Cheng (Main), Maris Stella, Nan Chiau, Nan Hua |
  | PG3 + PG2 | 3 | Crescent Girls', Tanjong Katong Girls', Tanjong Katong Sec |
  | No posting cut-off | 8 | specialised schools, own admission |

  Chips are multi-select (OR). Selecting a single profile switches the posting-group
  view to one that profile has; selecting several that don't share a group switches to
  **Any**, so neither set gets silently filtered out by the group on screen.
- **Candidate homes**: add by postal code or by clicking the map; drag to adjust; rename;
  they persist in the browser. The sidebar then ranks every filtered school by distance
  and tags MOE's admission-priority tiers (within 1 km / 1–2 km / over 2 km).
- Click any school for cut-offs across all posting groups, the admitted range, the
  affiliated cut-off, distance from each candidate home, and the data-provenance badge.
- Light/dark, following the OS unless you toggle it.

## Reading the numbers

- A **cut-off point is the AL aggregate of the last student admitted** — 4 to 30,
  **lower is more competitive**. Your child gets in if their score is at or below it.
- **"2026" means the 2026 S1 Posting Exercise, which ran on the 2025 PSLE.** It is the
  most recent data that exists; the 2026 PSLE sits in November 2026.
- A suffix **D / M / P** means the cut-off was decided on Higher Chinese grade
  (Distinction / Merit / Pass).
- **JCs are not included.** JC admission is O-Level L1R5, not PSLE. IP schools are the
  JC-track equivalent at Sec 1 and are flagged with a square, ringed marker.
- Distances are **straight-line**, the same measure MOE uses for home–school priority.

## Data provenance — read this before deciding anything

| Data | Source | Confidence |
|---|---|---|
| Names, addresses, postal codes, type, nature, IP/GEP/SAP/autonomous flags | MOE, [data.gov.sg collection 457](https://data.gov.sg/collections/457/view) | Official |
| Coordinates | [OneMap](https://www.onemap.gov.sg) geocode of each postal code | All 147 verified to resolve to the school's own name or street address |
| **Cut-off points** | Compiled from independent published reproductions of MOE's figures, cross-checked | **See below — not official** |

MOE publishes cut-off points only through
[SchoolFinder](https://www.moe.gov.sg/schoolfinder), which offers no machine-readable
feed, and they are not on data.gov.sg. So the cut-offs here are compiled from three
independent sources and checked against each other. Each school's popup shows which
case it falls in:

| Status | Count | Meaning |
|---|---|---|
| Corroborated | 112 | Two independent sources agree on every figure |
| Single source | 26 | At least one figure comes from one source only — indicative |
| No posting cut-off | 8 | Correct: specialised schools that admit outside the PSLE posting exercise (NUS High, SOTA, Sports School, SST, Assumption Pathway, Crest, Northlight, Spectra) |
| Conflict | 1 | Yishun Secondary — sources differ by one point on PG2 and PG1 |

**Verify anything you are actually deciding on against MOE SchoolFinder.**

## Regenerating the data

Run in order from the project root. Raw sources are cached under `build/raw/`, so
re-runs don't re-hit anyone's servers.

```sh
python3 build/01_build_schools.py   # MOE directory + OneMap geocoding
python3 build/02_build_cop.py       # parse & cross-check cut-offs -> data/schools.json
python3 build/03_emit_js.py         # -> data/schools.js (what index.html loads)
python3 build/04_verify.py          # QA gate; non-zero exit on hard failures
```

`04_verify.py` checks coordinates land in Singapore and resolve to the right address,
that cut-offs match the top of their admitted range, that ranges are plausible, that
affiliated figures behave, that the IP flag agrees with having an IP cut-off, and that
posting groups are ordered sanely. Current state: **0 hard failures, 2 warnings** (both
the known Yishun conflict).

To refresh for next year's posting, replace the archived pages in `build/raw/cop/` with
the new year's equivalents and re-run steps 2–4. The parsers assert on their expected
table headers, so a changed source layout fails loudly rather than silently producing
wrong numbers.

## Layout

```
index.html              the app — hand-edited
data/schools.json       merged dataset (canonical)
data/schools.js         same data as a <script> assignment, because fetch() of a
                        sibling JSON is CORS-blocked under file://
build/01..04            the pipeline
build/raw/              cached MOE CSV + archived cut-off source pages
SCOPE.md                what was agreed, and where the build deviated
```
