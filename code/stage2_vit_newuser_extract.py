"""Stage 2 post hoc (2026-12-08, user-approved): duration of supplement use for the recent-initiator analysis of the
vitamin D, E, and C questions (code/stage2_vit_newuser.R). Reads only the 30-day supplement files (DSQIDS, 2007-2018)
and the supplement product database (DSPI, DSII): no outcomes.

For each participant and nutrient, the nutrient-containing products are the reported products with a positive amount of
the nutrient and a valid number of days taken in the past 30 days (DSD103 1-30, the products that enter the 30-day
average): vitamin D DSQIVD > 0, vitamin C DSQIVC > 0, vitamin E a positive amount in the product database (same mapping
as code/stage2_base.py). DSD090 is the number of days the participant has taken the product or a similar product;
7777777 (refused) and 9999999 (don't know) are missing.
Output per SEQN and nutrient X in (D, E, C): X_N (number of nutrient-containing products), X_MAXDUR (longest known
duration in days, blank if none known), X_MISS (number of nutrient-containing products with missing duration).
Usage: python3 -I code/stage2_vit_newuser_extract.py <nhanes_root> <out_csv>
"""
import os, sys
import numpy as np, pandas as pd

ROOT, OUT = sys.argv[1], sys.argv[2]
CYC = [("2007", "_E"), ("2009", "_F"), ("2011", "_G"), ("2013", "_H"), ("2015", "_I"), ("2017", "_J")]

# vitamin E per serving in the product database (identical to code/stage2_base.py)
pi = pd.read_sas(os.path.join(ROOT, "1999_DSPI", "DSPI.xpt"), format="xport", encoding="latin-1")
ii = pd.read_sas(os.path.join(ROOT, "1999_DSII", "DSII.xpt"), format="xport", encoding="latin-1")
ing = ii.DSDINGR.astype(str).str.upper().str.strip()
ve = ii[ing.str.startswith("VITAMIN E")].copy()
ve["iu"] = np.where(ve.DSDUNIT == 2, ve.DSDQTY, np.where(ve.DSDUNIT == 1, ve.DSDQTY * 1.49, np.nan))
ve_p = ve.groupby("DSDPID").iu.sum(min_count=1).rename("ve_iu_serv").reset_index()
pi["sid"] = pi.DSDSUPID.astype(str).str.strip()
sid_map = pi[["sid", "DSDPID"]].drop_duplicates("sid")

frames = []
for year, suf in CYC:
    d = pd.read_sas(os.path.join(ROOT, f"{year}_DSQIDS{suf}", f"DSQIDS{suf}.xpt"), format="xport", encoding="latin-1")
    for c in ("DSD090", "DSD103", "DSQIVD", "DSQIVC"):
        d[c] = d[c].where(d[c].isna() | (d[c].abs() > 1e-30), 0.0)
    if "DSDSUPID" in d.columns:
        d["sid"] = d.DSDSUPID.astype(str).str.strip()
        d = d.drop(columns=[c for c in ("DSDPID",) if c in d.columns]).merge(sid_map, on="sid", how="left")
    d = d.merge(ve_p, on="DSDPID", how="left")
    valid = d.DSD103.between(1, 30)
    dur = d.DSD090.where(~d.DSD090.isin([7777777, 9999999]))
    out = pd.DataFrame({"SEQN": d.SEQN.astype(int)})
    for X, has in (("D", d.DSQIVD > 0), ("E", d.ve_iu_serv > 0), ("C", d.DSQIVC > 0)):
        k = has & valid
        out[f"{X}_has"] = k.astype(int)
        out[f"{X}_dur"] = np.where(k, dur, np.nan)
        out[f"{X}_miss"] = (k & dur.isna()).astype(int)
    out["cycle"] = year
    frames.append(out)
    print(year, "products", len(d), "| D", int(out.D_has.sum()), "E", int(out.E_has.sum()), "C", int(out.C_has.sum()),
          "| missing duration D/E/C", int(out.D_miss.sum()), int(out.E_miss.sum()), int(out.C_miss.sum()))

a = pd.concat(frames, ignore_index=True)
res = a.groupby("SEQN").agg(**{f"{X}_{s}": (f"{X}_{c}", f) for X in ("D", "E", "C")
                               for s, c, f in (("N", "has", "sum"), ("MAXDUR", "dur", "max"), ("MISS", "miss", "sum"))}).reset_index()
res.to_csv(OUT, index=False)
for X in ("D", "E", "C"):
    u = res[res[f"{X}_N"] > 0]
    print(f"{X}: users of any amount {len(u)}; longest known duration <= 365 days {int((u[f'{X}_MAXDUR'] <= 365).sum())}; "
          f"any product with missing duration {int((u[f'{X}_MISS'] > 0).sum())}")
