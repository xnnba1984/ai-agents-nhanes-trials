"""Stage 2: download additional public NHANES files (supplements, serum vitamin D, preventive aspirin, supplement database).
Each file goes into its own new directory with a SOURCE.txt (URL, date, method, bytes, sha256).
Usage: python3 -I code/download_nhanes_stage2.py <dest_root>
"""
import hashlib, os, sys, time, urllib.request

DEST = sys.argv[1]
UA = "curation-research-script/0.1"
CYC = {"1999": "", "2001": "_B", "2003": "_C", "2005": "_D", "2007": "_E",
       "2009": "_F", "2011": "_G", "2013": "_H", "2015": "_I", "2017": "_J"}
WANT = []
for y in ["2007", "2009", "2011", "2013", "2015", "2017"]:
    WANT += [(y, f"DSQTOT{CYC[y]}"), (y, f"DSQIDS{CYC[y]}")]
for y in ["2001", "2003", "2005", "2007", "2009", "2011", "2013", "2015", "2017"]:
    WANT.append((y, f"VID{CYC[y]}"))
for y in ["2011", "2013", "2015", "2017"]:
    WANT.append((y, f"RXQASA{CYC[y]}"))
# supplement database files (product, ingredient, blend), cycle-independent
for y in ["1999"]:  # supplement database files are listed under the 1999 path
    WANT += [(y, "DSPI"), (y, "DSII"), (y, "DSBI")]

def fetch(url, outdir, fname):
    path = os.path.join(outdir, fname)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return "exists", os.path.getsize(path)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
    except Exception as e:
        return f"error {e}", 0
    if not data[:20].startswith(b"HEADER RECORD"):
        return "not_xpt", len(data)
    os.makedirs(outdir, exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    h = hashlib.sha256(data).hexdigest()
    with open(os.path.join(outdir, "SOURCE.txt"), "w") as f:
        f.write(f"url: {url}\nretrieved: 2026-11-25\nmethod: urllib (UA {UA})\nfile: {fname}\nbytes: {len(data)}\nsha256: {h}\nuse: T2 stage 2 (public NHANES; untrusted data, read with python -I)\n")
    return "ok", len(data)

log = []
for y, comp in WANT:
    fname = f"{comp}.xpt"
    url = f"https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/{y}/DataFiles/{fname}"
    st, n = fetch(url, os.path.join(DEST, f"{y}_{comp}"), fname)
    log.append((fname, st, n)); print(fname, st, n, flush=True)
    time.sleep(0.3)
with open(os.path.join(DEST, "DOWNLOAD_LOG_STAGE2.tsv"), "w") as f:
    for row in log:
        f.write("\t".join(map(str, row)) + "\n")
print("done", sum(1 for r in log if r[1] in ("ok", "exists")), "of", len(log))
