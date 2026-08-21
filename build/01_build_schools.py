#!/usr/bin/env python3
"""
Step 1: build the school base dataset.

Pulls MOE's "General information of schools" from data.gov.sg (official), filters to
schools that offer a secondary level, then geocodes each postal code via OneMap.

Output: build/raw/schools_base.json

Both APIs are public and need no token (verified 2026-08-20). Raw CSV is cached so
reruns don't re-hit data.gov.sg.
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")

# MOE, "General information of schools", collection 457 on data.gov.sg
DATASET_ID = "d_688b934f82c1059ed0a6993d2a829089"

# mainlevel_code values that include a secondary level. JUNIOR COLLEGE and
# CENTRALISED INSTITUTE are deliberately excluded (O-Level L1R5 admission, not PSLE).
# MIXED LEVEL (P1-S4) schools have a primary section but do take an S1 intake.
SEC_LEVELS = {
    "SECONDARY (S1-S5)",
    "SECONDARY (S1-S4)",
    "MIXED LEVEL (S1-JC2)",
    "MIXED LEVEL (P1-S4)",
    "MIXED LEVEL (S1-S5, JC1-JC2)",
}

KEEP = (
    "school_name url_address address postal_code mrt_desc bus_desc "
    "dgp_code zone_code type_code nature_code session_code mainlevel_code "
    "sap_ind autonomous_ind gifted_ind ip_ind"
).split()


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "sg-school-map/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_csv():
    os.makedirs(RAW, exist_ok=True)
    path = os.path.join(RAW, f"{DATASET_ID}.csv")
    if os.path.exists(path) and os.path.getsize(path) > 10000:
        print(f"  using cached {path}")
        return path

    print("  requesting download URL from data.gov.sg ...")
    poll = f"https://api-open.data.gov.sg/v1/public/api/datasets/{DATASET_ID}/poll-download"
    url = None
    for attempt in range(6):
        body = json.loads(get(poll))
        url = (body.get("data") or {}).get("url")
        if url:
            break
        time.sleep(2)
    if not url:
        sys.exit("could not obtain a download URL for the MOE dataset")

    data = get(url, timeout=60)
    with open(path, "wb") as f:
        f.write(data)
    print(f"  wrote {path} ({len(data)} bytes)")
    return path


def geocode(postal, school_name):
    """Resolve a 6-digit SG postal code to lat/lng via OneMap. Returns (lat, lng, matched_address)."""
    q = urllib.parse.urlencode(
        {"searchVal": postal, "returnGeom": "Y", "getAddrDetails": "Y", "pageNum": 1}
    )
    url = f"https://www.onemap.gov.sg/api/common/elastic/search?{q}"
    for attempt in range(3):
        try:
            body = json.loads(get(url, timeout=25))
            results = body.get("results") or []
            if results:
                r = results[0]
                return float(r["LATITUDE"]), float(r["LONGITUDE"]), r.get("ADDRESS", "")
            return None, None, None
        except Exception as e:  # transient network / rate limit
            if attempt == 2:
                print(f"    ! geocode failed for {school_name} ({postal}): {e}")
                return None, None, None
            time.sleep(1.5 * (attempt + 1))
    return None, None, None


def main():
    print("Step 1: MOE school directory")
    path = fetch_csv()
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    print(f"  {len(rows)} schools in directory")

    sec = [r for r in rows if r.get("mainlevel_code", "").strip() in SEC_LEVELS]
    print(f"  {len(sec)} offer a secondary level")

    out = []
    print("  geocoding via OneMap ...")
    for i, r in enumerate(sec, 1):
        rec = {k: (r.get(k) or "").strip() for k in KEEP}
        postal = rec["postal_code"].zfill(6)
        rec["postal_code"] = postal
        lat, lng, matched = geocode(postal, rec["school_name"])
        rec["lat"], rec["lng"] = lat, lng
        rec["geocode_matched_address"] = matched
        out.append(rec)
        if i % 25 == 0 or i == len(sec):
            print(f"    {i}/{len(sec)}")
        time.sleep(0.12)

    missing = [r["school_name"] for r in out if r["lat"] is None]
    if missing:
        print(f"  ! {len(missing)} without coordinates: {missing}")
    else:
        print("  all schools geocoded")

    # Sanity: every coordinate must land inside Singapore's bounding box.
    strays = [
        r["school_name"]
        for r in out
        if r["lat"] is not None
        and not (1.16 <= r["lat"] <= 1.48 and 103.6 <= r["lng"] <= 104.1)
    ]
    if strays:
        print(f"  ! coordinates outside Singapore: {strays}")

    dest = os.path.join(RAW, "schools_base.json")
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"  wrote {dest} ({len(out)} schools)")


if __name__ == "__main__":
    main()
