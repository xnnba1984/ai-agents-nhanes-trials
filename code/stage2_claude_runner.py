"""Stage 2 add-on C (2026-11-27, user-approved): run Claude Code (claude-opus-5-5, effort high) on stage-2 packs with
the same packs, prompts and output schema as the Codex runs. Specification: review/STAGE2_PROTOCOL_ZH.md (2026-11-27 15:4x).
Isolation keeps the user's subscription login but switches off CLAUDE.md files, auto and org memory, bundled and policy
skills, web fetch, user settings (hooks, plugins, permissions), MCP servers and session persistence; web search, web
fetch, sub-agent and cloud tools are disallowed; Bash runs in Claude Code's macOS sandbox (no network; tested 15:40).
Each run works in ~/.t2-claude-work/<run_id>, outside the project tree, and is then copied to pilot_t2/runs/<run_id>.
Stops launching new runs if a usage limit is reported.
Usage: python3 -I code/stage2_claude_runner.py <pilot_root> <plan_json> <run_ids comma-separated | ALL> [max_workers]
"""
import concurrent.futures as cf, glob, json, os, re, shutil, subprocess, sys, threading, time

PILOT = os.path.abspath(sys.argv[1]); PLAN = sys.argv[2]; SEL = sys.argv[3]
MAXW = int(sys.argv[4]) if len(sys.argv) > 4 else 2
S2 = os.path.join(PILOT, "stage2")
WORK = os.path.expanduser("~/.t2-claude-work")
VENV_BIN = os.path.join(PILOT, "env", "pyvenv", "bin")
RLIB = os.path.join(PILOT, "env", "Rlib")
TIMEOUT = 60 * 60
STOP = threading.Event(); LOCK = threading.Lock()


def claude_bin():
    found = glob.glob(os.path.expanduser(
        "~/Library/Application Support/Claude/claude-code/*/*/claude.app/Contents/MacOS/claude"))

    def vk(p):
        return tuple(int(x) if x.isdigit() else 0 for x in p.split("/claude-code/")[1].split("/")[0].split("."))
    return sorted(found, key=vk)[-1]


CB = claude_bin()
CLI_VERSION = subprocess.run([CB, "--version"], capture_output=True, text=True).stdout.strip()
DISABLE = ["CLAUDE_MDS", "AUTO_MEMORY", "ORG_MEMORY", "BUNDLED_SKILLS", "CLAUDE_API_SKILL", "CLAUDE_CODE_SKILL",
           "POLICY_SKILLS", "WEB_FETCH", "NONESSENTIAL_TRAFFIC", "WORKFLOWS", "CRON", "ARTIFACT"]
ALLOW = "Bash Read Write Edit Glob Grep NotebookEdit"
DENY = ("WebSearch WebFetch Task Agent RemoteTrigger ScheduleWakeup SendMessage ListAgents EnterWorktree ExitWorktree "
        "Monitor TaskStop Skill ReportFindings")
SETTINGS = json.dumps({"sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True}})
LIMIT_RE = re.compile(r"usage limit|limit reached|rate[ -]limit|too many requests|out of (extra )?usage|\b429\b", re.I)


def run_one(p):
    rid = p["run_id"]
    out = os.path.join(PILOT, "runs", rid)
    meta_p = os.path.join(out, "meta.json")
    if os.path.exists(meta_p) and json.load(open(meta_p)).get("status") == "done":
        return rid, "skip"
    if STOP.is_set():
        return rid, "deferred"
    wdir = os.path.join(WORK, rid)
    for d in (wdir, out):
        if os.path.exists(d):
            shutil.rmtree(d)
    os.makedirs(wdir)
    pack = os.path.join(S2, "packs", p["pack"])
    for f in os.listdir(pack):
        shutil.copy(os.path.join(pack, f), wdir)
    with open(os.path.join(wdir, ".Rprofile"), "w") as f:
        f.write(f'.libPaths(c("{RLIB}", .libPaths()))\n')
    prompt = open(os.path.join(S2, "prompts", f"{p['prompt']}.txt")).read()
    schema = json.dumps(json.load(open(os.path.join(S2, "prompts", "schema.json"))))
    env = {"HOME": os.path.expanduser("~"), "USER": os.environ.get("USER", ""), "LANG": "en_US.UTF-8",
           "PATH": VENV_BIN + ":/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin",
           "R_LIBS_USER": RLIB, "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "OPENBLAS_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"}
    env.update({f"CLAUDE_CODE_DISABLE_{k}": "1" for k in DISABLE})
    cmd = ["nice", "-n", "10", CB, "-p", prompt, "--model", p["model"], "--effort", p["effort"],
           "--output-format", "stream-json", "--verbose", "--json-schema", schema, "--no-session-persistence",
           "--setting-sources", "local", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
           "--settings", SETTINGS, "--permission-mode", "acceptEdits",
           "--allowedTools", ALLOW, "--disallowedTools", DENY]
    t0 = time.time(); status = "done"; err = None
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT, env=env, cwd=wdir)
        stdout, stderr, code = r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        stdout = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        stderr = e.stderr.decode() if isinstance(e.stderr, bytes) else (e.stderr or "")
        code, status, err = None, "timeout", "timeout"
    open(os.path.join(wdir, "_events.jsonl"), "w").write(stdout)
    open(os.path.join(wdir, "_stderr.txt"), "w").write(stderr)
    final = None; init = None
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("type") == "system" and ev.get("subtype") == "init":
            init = ev
        if ev.get("type") == "result":
            final = ev
    usage = {}; result = None
    if final is not None:
        u = final.get("usage") or {}
        usage = {k: u.get(k) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")}
        usage["total_cost_usd_api_equivalent"] = final.get("total_cost_usd")
        txt = final.get("result") or ""
        if final.get("is_error"):
            err = (txt or json.dumps(final))[:800]
            status = "limit" if LIMIT_RE.search(txt) else "error"
        so = final.get("structured_output")
        if isinstance(so, dict):
            result = so
        elif txt:
            i, j = txt.find("{"), txt.rfind("}")
            try:
                result = json.loads(txt[i:j + 1]) if 0 <= i < j else None
            except Exception:
                result = None
    elif status == "done":
        status = "error"; err = (stderr or "no result event")[:800]
    if status == "error" and LIMIT_RE.search(stderr + " " + (err or "")):
        status = "limit"
    if status == "limit":
        STOP.set()
    if result is None and status == "done":
        status = "no_result"
    shutil.copytree(wdir, out)
    meta = dict(p)
    meta.update({"status": status, "exit_code": code, "seconds": round(time.time() - t0, 1), "usage": usage,
                 "turns_completed": (final or {}).get("num_turns"), "error": err,
                 "model_seen": (init or {}).get("model"), "tools_seen": (init or {}).get("tools"),
                 "cli": CLI_VERSION, "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0))})
    json.dump(meta, open(meta_p, "w"), indent=2)
    if result is not None:
        json.dump(result, open(os.path.join(out, "result.json"), "w"), indent=2)
    with LOCK:
        print(rid, status, meta["seconds"], usage.get("cache_read_input_tokens"), usage.get("output_tokens"),
              usage.get("total_cost_usd_api_equivalent"), flush=True)
    return rid, status


if __name__ == "__main__":
    plan = json.load(open(PLAN))
    runs = plan if SEL == "ALL" else [p for p in plan if p["run_id"] in SEL.split(",")]
    print(f"cli={CLI_VERSION} runs={len(runs)} max_workers={MAXW}", flush=True)
    with cf.ThreadPoolExecutor(max_workers=MAXW) as ex:
        futs = []
        for r in runs:
            futs.append(ex.submit(run_one, r))
            time.sleep(2)
        for f in futs:
            f.result()
    print("STOPPED_FOR_LIMIT" if STOP.is_set() else "ALL_SUBMITTED_DONE", flush=True)
