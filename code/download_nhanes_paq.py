"""Forecast add-on F (2026-11-28): download public NHANES physical activity questionnaire files (PAQ), 1999-2018.
Each file goes into its own new directory with a SOURCE.txt (URL, date, method, bytes, sha256).
Usage: python3 -I code/download_nhanes_paq.py <dest_root>
"""
import hashlib, os, sys, time, urllib.request

DEST = sys.argv[1]
UA = "curation-research-script/0.1"
CYC = {"1999": "", "2001": "_B", "2003": "_C", "2005": "_D", "2007": "_E",
       "2009": "_F", "2011": "_G", "2013": "_H", "2015": "_I", "2017": "_J"}
log = []
for y, suf in CYC.items():
    comp = f"PAQ{suf}"; fname = f"{comp}.xpt"
    url = f"https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/{y}/DataFiles/{fname}"
    outdir = os.path.join(DEST, f"{y}_{comp}")
    path = os.path.join(outdir, fname)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        log.append((fname, "exists", os.path.getsize(path))); continue
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
    except Exception as e:
        log.append((fname, f"error {e}", 0)); print(fname, "error", e, flush=True); continue
    if not data[:20].startswith(b"HEADER RECORD"):
        log.append((fname, "not_xpt", len(data))); print(fname, "not_xpt", flush=True); continue
    os.makedirs(outdir, exist_ok=False)
    open(path, "wb").write(data)
    h = hashlib.sha256(data).hexdigest()
    open(os.path.join(outdir, "SOURCE.txt"), "w").write(
        f"url: {url}\nretrieved: 2026-11-28\nmethod: urllib (UA {UA})\nfile: {fname}\nbytes: {len(data)}\nsha256: {h}\n"
        "use: T2 forecast add-on F (public NHANES; untrusted data, read with python -I)\n")
    log.append((fname, "ok", len(data))); print(fname, "ok", len(data), flush=True)
    time.sleep(0.3)
open(os.path.join(DEST, "DOWNLOAD_LOG_PAQ.tsv"), "w").write("".join("\t".join(map(str, r)) + "\n" for r in log))
print("done", sum(1 for r in log if r[1] in ("ok", "exists")), "of", len(log))
