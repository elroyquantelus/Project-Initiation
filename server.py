#!/usr/bin/env python3
"""Small local API for the chat UI. Runs on http://127.0.0.1:8000 (this machine only).

  POST /api/chat        {"message": "..."}  -> LLM picks a verified kit, then the file checks run on it
  POST /api/mount       {"kitId": "..."}    -> opens Chrome and mounts that kit in the test shell
  GET  /api/mount/<id>                      -> progress lines from that mount

Run it with the project's venv:  venv/bin/python server.py
"""
import json
import subprocess
import tempfile
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import ask_llm
import swap_params
import validate_params

HERE = Path(__file__).parent
HOST, PORT = "127.0.0.1", 8000
CHECK_LOCK = threading.Lock()  # validate_params keeps its findings in a module-level list
JOBS = {}  # job id -> {"lines": [...], "done": bool}


def count_levels(report):
    return {lvl: sum(1 for r in report if r["level"] == lvl) for lvl in ("ERROR", "WARN", "OK", "INFO")}


def handle_chat(message):
    result = ask_llm.pick_kit(message)
    if result["status"] != "picked":
        return result
    with CHECK_LOCK:
        report = validate_params.run_checks(result["params"])
    result.pop("params")  # the UI never needs the raw params
    result["swaps"] = result.get("swaps") or {}  # the UI sends these back when mounting
    result["report"] = report
    result["counts"] = count_levels(report)
    return result


def handle_mount(kit_id, swaps=None):
    bank = json.loads(validate_params.BANK.read_text())
    kit = next((k for k in bank.get("scenarios", []) if k.get("id") == kit_id and k.get("verified")), None)
    if not kit:
        return {"status": "error", "message": f"'{kit_id}' is not a verified kit."}
    params, _applied, _refused = swap_params.apply_swaps(kit["initParams"], swaps or {})
    boxes = validate_params.build_boxes(params)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(boxes, f)
        boxes_file = f.name

    job_id = uuid.uuid4().hex[:8]
    JOBS[job_id] = {"lines": [], "done": False}
    try:
        proc = subprocess.Popen(
            ["node", str(HERE / "shell-runner" / "validate-in-shell.js"), boxes_file],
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
            return self._send(200, handle_chat(message))
        if self.path == "/api/mount":
            return self._send(200, handle_mount(str(body.get("kitId", "")), body.get("swaps") or {}))
        self._send(404, {"status": "error", "message": "Not found"})

    def do_GET(self):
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
