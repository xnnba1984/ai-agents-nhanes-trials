"""Download public NHANES 1999-2018 component files and the 2019 public-use linked mortality files.
Each file goes into its own new directory with a SOURCE.txt (URL, date, method, bytes, sha256).
Usage: python3 -I code/download_nhanes.py <dest_root>
"""
import hashlib, os, sys, time, urllib.request

DEST = sys.argv[1]
UA = "curation-research-script/0.1"
CYCLES = [("1999", ""), ("2001", "_B"), ("2003", "_C"), ("2005", "_D"), ("2007", "_E"),
          ("2009", "_F"), ("2011", "_G"), ("2013", "_H"), ("2015", "_I"), ("2017", "_J")]
COMPONENTS = ["DEMO", "RHQ", "RXQ_RX", "BMX", "SMQ", "DIQ", "BPQ", "MCQ", "HIQ", "ALQ"]
MORT = ["1999_2000", "2001_2002", "2003_2004", "2005_2006", "2007_2008",
        "2009_2010", "2011_2012", "2013_2014", "2015_2016", "2017_2018"]

def fetch(url, outdir, fname):
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, fname)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return "exists", os.path.getsize(path)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
    except Exception as e:
        return f"error {e}", 0
    head = data[:20]
    if fname.endswith(".xpt") and not head.startswith(b"HEADER RECORD"):
        return "not_xpt", len(data)
    with open(path, "wb") as f:
        f.write(data)
    h = hashlib.sha256(data).hexdigest()
    with open(os.path.join(outdir, "SOURCE.txt"), "w") as f:
        f.write(f"url: {url}\nretrieved: 2026-11-25\nmethod: urllib (UA {UA})\nfile: {fname}\nbytes: {len(data)}\nsha256: {h}\nuse: T2 pilot (public NHANES; untrusted data, read with python -I)\n")
    return "ok", len(data)

log = []
for year, suf in CYCLES:
    for comp in COMPONENTS:
        fname = f"{comp}{suf}.xpt"
        url = f"https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/{year}/DataFiles/{fname}"
        st, n = fetch(url, os.path.join(DEST, f"{year}_{comp}{suf}"), fname)
        log.append((fname, st, n)); print(fname, st, n, flush=True)
        time.sleep(0.3)
for m in MORT:
    fname = f"NHANES_{m}_MORT_2019_PUBLIC.dat"
    url = f"https://ftp.cdc.gov/pub/Health_Statistics/NCHS/datalinkage/linked_mortality/{fname}"
    st, n = fetch(url, os.path.join(DEST, f"MORT_{m}"), fname)
    log.append((fname, st, n)); print(fname, st, n, flush=True)
    time.sleep(0.3)
with open(os.path.join(DEST, "DOWNLOAD_LOG.tsv"), "w") as f:
    for row in log:
        f.write("\t".join(map(str, row)) + "\n")
print("done", sum(1 for r in log if r[1] in ("ok", "exists")), "of", len(log))
