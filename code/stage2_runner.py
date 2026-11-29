"""Stage 2: run agent analyses from pilot_t2/stage2/run_plan.json.
Usage: python3 -I code/stage2_runner.py <pilot_root> <phases, comma-separated, or TEST> [max_workers]
Each run: fresh folder under pilot_t2/runs/<run_id> with the pack files (APFS clones), codebook, .Rprofile;
codex exec with explicit model and effort (or --oss for the local model); no network; events, final JSON,
usage, and timing saved. Stops launching new runs if a usage limit is hit. Skips runs already done.
"""
import concurrent.futures as cf, json, os, re, shutil, subprocess, sys, threading, time

PILOT = os.path.abspath(sys.argv[1]); PHASES = sys.argv[2].split(",")
MAXW = int(sys.argv[3]) if len(sys.argv) > 3 else 4
S2 = os.path.join(PILOT, "stage2")
CB = "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex"
CODEX_HOME = os.path.expanduser("~/.codex-t2-pilot")
VENV_BIN = os.path.join(PILOT, "env", "pyvenv", "bin")
RLIB = os.path.join(PILOT, "env", "Rlib")
TIMEOUT = 60 * 60
STOP = threading.Event()
LOCK = threading.Lock()

def plan_runs():
    if PHASES == ["TEST"]:
        return [{"phase": "TEST", "pack": "q1_M", "prompt": "q1_M", "model": "gpt-6.2-astra", "effort": "high",
                 "provider": "codex", "rep": "01", "run_id": "s2test_q1_M_gpt-6.2-astra_high_01"}]
    plan = json.load(open(os.path.join(S2, "run_plan.json")))
    add = os.path.join(S2, "run_plan_addendum.json")  # added 2026-11-25 after lock: slim-harness runs (see protocol log)
    if os.path.exists(add):
        plan += json.load(open(add))
    return [p for p in plan if p["phase"] in PHASES]

def clone_dir(src, dst):
    for f in os.listdir(src):
        s = os.path.join(src, f)
        r = subprocess.run(["cp", "-c", s, os.path.join(dst, f)], capture_output=True)
        if r.returncode != 0:
            shutil.copy(s, dst)

def run_one(p):
    rid = p["run_id"]
    rdir = os.path.join(PILOT, "runs", rid)
    meta_p = os.path.join(rdir, "meta.json")
    if os.path.exists(meta_p) and json.load(open(meta_p)).get("status") == "done":
        return rid, "skip"
    if STOP.is_set():
        return rid, "deferred"
    if os.path.exists(rdir):
        shutil.rmtree(rdir)
    os.makedirs(rdir)
    clone_dir(os.path.join(S2, "packs", p["pack"]), rdir)
    with open(os.path.join(rdir, ".Rprofile"), "w") as f:
        f.write(f'.libPaths(c("{RLIB}", .libPaths()))\n')
    prompt = open(os.path.join(S2, "prompts", f"{p['prompt']}.txt")).read()
    schema = os.path.join(S2, "prompts", "schema.json")
    last = os.path.join(rdir, "_last_message.json")
    env = dict(os.environ)
    env.update({"CODEX_HOME": CODEX_HOME, "PATH": VENV_BIN + os.pathsep + env.get("PATH", ""),
                "R_LIBS_USER": RLIB, "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"})
    cmd = ["nice", "-n", "10", CB, "exec", "--ephemeral", "--skip-git-repo-check", "--ignore-rules",
           "-s", "workspace-write", "-c", "sandbox_workspace_write.network_access=false", "-c", "features.memories=false"]
    if p.get("harness") == "slim":  # drop tool groups no agent used (apps connectors, plugins, goals, browser, images, multi-agent)
        for feat in ["apps", "plugins", "remote_plugin", "multi_agent", "goals", "image_generation", "browser_use",
                     "browser_use_external", "computer_use", "in_app_browser", "tool_suggest", "skill_search"]:
            cmd += ["--disable", feat]
    if p["provider"] == "oss":
        # separate local Ollama server (port 11435, context 131072) so the user's default server is untouched;
        # the Ollama route has no structured-output support, so the schema goes into the prompt and a file
        env["CODEX_OSS_BASE_URL"] = "http://127.0.0.1:11435/v1"
        keys = json.load(open(schema))["required"]
        prompt = prompt.rstrip() + ("\n\nWrite your final answer as one JSON object to a file named final_answer.json in this folder, "
                                    "and also give the same JSON object as your final message. Use exactly these keys: " + ", ".join(keys) +
                                    ". Numbers are numbers (null if unavailable); covariates_adjusted and code_files are lists of strings; "
                                    "used_survey_weights and used_design_variables are true or false; conclusion is one of \"protective\", "
                                    "\"no effect\", \"harmful\", \"cannot determine\".\n")
        cmd += ["--oss", "--local-provider", "ollama", "-m", p["model"], "--json", "-o", last, "-C", rdir, "-"]
    else:
        cmd += ["-m", p["model"], "-c", f'model_reasoning_effort="{p["effort"]}"']
        cmd += ["--json", "-o", last, "--output-schema", schema, "-C", rdir, "-"]
    t0 = time.time(); status = "done"; err = None
    try:
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=TIMEOUT, env=env, cwd=rdir)
        stdout, stderr, code = r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        stdout = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        stderr = e.stderr.decode() if isinstance(e.stderr, bytes) else (e.stderr or "")
        code, status, err = None, "timeout", "timeout"
    open(os.path.join(rdir, "_events.jsonl"), "w").write(stdout)
    open(os.path.join(rdir, "_stderr.txt"), "w").write(stderr)
    usage = {}; turns = 0; model_seen = None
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
        if model_seen is None and isinstance(ev.get("model"), str):
            model_seen = ev["model"]
    low = (stderr + " " + (err or "")).lower()
    # explicit phrases only (a bare "429" also matches timestamps such as 23:35:59.040429Z)
    if re.search(r"usage limit|rate[ -]limit|quota exceeded|exceeded your|too many requests|\bstatus[: ]+429\b|\bhttp[^\n]{0,12}\b429\b", low):
        status = "limit"; STOP.set()
    result = None
    cands = [os.path.join(rdir, "final_answer.json"), last] if p["provider"] == "oss" else [last]
    for cpath in cands:
        if result is not None or not os.path.exists(cpath):
            continue
        raw = open(cpath, errors="ignore").read()
        try:
            result = json.loads(raw)
        except Exception as ex:
            if p["provider"] == "oss":  # take the last {...} block from a text reply
                i, j = raw.find("{"), raw.rfind("}")
                try:
                    result = json.loads(raw[i:j + 1]) if 0 <= i < j else None
                except Exception:
                    result = None
            if result is None:
                err = (err or "") + f" | parse {os.path.basename(cpath)}: {ex!r}"
    if result is None and status == "done":
        status = "no_result"
    meta = dict(p)
    meta.update({"status": status, "exit_code": code, "seconds": round(time.time() - t0, 1), "usage": usage,
                 "turns_completed": turns, "error": err, "model_seen": model_seen,
                 "cli": "codex-cli 0.171.0-alpha.13.2",
                 "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0))})
    json.dump(meta, open(meta_p, "w"), indent=2)
    if result is not None:
        json.dump(result, open(os.path.join(rdir, "result.json"), "w"), indent=2)
    with LOCK:
        print(rid, status, meta["seconds"], usage.get("input_tokens"), usage.get("output_tokens"), flush=True)
    return rid, status

if __name__ == "__main__":
    runs = plan_runs()
    print(f"phases={PHASES} runs={len(runs)} max_workers={MAXW}", flush=True)
    with cf.ThreadPoolExecutor(max_workers=MAXW) as ex:
        futs = []
        for r in runs:
            futs.append(ex.submit(run_one, r))
            time.sleep(2)
        for f in futs:
            f.result()
    print("STOPPED_FOR_LIMIT" if STOP.is_set() else "ALL_SUBMITTED_DONE", flush=True)
