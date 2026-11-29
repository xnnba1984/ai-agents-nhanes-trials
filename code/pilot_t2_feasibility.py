"""Quick feasibility counts for the two T2 pilot questions (public NHANES 1999-2018 + 2019 public LMF)."""
import glob, os, sys
import pandas as pd

ROOT = sys.argv[1]
CYC = [("1999", ""), ("2001", "_B"), ("2003", "_C"), ("2005", "_D"), ("2007", "_E"),
       ("2009", "_F"), ("2011", "_G"), ("2013", "_H"), ("2015", "_I"), ("2017", "_J")]
MORT = ["1999_2000", "2001_2002", "2003_2004", "2005_2006", "2007_2008", "2009_2010",
        "2011_2012", "2013_2014", "2015_2016", "2017_2018"]

def xpt(year, comp, suf):
    p = os.path.join(ROOT, f"{year}_{comp}{suf}", f"{comp}{suf}.xpt")
    return pd.read_sas(p, format="xport") if os.path.exists(p) else None

def lmf(m):
    p = os.path.join(ROOT, f"MORT_{m}", f"NHANES_{m}_MORT_2019_PUBLIC.dat")
    colspecs = [(0, 6), (14, 15), (15, 16), (16, 19), (42, 45), (45, 48)]
    names = ["SEQN", "ELIGSTAT", "MORTSTAT", "UCOD_LEADING", "PERMTH_INT", "PERMTH_EXM"]
    d = pd.read_fwf(p, colspecs=colspecs, names=names, na_values=["."])
    return d

rows = []
statin_names = ["ATORVASTATIN", "SIMVASTATIN", "PRAVASTATIN", "ROSUVASTATIN", "LOVASTATIN", "FLUVASTATIN", "PITAVASTATIN", "CERIVASTATIN"]
for (year, suf), m in zip(CYC, MORT):
    demo = xpt(year, "DEMO", suf)[["SEQN", "RIAGENDR", "RIDAGEYR"]]
    rhq = xpt(year, "RHQ", suf)
    mort = lmf(m)
    d = demo.merge(mort, on="SEQN", how="left")
    has540 = rhq is not None and "RHQ540" in rhq.columns
    if has540:
        d = d.merge(rhq[["SEQN", "RHQ540"]], on="SEQN", how="left")
    q1 = d[(d.RIAGENDR == 2) & (d.RIDAGEYR >= 50) & (d.ELIGSTAT == 1)]
    q1a = q1[q1.RHQ540.isin([1, 2])] if has540 else q1.iloc[0:0]
    rx = xpt(year, "RXQ_RX", suf)
    drugcol = "RXDDRUG" if rx is not None and "RXDDRUG" in rx.columns else None
    if drugcol:
        names = rx[drugcol].astype(str).str.upper()
        statin_ids = set(rx.loc[names.apply(lambda s: any(n in s for n in statin_names)), "SEQN"])
    else:
        statin_ids = set()
    q2 = d[(d.RIDAGEYR >= 40) & (d.ELIGSTAT == 1)].copy()
    q2["statin"] = q2.SEQN.isin(statin_ids)
    acc = (q2.MORTSTAT == 1) & (q2.UCOD_LEADING == 4)
    rows.append({"cycle": year, "RHQ540_present": has540,
                 "Q1_women50_eligible": len(q1), "Q1_answered": len(q1a),
                 "Q1_ever_users": int((q1a.RHQ540 == 1).sum()) if has540 else 0,
                 "Q1_deaths": int((q1a.MORTSTAT == 1).sum()) if has540 else 0,
                 "Q2_adults40": len(q2), "Q2_statin_users": int(q2.statin.sum()),
                 "Q2_accident_deaths": int(acc.sum()), "Q2_accident_deaths_statin": int((acc & q2.statin).sum()),
                 "drugcol": drugcol})
df = pd.DataFrame(rows)
print(df.to_string(index=False))
q2_rows = df[df.cycle.astype(int) <= 2013]
print("\nQ1 totals (1999-2018): answered", df.Q1_answered.sum(), "ever users", df.Q1_ever_users.sum(), "deaths", df.Q1_deaths.sum())
print("Q2 totals (1999-2014): adults40", q2_rows.Q2_adults40.sum(), "statin users", q2_rows.Q2_statin_users.sum(),
      "accident deaths", q2_rows.Q2_accident_deaths.sum(), "among statin users", q2_rows.Q2_accident_deaths_statin.sum())
