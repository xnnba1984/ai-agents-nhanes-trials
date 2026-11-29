"""Stage 2: build the internal person-level base table (not given to agents).
Sources: public NHANES 1999-2018 files and the 2019 public-use linked mortality files under <nhanes_root>.
Derived: statin and PPI use (RXQ_RX), supplemental vitamin D/folic acid (DSQTOT, 30-day average per day),
supplemental vitamin E (IU/day) and beta-carotene (mg/day) from DSQIDS + DSPI/DSII (30-day average),
serum 25(OH)D (VID), preventive aspirin (RXQASA), underlying cause of death (UCOD_LEADING).
Usage: python -I code/stage2_base.py <nhanes_root> <out_csv>
"""
import os, sys
import numpy as np, pandas as pd

ROOT, OUT = sys.argv[1], sys.argv[2]
CYC = [("1999", ""), ("2001", "_B"), ("2003", "_C"), ("2005", "_D"), ("2007", "_E"),
       ("2009", "_F"), ("2011", "_G"), ("2013", "_H"), ("2015", "_I"), ("2017", "_J")]
MORT = ["1999_2000", "2001_2002", "2003_2004", "2005_2006", "2007_2008", "2009_2010",
        "2011_2012", "2013_2014", "2015_2016", "2017_2018"]
STATINS = ["ATORVASTATIN", "SIMVASTATIN", "PRAVASTATIN", "ROSUVASTATIN", "LOVASTATIN",
           "FLUVASTATIN", "PITAVASTATIN", "CERIVASTATIN"]
PPIS = ["OMEPRAZOLE", "ESOMEPRAZOLE", "LANSOPRAZOLE", "DEXLANSOPRAZOLE", "PANTOPRAZOLE", "RABEPRAZOLE"]

def xpt(year, comp, suf, cols=None):
    p = os.path.join(ROOT, f"{year}_{comp}{suf}", f"{comp}{suf}.xpt")
    if not os.path.exists(p):
        return None
    d = pd.read_sas(p, format="xport", encoding="latin-1")
    if cols is not None:
        d = d[[c for c in cols if c in d.columns]]
    return d

def lmf(m):
    p = os.path.join(ROOT, f"MORT_{m}", f"NHANES_{m}_MORT_2019_PUBLIC.dat")
    colspecs = [(0, 6), (14, 15), (15, 16), (16, 19), (19, 20), (20, 21), (42, 45), (45, 48)]
    names = ["SEQN", "ELIGSTAT", "MORTSTAT", "UCOD_LEADING", "DIABETES_MCOD", "HYPERTEN_MCOD", "PERMTH_INT", "PERMTH_EXM"]
    return pd.read_fwf(p, colspecs=colspecs, names=names, na_values=["."])

# supplement database: per-serving amounts by product (DSDPID)
pi = pd.read_sas(os.path.join(ROOT, "1999_DSPI", "DSPI.xpt"), format="xport", encoding="latin-1")
ii = pd.read_sas(os.path.join(ROOT, "1999_DSII", "DSII.xpt"), format="xport", encoding="latin-1")
ing = ii.DSDINGR.astype(str).str.upper().str.strip()
# vitamin E per serving in IU: unit 2 = IU; unit 1 = mg (x1.49, d-alpha-tocopherol, conservative)
ve = ii[ing.str.startswith("VITAMIN E")].copy()
ve["iu"] = np.where(ve.DSDUNIT == 2, ve.DSDQTY, np.where(ve.DSDUNIT == 1, ve.DSDQTY * 1.49, np.nan))
ve_p = ve.groupby("DSDPID").iu.sum(min_count=1).rename("ve_iu_serv")
# beta-carotene per serving in mg
bc = ii[ing.str.contains("BETA CAROTENE") | ing.str.contains("ALPHA & BETA CAROTENE") | ing.str.contains("ALPHA CAROTENE & BETA CAROTENE")].copy()
va = ii[ing == "VITAMIN A"].copy()
va_iu = va[va.DSDUNIT == 2].groupby("DSDPID").DSDQTY.sum().rename("va_iu")
va_mcg = va[va.DSDUNIT == 4].groupby("DSDPID").DSDQTY.sum().rename("va_mcg")
bc = bc.merge(va_iu, on="DSDPID", how="left").merge(va_mcg, on="DSDPID", how="left")
pct = bc.DSDUNIT == 3
bc["mg"] = np.select(
    [pct & bc.va_iu.notna(), pct & bc.va_iu.isna() & bc.va_mcg.notna(), bc.DSDUNIT == 2, bc.DSDUNIT == 1, bc.DSDUNIT == 4],
    [bc.DSDQTY / 100 * bc.va_iu * 0.6 / 1000, bc.DSDQTY / 100 * bc.va_mcg * 2 / 1000, bc.DSDQTY * 0.6 / 1000, bc.DSDQTY, bc.DSDQTY / 1000],
    default=np.nan)
bc_p = bc.groupby("DSDPID").mg.sum(min_count=1).rename("bc_mg_serv")
prod = pd.concat([ve_p, bc_p], axis=1).reset_index()
pi["sid"] = pi.DSDSUPID.astype(str).str.strip()
sid_map = pi[["sid", "DSDPID"]].drop_duplicates("sid")

frames = []
for (year, suf), m in zip(CYC, MORT):
    d = xpt(year, "DEMO", suf, ["SEQN", "SDDSRVYR", "RIAGENDR", "RIDAGEYR", "RIDRETH1", "DMDEDUC2", "INDFMPIR",
                                "DMDMARTL", "SDMVPSU", "SDMVSTRA", "WTINT2YR", "WTMEC2YR", "WTINT4YR", "WTMEC4YR"])
    for comp, cols in (("BMX", ["SEQN", "BMXBMI"]), ("SMQ", ["SEQN", "SMQ020", "SMQ040"]), ("DIQ", ["SEQN", "DIQ010"]),
                       ("BPQ", ["SEQN", "BPQ020"]), ("MCQ", ["SEQN", "MCQ160B", "MCQ160C", "MCQ160D", "MCQ160E", "MCQ160F", "MCQ220"]),
                       ("HIQ", ["SEQN", "HID010", "HIQ011"]), ("ALQ", ["SEQN", "ALQ101", "ALQ110", "ALQ120Q", "ALQ111", "ALQ121"]),
                       ("RHQ", ["SEQN", "RHQ540"])):
        x = xpt(year, comp, suf, cols)
        if x is not None:
            d = d.merge(x, on="SEQN", how="left")
    rx = xpt(year, "RXQ_RX", suf)
    namecol = "RXDDRUG" if "RXDDRUG" in rx.columns else "RXD240B"
    usecol = "RXDUSE" if "RXDUSE" in rx.columns else "RXD030"
    names = rx[namecol].astype(str).str.upper()
    st_ids = set(rx.loc[names.apply(lambda s: any(n in s for n in STATINS)), "SEQN"])
    ppi_ids = set(rx.loc[names.apply(lambda s: any(n in s for n in PPIS)), "SEQN"])
    use = rx.groupby("SEQN")[usecol].first()
    d["_rxuse"] = d.SEQN.map(use)
    rep = d._rxuse.isin([1, 2])
    d["STATIN_USE"] = np.where(rep, d.SEQN.isin(st_ids).astype(float), np.nan)
    d["PPI_USE"] = np.where(rep, d.SEQN.isin(ppi_ids).astype(float), np.nan)
    # supplements (2007-2018)
    tot = xpt(year, "DSQTOT", suf, ["SEQN", "DSD010", "DSQTVD", "DSQTFA", "DSQTVB12", "DSQTVC"])
    if tot is not None:
        d = d.merge(tot, on="SEQN", how="left")
        ids = xpt(year, "DSQIDS", suf)
        if "DSDSUPID" in ids.columns:
            ids["sid"] = ids.DSDSUPID.astype(str).str.strip()
            ids = ids.merge(sid_map, on="sid", how="left")
        ids = ids.merge(prod, on="DSDPID", how="left")
        f = ids.DSDACTSS * ids.DSD103 / 30
        ids["ve_iu_day"] = ids.ve_iu_serv.fillna(0) * f
        ids["bc_mg_day"] = ids.bc_mg_serv.fillna(0) * f
        ids["unmapped"] = ids.DSDPID.isna().astype(int)
        agg = ids.groupby("SEQN").agg(VE_IU_DAY=("ve_iu_day", "sum"), BC_MG_DAY=("bc_mg_day", "sum"),
                                      DS_UNMAPPED=("unmapped", "sum")).reset_index()
        d = d.merge(agg, on="SEQN", how="left")
        took = d.DSD010 == 1
        none = d.DSD010 == 2
        for c in ["VE_IU_DAY", "BC_MG_DAY"]:
            d.loc[none, c] = 0.0
            d.loc[~(took | none), c] = np.nan
        d.loc[none, ["DSQTVD", "DSQTFA", "DSQTVB12", "DSQTVC"]] = 0.0
    vid = xpt(year, "VID", suf)
    if vid is not None:
        col = "LBXVIDMS" if "LBXVIDMS" in vid.columns else "LBDVIDMS"
        d = d.merge(vid[["SEQN", col]].rename(columns={col: "SERUM_25OHD"}), on="SEQN", how="left")
    asa = xpt(year, "RXQASA", suf, ["SEQN", "RXQ510", "RXQ515", "RXQ520", "RXD530"])
    if asa is not None:
        d = d.merge(asa, on="SEQN", how="left")
    d = d.merge(lmf(m), on="SEQN", how="left")
    frames.append(d)

allp = pd.concat(frames, ignore_index=True)
allp["SEQN"] = allp.SEQN.astype(int)
allp.to_csv(OUT, index=False)
print("rows", len(allp), "cols", allp.shape[1])
print("UCOD_LEADING by cycle (deaths):")
dd = allp[allp.MORTSTAT == 1]
print(pd.crosstab(dd.SDDSRVYR, dd.UCOD_LEADING.fillna(-1)).to_string())
