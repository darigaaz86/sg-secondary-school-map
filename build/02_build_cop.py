#!/usr/bin/env python3
"""
Step 2: compile 2026 S1 posting cut-off points and merge onto the school base.

MOE publishes COPs only through SchoolFinder, which exposes nothing machine-readable
and is not on data.gov.sg. So the figures are compiled from independent published
reproductions of MOE's data, held in build/raw/cop/, and cross-checked against each
other. Any figure that only one source reports, or that sources disagree on, is
flagged so the map can badge it rather than presenting it as confirmed.

Sources (archived HTML, fetched 2026-08-20):
  sgschooling  - all 147 schools; cutoff per posting group, open + affiliated
  conceptmath  - all 147 schools; headline cutoff + full admitted range per group
  fa           - 38 affiliated schools; open + affiliated cutoff, 2026 and 2025

"2026" throughout = the 2026 S1 Posting Exercise, based on the 2025 PSLE.
A cutoff is the AL aggregate of the LAST student admitted (4-30, lower is better).
An HCL suffix (D/M/P) means the cutoff was decided on Higher Chinese grade.

Output: data/schools.json
"""
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
COP = os.path.join(RAW, "cop")
DATA = os.path.abspath(os.path.join(HERE, "..", "data"))

SOURCES = {
    "sgschooling": "https://sgschooling.com/secondary/cop/",
    "conceptmath": "https://www.conceptmath.com/blog/psle-cut-off-points",
    "fa": "https://www.fa.edu.sg/psle-cut-off-points-of-top-secondary-schools-2026-intake/",
}
RETRIEVED = "2026-08-20"

# Normalised-name overrides for schools whose naming differs beyond what norm() fixes.
ALIASES = {
    "NUSHIGHOFMATHANDSCIENCE": "NUSHIGHOFMATHEMATICSANDSCIENCE",
    "NUSHIGHOFMATHSANDSCIENCE": "NUSHIGHOFMATHEMATICSANDSCIENCE",
    "STJOSEPHSINSTITUTIONSECONDARY": "STJOSEPHSINSTITUTION",
    "HWACHONGINSTITUTIONSECONDARY": "HWACHONGINSTITUTION",
    "RAFFLESINSTITUTIONSECONDARY": "RAFFLESINSTITUTION",
    # MOE writes this one abbreviated; the COP sources spell it out.
    "BUKITPANJANGGOVERNMENTHIGH": "BUKITPANJANGGOVTHIGH",
}


UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")


def ensure_sources():
    """Fetch each source page into build/raw/cop/ if it isn't already there.

    The archived pages are deliberately NOT committed — they are verbatim copies of
    third-party sites. Each is fetched once, on demand, and cached locally.
    """
    os.makedirs(COP, exist_ok=True)
    for name, url in SOURCES.items():
        path = os.path.join(COP, name + ".html")
        if os.path.exists(path) and os.path.getsize(path) > 5000:
            continue
        print(f"  fetching {name} ...")
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                data = r.read()
        except Exception as e:
            sys.exit(f"could not fetch {name} ({url}): {e}\n"
                     f"Save the page manually to {path} and re-run.")
        with open(path, "wb") as f:
            f.write(data)
        print(f"    wrote {path} ({len(data)} bytes)")
        time.sleep(1)


def norm(s):
    """Collapse a school name to a comparison key."""
    s = unicodedata.normalize("NFKD", s or "")
    s = s.replace("’", "'").replace("‘", "'").replace("\xa0", " ")
    s = s.upper()
    s = re.sub(r"\bSECONDARY\b", " ", s)
    s = re.sub(r"\bSCHOOL\b", " ", s)
    s = re.sub(r"\bSEC\b", " ", s)
    s = re.sub(r"[^A-Z0-9]+", "", s)
    return ALIASES.get(s, s)


def strip_tags(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def tables(path):
    h = open(path, encoding="utf-8", errors="replace").read()
    return re.findall(r"<table.*?</table>", h, re.S)


def rows(t):
    return re.findall(r"<tr.*?</tr>", t, re.S)


def raw_cells(r):
    return re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S)


def cells(r):
    return [strip_tags(c) for c in raw_cells(r)]


def parse_cutoff(txt):
    """'8M' -> (8,'M'); '8' -> (8,None); '-' or '' -> (None,None)."""
    txt = (txt or "").strip().replace("–", "-").replace("—", "-")
    m = re.match(r"^(\d{1,2})\s*([DMP])?$", txt, re.I)
    if not m:
        return None, None
    return int(m.group(1)), (m.group(2).upper() if m.group(2) else None)


def parse_range(txt):
    """'16-22' -> (16,22); '4D-7M' -> (4,7); '-' -> (None,None)."""
    txt = (txt or "").strip().replace("–", "-").replace("—", "-")
    m = re.match(r"^(\d{1,2})\s*[DMP]?\s*-\s*(\d{1,2})\s*[DMP]?$", txt, re.I)
    if not m:
        lo, _ = parse_cutoff(txt)
        return (lo, lo) if lo is not None else (None, None)
    return int(m.group(1)), int(m.group(2))


# ---------------------------------------------------------------- source parsers

def parse_sgschooling():
    """-> {key: {'name':..., 'ip'/'pg3'/'pg2'/'pg1': {'open':(n,hcl), 'aff':(n,hcl)}}}"""
    ts = tables(os.path.join(COP, "sgschooling.html"))
    if not ts:
        sys.exit("sgschooling: no table found")
    out = {}
    rs = rows(ts[0])
    header = cells(rs[0])
    if header[2:6] != ["IP", "PG3", "PG2", "PG1"]:
        sys.exit(f"sgschooling: unexpected header {header!r} - layout changed")

    for r in rs[1:]:
        rc = raw_cells(r)
        if len(rc) < 6:
            continue
        name_parts = [strip_tags(p) for p in re.split(r"(?:<br\s*/?>\s*)+", rc[1])]
        name_parts = [p for p in name_parts if p]
        if not name_parts:
            continue
        name = name_parts[0]
        has_aff = any("Affiliated" in p or "↳" in p for p in name_parts[1:])

        rec = {"name": name, "has_aff_row": has_aff}
        for grp, cell in zip(("ip", "pg3", "pg2", "pg1"), rc[2:6]):
            segs = [strip_tags(p) for p in re.split(r"(?:<br\s*/?>\s*)+", cell)]
            segs = [s for s in segs if s != ""]
            open_v = parse_cutoff(segs[0]) if segs else (None, None)
            aff_v = parse_cutoff(segs[1]) if len(segs) > 1 else (None, None)
            rec[grp] = {"open": open_v, "aff": aff_v}
        out[norm(name)] = rec
    return out


def parse_conceptmath():
    """-> {key: {'name':..,'cop_by_group':{grp:(n,hcl)},'ranges':{grp:(lo,hi)}}}

    A school that runs both an IP and a mainstream track (e.g. Victoria) appears in
    BOTH of this source's tables, with a different headline COP in each. The headline
    must therefore be keyed by which table it came from, not stored once per school.
    """
    out = {}
    for t in tables(os.path.join(COP, "conceptmath.html")):
        rs = rows(t)
        if len(rs) < 5:
            continue
        header = [h.strip() for h in cells(rs[0])]
        hjoin = " | ".join(header)
        if "2026 IP" in hjoin:                       # IP schools table
            mapping = {"ip": header.index("2026 IP")}
            cop_i = header.index("COP")
            head_grp = "ip"
        elif "Group 3" in hjoin:                     # mainstream table
            mapping = {
                "pg3": header.index("Group 3"),
                "pg2": header.index("Group 2"),
                "pg1": header.index("Group 1"),
            }
            cop_i = header.index("2026 COP")
            head_grp = "pg3"
        else:
            continue
        name_i = header.index("School")

        for r in rs[1:]:
            c = cells(r)
            if len(c) <= max([name_i, cop_i] + list(mapping.values())):
                continue
            name = c[name_i].strip()
            if not name:
                continue
            key = norm(name)
            rec = out.setdefault(key, {"name": name, "ranges": {}, "cop_by_group": {}})
            rec["cop_by_group"][head_grp] = parse_cutoff(c[cop_i])
            for grp, i in mapping.items():
                rec["ranges"][grp] = parse_range(c[i])
    return out


def parse_fa():
    """-> {key: {'name':..,'cop_2026':(n,hcl),'aff_2026':(n,hcl),'cop_2025':..,'aff_2025':..}}"""
    out = {}
    for t in tables(os.path.join(COP, "fa.html")):
        rs = rows(t)
        if len(rs) < 5:
            continue
        header = [h.replace("﻿", "").strip() for h in cells(rs[0])]
        if "2026 COP" not in header or "2026 COP (Affiliated)" not in header:
            continue
        i_name = header.index("School")
        i_c26, i_a26 = header.index("2026 COP"), header.index("2026 COP (Affiliated)")
        i_c25 = header.index("2025 COP") if "2025 COP" in header else None
        i_a25 = header.index("2025 COP (Affiliated)") if "2025 COP (Affiliated)" in header else None
        for r in rs[1:]:
            c = cells(r)
            if len(c) <= max(i for i in (i_name, i_c26, i_a26, i_c25, i_a25) if i is not None):
                continue
            name = c[i_name].strip()
            if not name:
                continue
            out[norm(name)] = {
                "name": name,
                "cop_2026": parse_cutoff(c[i_c26]),
                "aff_2026": parse_cutoff(c[i_a26]),
                "cop_2025": parse_cutoff(c[i_c25]) if i_c25 is not None else (None, None),
                "aff_2025": parse_cutoff(c[i_a25]) if i_a25 is not None else (None, None),
            }
    return out


# ------------------------------------------------------------------------- merge

GROUPS = ("ip", "pg3", "pg2", "pg1")


def main():
    base_path = os.path.join(RAW, "schools_base.json")
    if not os.path.exists(base_path):
        sys.exit("run 01_build_schools.py first")
    base = json.load(open(base_path, encoding="utf-8"))

    ensure_sources()
    sg = parse_sgschooling()
    cm = parse_conceptmath()
    fa = parse_fa()
    print(f"parsed: sgschooling={len(sg)}  conceptmath={len(cm)}  fa={len(fa)}")

    keys = {norm(s["school_name"]) for s in base}
    for label, src in (("sgschooling", sg), ("conceptmath", cm), ("fa", fa)):
        orphans = sorted(set(src) - keys)
        if orphans:
            print(f"  ! {label}: {len(orphans)} rows matched no MOE school: "
                  + ", ".join(src[o]["name"] for o in orphans))

    schools, conflicts, unmatched = [], [], []

    for s in base:
        key = norm(s["school_name"])
        r_sg, r_cm, r_fa = sg.get(key), cm.get(key), fa.get(key)
        if not r_sg and not r_cm:
            unmatched.append(s["school_name"])

        is_ip = s["ip_ind"].lower() == "yes"
        cop, notes = {}, []

        for grp in GROUPS:
            cutoff = hcl = None
            srcs = []

            # primary figure: sgschooling reports it per group directly
            if r_sg and r_sg[grp]["open"][0] is not None:
                cutoff, hcl = r_sg[grp]["open"]
                srcs.append("sgschooling")

            # conceptmath gives a headline COP per track (IP table / mainstream table)
            # plus a per-group admitted range whose top equals that group's cutoff.
            cm_cut = None
            if r_cm:
                head = r_cm.get("cop_by_group", {}).get(grp)
                if head and head[0] is not None:
                    cm_cut = head[0]
                rng = r_cm.get("ranges", {}).get(grp)
                if rng and rng[1] is not None and cm_cut is None:
                    cm_cut = rng[1]     # top of admitted range == the cutoff

            if cm_cut is not None:
                if cutoff is None:
                    cutoff = cm_cut
                    srcs.append("conceptmath")
                elif cm_cut == cutoff:
                    srcs.append("conceptmath")
                else:
                    notes.append(f"{grp}: sgschooling={cutoff} vs conceptmath={cm_cut}")
                    conflicts.append((s["school_name"], grp, cutoff, cm_cut))

            rng = (r_cm or {}).get("ranges", {}).get(grp) or (None, None)

            # affiliated figure
            aff = aff_hcl = None
            aff_srcs = []
            if r_sg and r_sg[grp]["aff"][0] is not None:
                aff, aff_hcl = r_sg[grp]["aff"]
                aff_srcs.append("sgschooling")
            if r_fa and grp == ("ip" if is_ip and r_sg and r_sg["ip"]["aff"][0] else "pg3"):
                fa_aff = r_fa["aff_2026"][0]
                if fa_aff is not None:
                    if aff is None:
                        aff, aff_hcl = r_fa["aff_2026"]
                        aff_srcs.append("fa")
                    elif fa_aff == aff:
                        aff_srcs.append("fa")
                    else:
                        notes.append(f"{grp} affiliated: sgschooling={aff} vs fa={fa_aff}")
                        conflicts.append((s["school_name"], grp + "-aff", aff, fa_aff))

            if cutoff is None and aff is None and rng == (None, None):
                cop[grp] = None
                continue

            cop[grp] = {
                "cutoff": cutoff,
                "hcl": hcl,
                "range": list(rng) if rng[0] is not None else None,
                "affiliated": aff,
                "affiliated_hcl": aff_hcl,
                "sources": srcs,
                "affiliated_sources": aff_srcs,
                # judge corroboration on whichever figure this group actually carries
                "corroborated": (len(srcs) >= 2) if cutoff is not None
                                else (len(aff_srcs) >= 2),
            }

        # a school's headline figure: IP cutoff if it has one, else PG3
        headline = None
        for grp in ("ip", "pg3", "pg2", "pg1"):
            if cop.get(grp) and cop[grp]["cutoff"] is not None:
                headline = {"group": grp, "cutoff": cop[grp]["cutoff"], "hcl": cop[grp]["hcl"]}
                break

        prev = None
        if r_fa and r_fa["cop_2025"][0] is not None:
            prev = {"cutoff": r_fa["cop_2025"][0], "hcl": r_fa["cop_2025"][1],
                    "affiliated": r_fa["aff_2025"][0]}

        # Specialised schools admit outside the PSLE posting exercise, so having no
        # cut-off point is correct for them rather than a gap in the data.
        admission_note = None
        groups_with_data = [g for g in GROUPS if cop.get(g)]
        if not groups_with_data and "SPECIALISED" in s["type_code"]:
            admission_note = ("Admits through its own selection process, not the PSLE "
                              "posting exercise, so it has no cut-off point.")

        if not groups_with_data:
            status = "no_posting_cop" if admission_note else "no_data"
        elif any(n for n in notes):
            status = "conflict"
        elif all(cop[g]["corroborated"] for g in groups_with_data):
            status = "corroborated"
        else:
            status = "single_source"

        schools.append({
            "name": s["school_name"],
            "url": s["url_address"],
            "address": s["address"],
            "postal_code": s["postal_code"],
            "lat": s["lat"],
            "lng": s["lng"],
            "mrt": s["mrt_desc"],
            "zone": s["zone_code"],
            "area": s["dgp_code"],
            "type": s["type_code"],
            "nature": s["nature_code"],
            "level": s["mainlevel_code"],
            "is_ip": is_ip,
            "is_sap": s["sap_ind"].lower() == "yes",
            "is_gep": s["gifted_ind"].lower() == "yes",
            "is_autonomous": s["autonomous_ind"].lower() == "yes",
            "cop": cop,
            "headline": headline,
            "cop_2025": prev,
            "admission_note": admission_note,
            "verification": {"status": status, "notes": notes},
        })

    # ------------------------------------------------------------------ QA report
    print(f"\nmerged {len(schools)} schools")
    if unmatched:
        print(f"  ! no COP source matched: {unmatched}")
    from collections import Counter
    print("  verification:", dict(Counter(s["verification"]["status"] for s in schools)))
    print("  with headline cutoff:", sum(1 for s in schools if s["headline"]))
    print("  with a range:", sum(1 for s in schools
                                 if any((s["cop"].get(g) or {}).get("range") for g in GROUPS)))
    if conflicts:
        print(f"\n  {len(conflicts)} conflicting figures:")
        for n, g, a, b in conflicts:
            print(f"    {n:52s} {g:8s} sgschooling={a} vs other={b}")

    os.makedirs(DATA, exist_ok=True)
    out = {
        "meta": {
            "posting_year": 2026,
            "based_on_psle": 2025,
            "note": "Cut-off point = AL aggregate of the last student admitted "
                    "(4-30, lower is better). HCL suffix D/M/P = the cut-off was "
                    "decided on Higher Chinese grade.",
            "school_directory_source": "data.gov.sg collection 457, MOE "
                                       "'General information of schools' (official)",
            "geocoder": "OneMap (onemap.gov.sg)",
            "cop_sources": SOURCES,
            "cop_source_caveat": "MOE publishes cut-off points only via SchoolFinder, "
                                 "which offers no machine-readable feed. Figures below are "
                                 "compiled from independent reproductions of MOE's data and "
                                 "cross-checked. Verify anything decision-critical against "
                                 "moe.gov.sg/schoolfinder.",
            "retrieved": RETRIEVED,
            "school_count": len(schools),
        },
        "schools": sorted(schools, key=lambda s: s["name"]),
    }
    dest = os.path.join(DATA, "schools.json")
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"\nwrote {dest}")


if __name__ == "__main__":
    main()
