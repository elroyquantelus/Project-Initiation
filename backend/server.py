#!/usr/bin/env python3
"""Small local API for the chat UI. Runs on http://127.0.0.1:8000 (this machine only).

  POST /api/chat        {"message": "..."}  -> LLM picks a verified kit, then the file checks run on it
  POST /api/mount       {"kitId": "..."}    -> opens Chrome and mounts that kit in the test shell
  GET  /api/health                          -> every kit with its freshness badge (the dashboard)
  POST /api/retest-stale {"repo"?}          -> re-tests every old, failed or untested kit in the background
  GET  /api/retest-stale/<id>               -> progress of that batch
  POST /api/save        {"jobId": "..."}    -> a swapped kit that mounted OK becomes a new verified kit
  GET  /api/mount/<id>                      -> progress lines from that mount

Run it with the project's venv:  venv/bin/python server.py
"""
import json
import re
import subprocess
import tempfile
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import addons
import ask_llm
import freshness
import paths
import capture
import swap_params
import validate_params
from paths import SHELL_RUNNER, load_repo

WIZARD_RUNNER = SHELL_RUNNER.with_name("mount-wizard.js")

HOST, PORT = "127.0.0.1", 8000
CHECK_LOCK = threading.Lock()  # validate_params keeps its findings in a module-level list
JOBS = {}  # job id -> {"lines": [...], "done": bool}


def count_levels(report):
    return {lvl: sum(1 for r in report if r["level"] == lvl) for lvl in ("ERROR", "WARN", "OK", "INFO")}


def _flat(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _flat(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _flat(v, f"{path}[{i}]")
    else:
        yield path, o


def diff_params(before, after):
    """Every value the swaps changed: [{field, before, after}]."""
    b, a = dict(_flat(before)), dict(_flat(after))
    return [{"field": k, "before": b.get(k), "after": a.get(k)} for k in sorted(set(a) | set(b)) if b.get(k) != a.get(k)]


def checks(repo, params):
    return addons.run_checks(params) if repo == "addons" else validate_params.run_checks(params)


def boxes_for(repo, params):
    """What gets pasted in the shell. Add-ons has no Single Click Mount, so only the Initialize form values matter."""
    if repo == "addons":
        return {"bootstrap": json.dumps({"mfeProxyUrl": "/proxyApi"}), "initialize": json.dumps(params), "display": '"edit"', "instance": '"default"'}
    return validate_params.build_boxes(params)


def runner_cmd(repo, boxes_file, *flags):
    cfg = load_repo(repo)
    if cfg["mount"] == "wizard":
        return ["node", str(WIZARD_RUNNER), boxes_file, "--shell", cfg["shell"], "--call", cfg["call"], *flags]
    return ["node", str(SHELL_RUNNER), boxes_file, *flags]


def handle_chat(message, repo="rate-plan"):
    result = ask_llm.pick_kit(message, repo)
    if result["status"] != "picked":
        return result
    with CHECK_LOCK:
        report = checks(repo, result["params"])
    bank = json.loads(load_repo(repo)["bank_path"].read_text())
    kit = next(k for k in bank["scenarios"] if k["id"] == result["kit"]["id"])
    result["kit"]["freshness"] = freshness.badge(kit, freshness.max_age(bank))
    result["changes"] = diff_params(kit["initParams"], result["params"])
    result["boxes"] = boxes_for(repo, result["params"])  # what gets pasted in the shell, for view/copy
    result.pop("params")
    result["repo"] = repo
    result["repoTitle"] = load_repo(repo)["title"]  # shown on the card so you can see which MFE the kit is for
    result["swaps"] = result.get("swaps") or {}  # the UI sends these back when mounting
    result["report"] = report
    result["counts"] = count_levels(report)
    return result


def servers_up(cfg):
    import socket
    for url in (cfg["shell"], cfg["bff"]):
        try:
            socket.create_connection(("localhost", int(url.rsplit(":", 1)[1])), timeout=1).close()
        except OSError:
            return False
    return True


def handle_retest(kit_id, repo="rate-plan"):
    """Mount the kit unchanged in a headless Chrome. On a pass, stamp today's date on the kit."""
    import datetime
    cfg = load_repo(repo)
    if not servers_up(cfg):  # a stopped server says nothing about the kit, so do not call it failed
        return {"status": "unreachable", "result": f"The {repo} shell ({cfg['shell']}) and BFF ({cfg['bff']}) are not both running. Start them, then re-test."}
    bank_path = load_repo(repo)["bank_path"]
    bank = json.loads(bank_path.read_text())
    kit = next((k for k in bank["scenarios"] if k["id"] == kit_id and (k.get("verified") or k.get("status") == "stale")), None)
    if not kit:
        return {"status": "error", "message": f"'{kit_id}' is not a verified kit."}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(kit["initParams"] if repo == "addons" else validate_params.build_boxes(kit["initParams"]), f)
    try:
        out = subprocess.run(runner_cmd(repo, f.name, "--headless", "--close"),
                             capture_output=True, text=True, timeout=180).stdout
    finally:
        Path(f.name).unlink(missing_ok=True)
    result = next((l for l in out.splitlines() if l.startswith("RESULT:")), "RESULT: no answer from the shell")
    ok = "MOUNTED OK" in result
    if ok:
        kit["verifiedOn"] = kit["lastTested"] = datetime.date.today().isoformat()
        kit["result"] = result.replace("RESULT: ", "")
        kit["verified"], kit["status"] = True, "ok"
        bank_path.write_text(json.dumps(bank, indent=2, ensure_ascii=False))
    return {"status": "ok" if ok else "failed", "result": result.replace("RESULT: ", ""), "verifiedOn": kit.get("verifiedOn")}


def handle_mount(kit_id, swaps=None, repo="rate-plan"):
    bank = json.loads(load_repo(repo)["bank_path"].read_text())
    kit = next((k for k in bank.get("scenarios", []) if k.get("id") == kit_id and k.get("verified")), None)
    if not kit:
        return {"status": "error", "message": f"'{kit_id}' is not a verified kit."}
    params, applied, _refused = swap_params.apply_swaps(kit["initParams"], swaps or {}, None, repo)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(params if repo == "addons" else validate_params.build_boxes(params), f)
        boxes_file = f.name

    job_id = uuid.uuid4().hex[:8]
    JOBS[job_id] = {"lines": [], "done": False, "repo": repo, "kitId": kit_id, "params": params, "applied": applied}
    try:
        proc = subprocess.Popen(
            runner_cmd(repo, boxes_file),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
        )
    except FileNotFoundError:
        JOBS[job_id].update(lines=["Could not run node. Is Node.js installed?"], done=True)
        return {"status": "started", "jobId": job_id}

    def pump():
        for line in proc.stdout:
            JOBS[job_id]["lines"].append(line.rstrip("\n"))
        proc.wait()
        JOBS[job_id]["done"] = True
        Path(boxes_file).unlink(missing_ok=True)

    threading.Thread(target=pump, daemon=True).start()
    return {"status": "started", "jobId": job_id}


def mark_failed(repo, kit_id, result, today=None):
    """A kit that failed its mount is marked stale and unverified, so the picker stops offering it. Caller holds CHECK_LOCK."""
    import datetime
    bank_path = load_repo(repo)["bank_path"]
    bank = json.loads(bank_path.read_text())
    kit = next(k for k in bank["scenarios"] if k["id"] == kit_id)
    kit.update(verified=False, status="stale", lastTested=(today or datetime.date.today()).isoformat(), lastResult=result)
    bank_path.write_text(json.dumps(bank, indent=2, ensure_ascii=False))


def handle_health():
    """Every kit in every repo with its freshness badge, for the dashboard."""
    out = []
    for name in paths.repo_names():
        cfg = load_repo(name)
        bank = json.loads(cfg["bank_path"].read_text())
        limit = freshness.max_age(bank)
        kits = []
        for k in bank["scenarios"]:
            if k.get("verified") or k.get("status") == "stale":
                badge = freshness.badge(k, limit)
            else:
                badge = {"state": "unverified", "ageDays": None, "limit": limit, "text": "Not verified yet"}
            kits.append({"id": k["id"], "name": k["name"], "tags": k.get("tags", {}), "badge": badge,
                         "lastTested": k.get("lastTested") or k.get("verifiedOn"), "environment": k.get("environment"),
                         "result": k.get("lastResult") if k.get("status") == "stale" else k.get("result")})
        out.append({"name": name, "title": cfg["title"], "limit": limit, "serversUp": servers_up(cfg),
                    "shell": cfg["shell"], "bff": cfg["bff"], "kits": kits})
    return out


def handle_retest_stale(repo=None):
    """Re-test every kit that is old, failed or never tested, one after the other, in the background."""
    items = [{"repo": r["name"], "kit": k["id"], "name": k["name"], "status": "queued", "result": ""}
             for r in handle_health() if not repo or r["name"] == repo
             for k in r["kits"] if k["badge"]["state"] in ("old", "failed", "untested")]
    if not items:
        return {"status": "ok", "count": 0}
    job_id = uuid.uuid4().hex[:8]
    JOBS[job_id] = {"items": items, "done": False}

    def run():
        for it in items:
            it["status"] = "running"
            with CHECK_LOCK:
                out = handle_retest(it["kit"], it["repo"])
                if out["status"] == "failed":
                    mark_failed(it["repo"], it["kit"], out["result"])
            it["status"] = {"ok": "ok", "failed": "failed", "unreachable": "skipped"}.get(out["status"], "failed")
            it["result"] = out["result"]
        JOBS[job_id]["done"] = True

    threading.Thread(target=run, daemon=True).start()
    return {"status": "started", "jobId": job_id, "count": len(items)}


def handle_save(job_id):
    """Save a swapped kit that just mounted OK as a new verified kit. The verdict comes from the job's own
    RESULT line, never from the browser, so only a real passing mount can make a kit verified."""
    import datetime
    job = JOBS.get(job_id)
    if not job:
        return {"status": "error", "message": "Unknown mount. Mount the kit again, then save."}
    result = next((l for l in job["lines"] if l.startswith("RESULT:")), "")
    if "MOUNTED OK" not in result:
        return {"status": "error", "message": "Only a mount that passed can be saved as verified."}
    bank_path = load_repo(job["repo"])["bank_path"]
    with CHECK_LOCK:
        bank = json.loads(bank_path.read_text())
        base = next(k for k in bank["scenarios"] if k["id"] == job["kitId"])
        if job["params"] == base["initParams"]:
            return {"status": "error", "message": "No values changed, so this is already a verified kit. Use Re-test instead."}
        applied = job["applied"]
        today = datetime.date.today().isoformat()
        new_id = base["id"] + "+" + "-".join(f"{a['field']}-{a['option']}" for a in applied)
        tags = dict(base.get("tags", {}))
        for a in applied:  # keep the tags the picker searches by in step with the swapped values
            if a["field"] in ("province", "transactionType") and a["field"] in tags:
                tags[a["field"]] = a["option"].upper()
        name = base["name"]
        rules = swap_params.load_rules(job["repo"])["swappable"]
        for a in applied:  # say the new value in the name too, so the picker is not told "Ontario" for a BC kit
            if a["field"] in ("province", "transactionType") and a["field"] in tags:
                opts = rules[a["field"]]["options"]
                was = opts.get(str(base["tags"][a["field"]]).lower(), {}).get("words", [])
                now = opts.get(a["option"].lower(), {}).get("words", [])
                if was and now:
                    word = max(now, key=len)
                    name = re.sub(max(was, key=len), word.title() if a["field"] == "province" else word, name, flags=re.I)
        name += f" (swapped: {', '.join(a['field'] + '=' + a['option'] for a in applied)})"
        kit = {**base, "id": new_id, "name": name,
               "tags": tags, "verified": True, "status": "ok", "verifiedOn": today, "lastTested": today, "lastResult": "pass",
               "result": result.replace("RESULT: ", ""), "initParams": job["params"],
               "source": f"Saved from the chat UI on {today}: kit {base['id']} with swaps "
                         + ", ".join(f"{a['field']}={a['option']}" for a in applied) + ". Mounted OK in the test shell."}
        bank["scenarios"] = [k for k in bank["scenarios"] if k["id"] != new_id] + [kit]  # saving again replaces, never duplicates
        bank_path.write_text(json.dumps(bank, indent=2, ensure_ascii=False))
    return {"status": "ok", "kitId": new_id, "name": kit["name"]}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return {}

    def do_POST(self):
        body = self._body()
        if self.path == "/api/chat":
            message = str(body.get("message", "")).strip()
            if not message:
                return self._send(400, {"status": "error", "message": "Type what you need first."})
            try:
                return self._send(200, handle_chat(message, str(body.get("repo") or "rate-plan")))
            except ValueError as e:
                return self._send(400, {"status": "error", "message": str(e)})
        if self.path == "/api/retest":
            with CHECK_LOCK:
                return self._send(200, handle_retest(str(body.get("kitId", "")), str(body.get("repo") or "rate-plan")))
        if self.path == "/api/capture":
            try:
                with CHECK_LOCK:
                    return self._send(200, capture.capture(body.get("bootstrap"), body.get("initialize")))
            except ValueError as e:
                return self._send(400, {"status": "error", "message": str(e)})
        if self.path == "/api/retest-stale":
            return self._send(200, handle_retest_stale(body.get("repo") or None))
        if self.path == "/api/save":
            return self._send(200, handle_save(str(body.get("jobId", ""))))
        if self.path == "/api/mount":
            return self._send(200, handle_mount(str(body.get("kitId", "")), body.get("swaps") or {}, str(body.get("repo") or "rate-plan")))
        self._send(404, {"status": "error", "message": "Not found"})

    def do_GET(self):
        if self.path == "/api/repos":
            return self._send(200, [{"name": n, "title": load_repo(n)["title"]} for n in paths.repo_names()])
        if self.path == "/api/health":
            return self._send(200, handle_health())
        if self.path.startswith("/api/retest-stale/"):
            job = JOBS.get(self.path.rsplit("/", 1)[1])
            if not job or "items" not in job:
                return self._send(404, {"status": "error", "message": "Unknown job"})
            return self._send(200, {"items": job["items"], "done": job["done"]})
        if self.path.startswith("/api/mount/"):
            job = JOBS.get(self.path.rsplit("/", 1)[1])
            if not job:
                return self._send(404, {"status": "error", "message": "Unknown job"})
            lines = list(job["lines"])
            result = next((l for l in lines if l.startswith("RESULT:")), None)
            return self._send(200, {"lines": lines, "done": job["done"], "result": result})
        self._send(404, {"status": "error", "message": "Not found"})

    def log_message(self, fmt, *args):  # keep the terminal quiet
        pass


if __name__ == "__main__":
    print(f"API running on http://{HOST}:{PORT}  (Ctrl+C to stop)")
    try:
        ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
