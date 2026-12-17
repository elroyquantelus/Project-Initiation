#!/usr/bin/env python3
"""Plain-English request -> verified kit -> validate -> mount in the test shell.

The LLM only PICKS a kit by id. It never sees or writes params or IDs.
The script then:
  1. checks the LLM's answer against the bank (an unknown or unverified kit id is rejected),
  2. writes that kit's params into init_params.json,
  3. runs validate_params.py, which checks the params and mounts them in the test shell.

Usage
  python ask_llm.py "Mobility activation in Ontario for a regular customer"
  python ask_llm.py            (asks you what you need)
Options (passed on to validate_params.py): --headless  --close  --no-shell
  --no-run   only pick the kit and write init_params.json; do not validate or mount

pick_kit(request) is also what the chat UI (server.py) calls.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

import swap_params
from paths import BANK_DIR, ENV_FILE, ROOT, RUNS_DIR, load_repo

BANK = BANK_DIR / "init-params.bank.json"
INIT_FILE = RUNS_DIR / "init_params.json"
MODEL = "claude-sonnet-4-5"  # same endpoint and model as test.py

SYSTEM = """You help a tester choose a prepared set of test data, called a kit, for a rate plan selection test.
You are given a list of kits (id, name, tags, swaps_allowed). Pick the ONE kit that best fits the request.

Rules:
- Choose only from the kits in the list. Never invent a kit id.
- A kit for a different product, customer type or transaction type than the request is NOT a fit: return kit_id null.
- A kit for a different province IS a fit only when that province is in the kit's swaps_allowed; then ask for the province swap. Otherwise return kit_id null.
- Never write IDs, params or values of any kind. You only return a kit id.
- If no kit fits the request, return kit_id null and say what is missing. Do not pick a near miss.
- You may also ask for swaps: small changes to the kit so it fits the request better. You are given the swap menu
  (swaps_allowed on the kit you pick: field -> option names). Use only fields and option names from that kit's
  swaps_allowed. A province swap moves several values together, so prefer a kit that already matches the
  province, and use a swap when the closest kit differs only in province. Never write IDs or values.
  Only ask for a swap when the tester named that option. Never replace one option with a different one
  (for example, never turn "F2F" into "dir"). If the tester names an option that is not in the menu, do not swap.
- If the request wants something the kit and the menu cannot give (another province, customer type, transaction
  type, subscriber count, a specific ID...), still pick the closest kit but list each unmet wish in "unmet" in plain
  words, so the tester is told. Never hide a difference between the request and the kit.
- Some testers ask only for a value, not a scenario ("a plan ID that qualifies", "a fresh quote ID"). Then pick the
  kit the tester names, or if none is named, the FIRST kit in the list, and say in "reason" that you used the
  default kit. Plan ID: swap ratePlanProductOfferingId to "qualified" when the tester wants one that qualifies or
  works, or to "typed" only when the tester wrote an ID in the request. Quote ID: swap quoteId to "typed" only
  when the tester wrote a quote ID in the request; otherwise add "a quote ID" to "unmet" (the bank cannot create quotes).
- Reply with JSON only, no other text:
  {"kit_id": "<id or null>", "swaps": {"<field>": "<option>"}, "unmet": ["<what was asked but not delivered>"],
   "reason": "<one short sentence>"}"""


def parse_reply(text):
    """The model should return bare JSON, but tolerate a code fence."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data, _end = json.JSONDecoder().raw_decode(text[text.index("{"):])  # first JSON object; ignore any chatter after it
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def kit_summary(kit):
    """What the UI and the LLM may see about a kit. Never the params."""
    return {"id": kit["id"], "name": kit["name"], "tags": kit.get("tags", {}),
            "verifiedOn": kit.get("verifiedOn"), "environment": kit.get("environment"), "result": kit.get("result")}


def pick_kit(request, repo="rate-plan"):
    """Ask the LLM to pick a verified kit. Always returns a dict with a 'status':
       'picked'   -> also 'kit' (summary), 'reason', and 'params' (the kit's init params)
       'no_match' -> also 'reason', 'available' (verified kit summaries), 'unverifiedCount'
       'error'    -> also 'message'
    """
    cfg = load_repo(repo)
    bank = json.loads(cfg["bank_path"].read_text())
    kits = bank.get("scenarios", [])
    verified = {k["id"]: k for k in kits if k.get("verified") and k.get("id")}
    skipped = len(kits) - len(verified)
    if not verified:
        return {"status": "error", "message": "The bank has no verified kits yet, so there is nothing to pick from."}

    load_dotenv(ENV_FILE)
    api_key = os.environ.get("FUELIX_API_KEY")
    if not api_key:
        return {"status": "error", "message": "FUELIX_API_KEY is not set in .env"}

    # The LLM sees ids, names and tags only. No params, no IDs, no customer data.
    # Each kit also carries the swaps that are allowed for its product family (names only, no values).
    catalog = [{"id": k["id"], "name": k["name"], "tags": k.get("tags", {}),
                "swaps_allowed": swap_params.menu(k["initParams"].get("productFamilyName"), repo)} for k in verified.values()]
    client = OpenAI(base_url="https://api.fuelix.ai/v1", api_key=api_key)
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM.replace("rate plan selection", cfg["title"].lower())},
                {"role": "user", "content": f"Kits:\n{json.dumps(catalog, indent=2)}\n\nRequest: {request}"},
            ],
        )
    except Exception as e:  # network, auth, model name...
        return {"status": "error", "message": f"Could not reach the LLM: {e}"}

    raw = resp.choices[0].message.content or ""
    reply = parse_reply(raw)
    if reply is None:
        return {"status": "error", "message": f"The LLM did not return the JSON I asked for, so I did not use it: {raw[:300]}"}

    kit_id, reason = reply.get("kit_id"), reply.get("reason", "")

    # Never trust the model: the id has to be a real, verified kit.
    if kit_id is None:
        return {"status": "no_match", "reason": reason,
                "available": [kit_summary(k) for k in verified.values()], "unverifiedCount": skipped}
    if kit_id not in verified:
        return {"status": "error",
                "message": f"The LLM named '{kit_id}', which is not a verified kit in the bank, so I rejected it."}

    kit = verified[kit_id]
    swaps = reply.get("swaps") if isinstance(reply.get("swaps"), dict) else {}
    params, applied, refused = swap_params.apply_swaps(kit["initParams"], swaps, request, repo)
    unmet = [str(u) for u in reply.get("unmet", [])] if isinstance(reply.get("unmet"), list) else []
    return {"status": "picked", "kit": kit_summary(kit), "reason": reason, "params": params,
            "swaps": {a["field"]: a["option"] for a in applied},  # only what was really applied
            "applied": applied, "refused": refused, "unmet": unmet}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("request", nargs="*", help="what you need, in plain English")
    ap.add_argument("--no-run", action="store_true", help="only pick the kit; do not validate or mount")
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--close", action="store_true")
    ap.add_argument("--no-shell", action="store_true")
    args = ap.parse_args()

    request = " ".join(args.request).strip() or input("What do you need? ").strip()
    if not request:
        print("No request given.")
        sys.exit(1)

    result = pick_kit(request)

    if result["status"] == "error":
        print(result["message"])
        sys.exit(1)
    if result["status"] == "no_match":
        print(f"No kit fits: {result['reason']}")
        print("Verified kits available:")
        for k in result["available"]:
            print(f"  - {k['id']}: {k['name']}")
        if result["unverifiedCount"]:
            print(f"({result['unverifiedCount']} kit(s) are not verified yet and are not offered.)")
        sys.exit(1)

    kit = result["kit"]
    INIT_FILE.write_text(json.dumps(result["params"], indent=2))
    print(f"Picked kit: {kit['id']}\n  {kit['name']}\n  why: {result['reason']}")
    print(f"  verified {kit.get('verifiedOn')} on {kit.get('environment')}: {kit.get('result')}")
    for a in result["applied"]:
        print(f"  swapped {a['label']} -> {a['option']} (tested: {a['tested']})")
    for r in result["refused"]:
        print(f"  NOT swapped {r['field']}: {r['reason']}")
    for u in result["unmet"]:
        print(f"  NOT delivered: {u}")
    print(f"Wrote its params to {INIT_FILE.name}\n")

    if args.no_run:
        return
    sys.stdout.flush()  # so our lines appear before the validator's output
    cmd = [sys.executable, str(ROOT / "validate_params.py")]
    cmd += [f for f, on in (("--headless", args.headless), ("--close", args.close), ("--no-shell", args.no_shell)) if on]
    try:
        sys.exit(subprocess.run(cmd, cwd=ROOT).returncode)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
