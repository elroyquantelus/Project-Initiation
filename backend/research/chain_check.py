#!/usr/bin/env python3
"""chain_check: replay a captured BFF request (the one the MFE sends when you click Mount) and report
whether rate plans come back, with or without swapped values. No browser needed, about 2 seconds per try.

Needs the MFE test shell (localhost:3003) and the BFF running.

  python3 -m research.chain_check                      # replay the captured Mobility request unchanged
  python3 -m research.chain_check --swap province=QC   # try the Ontario to Quebec experiments
  python3 -m research.chain_check --swap province=BC

The captured request comes from:  node shell-runner/validate-in-shell.js boxes.json --capture runs/<name>.request.json  (run from backend/)
"""
import argparse, copy, json, sys, time, urllib.request, urllib.error

from paths import BANK_DIR, RUNS_DIR

CAPTURE = str(RUNS_DIR / "mobility-on-act.request.json")
SEGMENTS = BANK_DIR / "market-segments.json"


def replay(cap, body):
    req = urllib.request.Request(cap["url"], data=json.dumps(body).encode(), method="POST", headers=cap["headers"])
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    except Exception as e:  # shell or BFF not running
        return {"http": None, "plans": None, "alerts": [f"could not reach the BFF: {e!r}"], "secs": 0}
    try:
        d = json.loads(text)
    except ValueError:
        d = {}
    data = d.get("data")
    alerts = [f"{a.get('code')}: {a.get('message')}" for a in (d.get("bffAlerts") or [])]
    if status >= 400:
        alerts.append(str(d.get("message") or d.get("reason") or text[:160]))
    offerings = [{"id": p.get("ratePlanProductOfferingId"), "name": p.get("ratePlanName")}
                 for p in data if isinstance(p, dict)] if isinstance(data, list) else []
    return {"http": status, "plans": len(data) if isinstance(data, list) else None, "alerts": alerts,
            "secs": round(time.time() - t0, 1), "offerings": offerings}


def set_province(body, prov):
    """The fields that carry the province in this request."""
    body["accountLevelDetails"]["provinceStateCode"] = prov
    body["contentfulProvinceCd"] = prov.lower()
    body["salesChannel"]["outletAssociatedProvinces"] = [prov]


def segments_for(prov):
    segs = json.load(open(SEGMENTS))["segments"]
    return [sid for sid, s in segs.items() if s["province"] == prov]


def experiments(base, prov):
    """Each experiment changes more of the linked values. The result shows which ones matter."""
    out = []
    b = copy.deepcopy(base); set_province(b, prov)
    out.append((f"province fields only -> {prov}", b))
    for sid in segments_for(prov):
        b = copy.deepcopy(base); set_province(b, prov); b["marketSegmentId"] = sid
        out.append((f"province + market segment {sid[:8]}", b))
    return out


CHANNELS = ["current", "CPMS_ORGTYENAME_Dir", "CPMS_ORGTYENAME_DL"]


def grid(base, prov):
    """Every market segment of the province against a few channel formats (other values stay as in the kit)."""
    out = []
    for sid in segments_for(prov):
        for ch in CHANNELS:
            b = copy.deepcopy(base); set_province(b, prov); b["marketSegmentId"] = sid
            if ch != "current":
                b["channelId"] = ch
            out.append((f"{prov} segment {sid[:8]} + channel {ch}", b))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--swap", help="province=QC")
    ap.add_argument("--grid", action="store_true", help="with --swap: segments x channel formats")
    ap.add_argument("--capture", default=CAPTURE)
    a = ap.parse_args()
    cap = json.load(open(a.capture))
    base = cap["body"]
    rows = [("unchanged (verified kit)", base)]
    if a.swap:
        key, val = a.swap.split("=")
        if key != "province":
            sys.exit("only province swaps are supported so far")
        rows += grid(base, val.upper()) if a.grid else experiments(base, val.upper())
    results = []
    for label, body in rows:
        r = replay(cap, body)
        verdict = "PLANS" if (r["plans"] or 0) > 0 else "NO PLANS"
        print(f"{verdict:9} {label}  (HTTP {r['http']}, {r['plans']} plans, {r['secs']}s)")
        for al in r["alerts"]:
            print(f"            {al}")
        results.append({"label": label, **r, "verdict": verdict})
    json.dump(results, open(RUNS_DIR / "last-chain-check.json", "w"), indent=2)


if __name__ == "__main__":
    main()
