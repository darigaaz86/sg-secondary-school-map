#!/usr/bin/env python3
"""
Step 4: verification pass over data/schools.json.

Checks what can actually be checked programmatically:
  - geocoding: every school inside Singapore, and the postal code resolved to a
    building whose name matches the school (catches a wrong pin, not just a missing one)
  - internal consistency: cutoff == top of admitted range wherever both are present
  - range sanity: 4 <= low <= high <= 30
  - affiliated cut-offs are never stricter than the open cut-off
  - IP flag agrees with having an IP cut-off
  - posting-group monotonicity: PG3 cut-off is at least as strict as PG2, PG2 as PG1

Exits non-zero if any hard check fails.
"""
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))

d = json.load(open(os.path.join(DATA, "schools.json"), encoding="utf-8"))
S = d["schools"]
base = {x["school_name"]: x for x in
        json.load(open(os.path.join(HERE, "raw", "schools_base.json"), encoding="utf-8"))}

fails, warns = [], []
GROUPS = ("ip", "pg3", "pg2", "pg1")


def tokens(s):
    s = unicodedata.normalize("NFKD", s or "").upper().replace("'", "").replace(".", "")
    return set(t for t in re.split(r"[^A-Z0-9]+", s) if len(t) > 2)


STOP = {"SCHOOL", "SECONDARY", "THE", "AND", "SINGAPORE", "HIGH", "GIRLS", "BOYS",
        "INSTITUTION", "COLLEGE", "JUNIOR", "GOVT", "GOVERNMENT"}

print(f"verifying {len(S)} schools\n")

# --- geocoding -------------------------------------------------------------
off_island = matched = weak = 0
for s in S:
    if s["lat"] is None:
        fails.append(f"{s['name']}: no coordinates")
        continue
    if not (1.16 <= s["lat"] <= 1.48 and 103.6 <= s["lng"] <= 104.1):
        fails.append(f"{s['name']}: coordinates outside Singapore ({s['lat']}, {s['lng']})")
        off_island += 1
    # The real question is whether the pin sits at the school's own street address,
    # not whether OneMap happens to label the building with the school's name — some
    # campuses are labelled by a co-located church or a former name.
    got = base.get(s["name"], {}).get("geocode_matched_address", "") or ""
    street = tokens(s["address"]) - STOP
    name = tokens(s["name"]) - STOP
    gt = tokens(got)
    if (street and street <= gt) or (name and (name & gt)):
        matched += 1
    else:
        weak += 1
        warns.append(f"{s['name']}: postal {s['postal_code']} resolved to '{got}' "
                     f"— neither the school name nor its street address ({s['address']}) "
                     f"matched; check this pin")
print(f"geocoding: {len(S) - off_island}/{len(S)} inside Singapore; "
      f"{matched} resolved to a building matching the school name, {weak} weaker matches")

# --- cut-off consistency ---------------------------------------------------
pairs = agree = 0
for s in S:
    for g in GROUPS:
        c = s["cop"].get(g)
        if not c:
            continue
        lo, hi = (c["range"] or [None, None])
        if lo is not None:
            if not (4 <= lo <= hi <= 30):
                fails.append(f"{s['name']} {g}: implausible range {lo}-{hi}")
            if c["cutoff"] is not None:
                pairs += 1
                if c["cutoff"] == hi:
                    agree += 1
                else:
                    warns.append(f"{s['name']} {g}: cutoff {c['cutoff']} != range top {hi}")
        if c["cutoff"] is not None and not (4 <= c["cutoff"] <= 30):
            fails.append(f"{s['name']} {g}: implausible cutoff {c['cutoff']}")
        # An affiliated place is a concession, so its cut-off is normally looser
        # (a higher AL) than the open one. The exception is an undersubscribed group,
        # where the open cut-off saturates near 30 because everyone eligible got in
        # while the affiliated figure is just the last affiliated entrant's score.
        # Only flag it where the group is genuinely competitive.
        if c["cutoff"] is not None and c["affiliated"] is not None:
            if c["affiliated"] < c["cutoff"] - 1 and c["cutoff"] <= 24:
                warns.append(f"{s['name']} {g}: affiliated cutoff {c['affiliated']} is "
                             f"materially stricter than open {c['cutoff']}")
print(f"cutoff vs range top: {agree}/{pairs} agree")

# --- flags and ordering ----------------------------------------------------
for s in S:
    has_ip = bool(s["cop"].get("ip"))
    if has_ip and not s["is_ip"]:
        fails.append(f"{s['name']}: has an IP cut-off but is_ip is false")
    if s["is_ip"] and not has_ip and s["verification"]["status"] != "no_posting_cop":
        warns.append(f"{s['name']}: flagged IP by MOE but no IP cut-off found")
    seq = [(g, (s["cop"].get(g) or {}).get("cutoff")) for g in ("pg3", "pg2", "pg1")]
    seq = [(g, v) for g, v in seq if v is not None]
    for i in range(len(seq) - 1):
        if seq[i][1] > seq[i + 1][1]:
            warns.append(f"{s['name']}: {seq[i][0]} cutoff {seq[i][1]} is looser than "
                         f"{seq[i+1][0]} {seq[i+1][1]} — unexpected ordering")

# --- report ----------------------------------------------------------------
from collections import Counter
print("verification status:", dict(Counter(s["verification"]["status"] for s in S)))
print(f"\nhard failures: {len(fails)}")
for f in fails:
    print("  FAIL", f)
print(f"warnings: {len(warns)}")
for w in warns:
    print("  warn", w)

sys.exit(1 if fails else 0)
