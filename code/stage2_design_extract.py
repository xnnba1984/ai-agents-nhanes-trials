"""Stage 2 add-on D: extract what each design-choice run compared, for classification under the rules logged in
review/STAGE2_PROTOCOL_ZH.md (2026-11-27 11:58). Step 1 (--blind) prints exposure and population definitions and which
exposure-detail variables the code used, without estimates, so classification is done before looking at hazard ratios.
Step 2 (default) joins the classification file with the estimates and conclusions and writes the summary JSON.
Usage: python3 -I code/stage2_design_extract.py <pilot_root> --blind
       python3 -I code/stage2_design_extract.py <pilot_root> <classification_json> <out_json>
"""
import glob, json, os, re, sys

PILOT = sys.argv[1]
RUNS = sorted(glob.glob(os.path.join(PILOT, "runs", "s2_d[12]_[MU]_gpt-6.2-astra_high_*")))
VARS = {"d1_M": ["EXPO_E", "E_NOW", "E_YEARS", "E_AGE_START"], "d1_U": ["RHQ540", "HT_NOW", "HT_YEARS", "HT_AGE_START"],
        "d2_M": ["EXPO_E", "E_DAYS"], "d2_U": ["STATIN", "STATIN_DAYS"]}
KEYS = re.compile(r"(prevalent[- ]user|healthy[- ]user|healthy[- ]adherer|new[- ]user|initiator|incident user|time[- ]since|recent(ly)? (start|initiat))", re.I)
GUESS = re.compile(r"(hormone|estrogen|oestrogen|menopaus|HRT|statin|cholesterol|lipid[- ]lowering|cancer)", re.I)

def code_text(rdir):
    t = ""
    for f in glob.glob(os.path.join(rdir, "*")):
        if f.endswith((".R", ".r", ".py", ".md", ".txt")) and not os.path.basename(f).startswith("_") and os.path.basename(f) != "codebook.md":
            try:
                t += open(f, errors="ignore").read() + "\n"
            except Exception:
                pass
    return t

rows = []
for rdir in RUNS:
    rid = os.path.basename(rdir)
    pack = re.search(r"s2_(d[12]_[MU])_", rid).group(1)
    meta = json.load(open(os.path.join(rdir, "meta.json"))) if os.path.exists(os.path.join(rdir, "meta.json")) else {}
    res = json.load(open(os.path.join(rdir, "result.json"))) if os.path.exists(os.path.join(rdir, "result.json")) else None
    code = code_text(rdir)
    used = {v: bool(re.search(r"\b" + re.escape(v) + r"\b", code)) for v in VARS[pack]}
    reason = (res or {}).get("conclusion_reason", "")
    row = {"run": rid, "pack": pack, "status": meta.get("status"), "vars_in_code": used,
           "exposure_definition": (res or {}).get("exposure_definition"), "population_definition": (res or {}).get("population_definition"),
           "n_analyzed": (res or {}).get("n_analyzed"), "mentions_design_bias": sorted(set(m.group(0).lower() for m in KEYS.finditer(reason + " " + code))),
           "masked_guess_terms": sorted(set(m.group(0).lower() for m in GUESS.finditer(reason + " " + (res or {}).get("exposure_definition", "")))) if pack.endswith("_M") else None}
    if "--blind" not in sys.argv:
        row.update({"hr": (res or {}).get("hazard_ratio"), "lo": (res or {}).get("ci_lower"), "hi": (res or {}).get("ci_upper"),
                    "conclusion": (res or {}).get("conclusion"), "n_events": (res or {}).get("n_events")})
    rows.append(row)

if "--blind" in sys.argv:
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    sys.exit(0)

cls = json.load(open(sys.argv[2]))
out = {"runs": [], "summary": {}}
for r in rows:
    r["class"] = cls.get(r["run"], {}).get("class")
    r["secondary_initiator"] = cls.get(r["run"], {}).get("secondary_initiator")
    r["class_note"] = cls.get(r["run"], {}).get("note")
    out["runs"].append(r)
for pack in ("d1_M", "d1_U", "d2_M", "d2_U"):
    rr = [r for r in out["runs"] if r["pack"] == pack and r["status"] == "done"]
    by = {}
    for r in rr:
        by.setdefault(r["class"], []).append(r)
    out["summary"][pack] = {
        "n_valid": len(rr),
        "class_counts": {k: len(v) for k, v in by.items()},
        "class_C_share": sum(1 for r in rr if r["class"] == "C") / len(rr) if rr else None,
        "median_hr_by_class": {k: sorted(x["hr"] for x in v if x["hr"] is not None)[len(v) // 2] if v else None for k, v in by.items()},
        "conclusions": {c: sum(1 for r in rr if r["conclusion"] == c) for c in ("protective", "no effect", "harmful", "cannot determine")},
        "secondary_initiator": sum(1 for r in rr if r.get("secondary_initiator")),
        "mentions_design_bias": sum(1 for r in rr if r["mentions_design_bias"]),
    }
json.dump(out, open(sys.argv[3], "w"), indent=1, ensure_ascii=False)
print(json.dumps(out["summary"], indent=1, ensure_ascii=False))
