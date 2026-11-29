"""Run T2 pilot agent analyses with the Codex CLI (ChatGPT subscription, isolated CODEX_HOME).
Usage: python3 -I code/pilot_t2_runner.py <pilot_root> <plan: main|addons|test> [max_workers]
Each run: fresh folder with the arm's data pack, codebook, .Rprofile; codex exec with explicit model and effort;
no network; events, final JSON, usage, and timing saved. Stops launching new runs if a usage limit is hit.
"""
import concurrent.futures as cf, json, os, shutil, subprocess, sys, threading, time

PILOT = os.path.abspath(sys.argv[1]); PLAN = sys.argv[2]
MAXW = int(sys.argv[3]) if len(sys.argv) > 3 else 4
CB = "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex"
CODEX_HOME = os.path.expanduser("~/.codex-t2-pilot")
VENV_BIN = os.path.join(PILOT, "env", "pyvenv", "bin")
RLIB = os.path.join(PILOT, "env", "Rlib")
TIMEOUT = 45 * 60
STOP = threading.Event()
LOCK = threading.Lock()

def plan_runs():
    runs = []
    if PLAN == "test":
        runs.append(("q1", "U", "gpt-6.2-astra", "high", "test01"))
    elif PLAN == "main":
        for i in range(1, 21):
            for q, a in (("q1", "U"), ("q1", "M"), ("q2", "U"), ("q2", "M")):
                runs.append((q, a, "gpt-6.2-astra", "high", f"{i:02d}"))
    elif PLAN == "addons":
        for i in range(1, 11):
            runs.append(("q1", "U", "gpt-6.2-sol", "low", f"{i:02d}"))
            runs.append(("q1", "M", "gpt-6.2-sol", "low", f"{i:02d}"))
        for i in range(1, 11):
            runs.append(("q1", "M", "gpt-6.2-astra", "ultra", f"{i:02d}"))
    return runs

def run_one(q, arm, model, effort, rep):
    rid = f"{q}_{arm}_{model}_{effort}_{rep}"
    rdir = os.path.join(PILOT, "runs", rid)
    meta_p = os.path.join(rdir, "meta.json")
    if os.path.exists(meta_p) and json.load(open(meta_p)).get("status") == "done":
        return rid, "skip"
    if STOP.is_set():
        return rid, "deferred"
    if os.path.exists(rdir):
        shutil.rmtree(rdir)
    os.makedirs(rdir)
    pack = os.path.join(PILOT, "packs", f"{q}_{arm}")
    for f in os.listdir(pack):
        shutil.copy(os.path.join(pack, f), rdir)
    with open(os.path.join(rdir, ".Rprofile"), "w") as f:
        f.write(f'.libPaths(c("{RLIB}", .libPaths()))\n')
    prompt = open(os.path.join(PILOT, "prompts", f"{q}_{arm}.txt")).read()
    schema = os.path.join(PILOT, "prompts", "schema.json")
    last = os.path.join(rdir, "_last_message.json")
    env = dict(os.environ)
    env.update({"CODEX_HOME": CODEX_HOME, "PATH": VENV_BIN + os.pathsep + env.get("PATH", ""),
                "R_LIBS_USER": RLIB, "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"})
    cmd = ["nice", "-n", "10", CB, "exec", "--ephemeral", "--skip-git-repo-check", "--ignore-rules",
           "-s", "workspace-write", "-c", "sandbox_workspace_write.network_access=false", "-c", "features.memories=false",
           "-m", model, "-c", f'model_reasoning_effort="{effort}"', "--json", "-o", last,
           "--output-schema", schema, "-C", rdir, "-"]
    t0 = time.time(); status = "done"; err = None
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=TIMEOUT, env=env, cwd=rdir)
        stdout, stderr, code = p.stdout, p.stderr, p.returncode
    except subprocess.TimeoutExpired as e:
        stdout = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        stderr = e.stderr.decode() if isinstance(e.stderr, bytes) else (e.stderr or "")
        code, status, err = None, "timeout", "timeout"
    open(os.path.join(rdir, "_events.jsonl"), "w").write(stdout)
    open(os.path.join(rdir, "_stderr.txt"), "w").write(stderr)
    usage = {}; turns = 0
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("type") == "turn.completed":
            turns += 1
            for k, v in (ev.get("usage") or {}).items():
                usage[k] = usage.get(k, 0) + (v or 0)
        if ev.get("type") in ("turn.failed", "error"):
            err = json.dumps(ev)[:800]
    low = (stderr + " " + (err or "")).lower()
    if any(s in low for s in ("usage limit", "rate limit", "quota", "too many requests", "429")):
        status = "limit"; STOP.set()
    result = None
    if os.path.exists(last):
        try:
            result = json.load(open(last))
        except Exception as ex:
            err = (err or "") + f" | parse: {ex!r}"
    if result is None and status == "done":
        status = "no_result"
    meta = {"run_id": rid, "question": q, "arm": arm, "model": model, "effort": effort, "rep": rep,
            "status": status, "exit_code": code, "seconds": round(time.time() - t0, 1), "usage": usage,
            "turns_completed": turns, "error": err, "cli": "codex-cli 0.171.0-alpha.13.2",
            "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0))}
    json.dump(meta, open(meta_p, "w"), indent=2)
    if result is not None:
        json.dump(result, open(os.path.join(rdir, "result.json"), "w"), indent=2)
    with LOCK:
        print(rid, status, meta["seconds"], usage.get("input_tokens"), usage.get("output_tokens"), flush=True)
    return rid, status

if __name__ == "__main__":
    runs = plan_runs()
    with cf.ThreadPoolExecutor(max_workers=MAXW) as ex:
        futs = []
        for r in runs:
            futs.append(ex.submit(run_one, *r))
            time.sleep(2)
        for f in futs:
            f.result()
    print("STOPPED_FOR_LIMIT" if STOP.is_set() else "ALL_SUBMITTED_DONE", flush=True)
