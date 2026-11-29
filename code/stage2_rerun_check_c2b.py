"""Stage 2, step E, C2B version (qwen3.8:27b, slim harness): re-execute a random 10% of valid C2B runs in clean folders.
Derived from code/stage2_rerun_check.py on 2026-11-26, before any C2B result was read; only the run pool and the seed differ.
For each sampled run: fresh copy of the data pack plus the agent's code files; run each code file in the listed order
(Rscript for .R, the project Python for .py) with one thread; collect stdout/stderr and new text files; look for the
reported hazard ratio and both CI bounds (tolerance 0.0015 after rounding to 3 decimals).
Usage: python3 -I code/stage2_rerun_check_c2b.py <pilot_root> <out_json> [fraction]
"""
import json, os, random, re, shutil, subprocess, sys, time

PILOT = os.path.abspath(sys.argv[1]); OUTJ = sys.argv[2]
FRAC = float(sys.argv[3]) if len(sys.argv) > 3 else 0.10
S2 = os.path.join(PILOT, "stage2"); RUNS = os.path.join(PILOT, "runs")
PY = os.path.join(PILOT, "env", "pyvenv", "bin", "python")
RLIB = os.path.join(PILOT, "env", "Rlib")
random.seed(20261126)
NUM = re.compile(r"-?\d+\.\d+(?:[eE]-?\d+)?")

def floats(text):
    out = []
    for m in NUM.findall(text):
        try:
            out.append(float(m))
        except ValueError:
            pass
    return out

def near(vals, x, tol=0.0015):
    x = round(x, 3)
    return any(abs(v - x) <= tol for v in vals)

plan = json.load(open(os.path.join(S2, "run_plan_addendum.json")))
pool = []
for p in plan:
    if p["phase"] != "C2B":
        continue
    rd = os.path.join(RUNS, p["run_id"])
    try:
        meta = json.load(open(os.path.join(rd, "meta.json"))); res = json.load(open(os.path.join(rd, "result.json")))
    except Exception:
        continue
    if meta.get("status") != "done":
        continue
    hr, lo, hi = res.get("hazard_ratio"), res.get("ci_lower"), res.get("ci_upper")
    if not all(isinstance(v, (int, float)) for v in (hr, lo, hi)) or not (0 < lo < hr < hi):
        continue
    files = [f for f in (res.get("code_files") or []) if os.path.exists(f if os.path.isabs(f) else os.path.join(rd, f))]
    if files:
        pool.append((p, rd, res, files))
k = max(1, round(FRAC * len(pool)))
sample = random.sample(pool, k)
results = []
for p, rd, res, files in sample:
    cdir = os.path.join(S2, "rerun", p["run_id"])
    if os.path.exists(cdir):
        shutil.rmtree(cdir)
    os.makedirs(cdir)
    pack = os.path.join(S2, "packs", p["pack"])
    for f in os.listdir(pack):
        subprocess.run(["cp", "-c", os.path.join(pack, f), os.path.join(cdir, f)])
    open(os.path.join(cdir, ".Rprofile"), "w").write(f'.libPaths(c("{RLIB}", .libPaths()))\n')
    rels = []
    for f in files:
        src = f if os.path.isabs(f) else os.path.join(rd, f)
        rel = os.path.relpath(src, rd) if src.startswith(rd) else os.path.basename(src)
        os.makedirs(os.path.dirname(os.path.join(cdir, rel)) or cdir, exist_ok=True)
        shutil.copy(src, os.path.join(cdir, rel)); rels.append(rel)
    for extra in os.listdir(rd):  # helper scripts the listed files may source or import
        if extra.endswith((".py", ".R", ".r")) and extra not in rels and not os.path.exists(os.path.join(cdir, extra)):
            shutil.copy(os.path.join(rd, extra), os.path.join(cdir, extra))
    before = set(os.listdir(cdir))
    env = dict(os.environ, OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1", R_LIBS_USER=RLIB)
    log, ok_exec, t0 = "", True, time.time()
    for rel in rels:
        cmd = ["nice", "-n", "10", "Rscript", rel] if rel.lower().endswith(".r") else ["nice", "-n", "10", PY, rel]
        try:
            r = subprocess.run(cmd, cwd=cdir, capture_output=True, text=True, timeout=900, env=env)
            log += f"\n### {rel} exit {r.returncode}\n" + r.stdout[-20000:] + "\n" + r.stderr[-5000:]
            ok_exec = ok_exec and r.returncode == 0
        except subprocess.TimeoutExpired:
            log += f"\n### {rel} TIMEOUT\n"; ok_exec = False
    text = log
    for f in set(os.listdir(cdir)) - before:
        pth = os.path.join(cdir, f)
        if os.path.isfile(pth) and f.lower().endswith((".csv", ".json", ".txt", ".md", ".tsv", ".log")) and os.path.getsize(pth) < 3_000_000:
            text += "\n" + open(pth, errors="ignore").read()
    vals = floats(text)
    hr_ok, lo_ok, hi_ok = near(vals, res["hazard_ratio"]), near(vals, res["ci_lower"]), near(vals, res["ci_upper"])
    status = "reproduced" if (hr_ok and lo_ok and hi_ok) else ("hr_only" if hr_ok else ("ran_not_found" if ok_exec else "error"))
    open(os.path.join(cdir, "_rerun_log.txt"), "w").write(log)
    results.append({"run_id": p["run_id"], "status": status, "exec_ok": ok_exec, "seconds": round(time.time() - t0, 1),
                    "reported": [res["hazard_ratio"], res["ci_lower"], res["ci_upper"]], "files": rels})
    print(p["run_id"], status, flush=True)
summ = {s: sum(r["status"] == s for r in results) for s in ("reproduced", "hr_only", "ran_not_found", "error")}
json.dump({"pool": len(pool), "sampled": len(results), "summary": summ, "runs": results}, open(OUTJ, "w"), indent=1)
print("summary", summ, "of", len(results))
