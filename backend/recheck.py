#!/usr/bin/env python3
"""recheck: re-test bank IDs and verified kits whose last test is older than the age limit.

What it does
  1. IDs (customerCategoryId, marketSegmentId, channelId, selectedProductTypeId): put each one into the Ontario Streaming
     request, replay it against the BFF (about 2 s each, no browser) and stamp the entry in the bank:
     environment, status, lastTested, result, testedWith.
  2. Verified kits: mount each one in headless Chrome (the same thing as the re-test button).

Status of an ID after a replay
  ok        plans came back
  no-plans  0 plans, and it never had plans before (this base request may simply not suit the ID)
  stale     0 plans, but it had plans last time: something changed, a person has to look
  error     the BFF answered with an error (HTTP 400/500) and it never had plans. The reason is stored in result.
            If the BFF is not reachable at all, the stamp is left alone so the ID stays due.
A kit that fails its mount is marked stale and verified=false, so the picker stops offering it.
Nothing is ever deleted and swap-rules.json is never edited by this script.

Runs for every repo in repos/ (rate-plan, addons ...). Each needs its own shell and BFF running (ports come from
repos/<name>.json: rate-plan 3003/3903, addons 3021/3921). A repo whose servers are off is skipped and left unstamped,
so a stopped server can never mark a good kit stale. Only rate-plan has IDs to replay; the others re-test kits only.
Run from backend/:
  venv/bin/python recheck.py                # everything older than the limit (_meta.maxAgeDays, default 7)
  venv/bin/python recheck.py --repo addons  # one repo only
  venv/bin/python recheck.py --dry-run      # list what is due, test nothing
  venv/bin/python recheck.py --all          # ignore the age, test everything
  venv/bin/python recheck.py --max-age 1    # use a different limit for this run
  venv/bin/python recheck.py --ids-only     # skip the slower kit mounts
"""
import argparse, datetime, json, re, socket, sys

import freshness
import paths
import validate_params
from paths import BANK_DIR, RUNS_DIR
from research import chain_check as cc, swap_finder as sf

ENVIRONMENT = "itn01"  # the downstream environment the BFF is pointed at; change it when that changes
TESTED_WITH = "ott-streaming-on replay (Ontario Streaming request, only this value changed)"
MOBILITY_TESTED_WITH = "mobility-on replay (the captured Ontario Mobility request, only this value changed)"
FIELDS = ("customerCategoryId", "marketSegmentId", "channelId", "selectedProductTypeId")
PROVINCE_CODE = {"QC": "PQ"}  # the discount rules API wants PQ for Quebec
SEGMENTS = json.loads((BANK_DIR / "market-segments.json").read_text())["segments"]


def up(port):
    try:
        socket.create_connection(("localhost", port), timeout=1).close()
        return True
    except OSError:
        return False


def request_for(base, field, entry):
    """The base request with just this one value (and what must travel with it) changed."""
    b = json.loads(json.dumps(base))
    value = entry["value"]
    if field == "selectedProductTypeId":  # the type and its family change together, in all four places
        b["selectedProductTypeId"] = b["productTypeId"] = b["subscribers"][0]["selectedProductTypeId"] = value
        b["productFamilyName"] = entry["family"]
        return b
    b[field] = value
    if field == "marketSegmentId" and value in SEGMENTS:
        prov = SEGMENTS[value]["province"]
        cc.set_province(b, PROVINCE_CODE.get(prov, prov))
    return b


def previous_plans(entry):
    m = re.match(r"(\d+) plans", entry.get("result") or "")
    return int(m.group(1)) if m else None


def status_for(plans, before, http=None):
    if plans is None:  # no usable answer: stale if it worked before, else an error to read
        return "stale" if before and http else "error"
    if plans > 0:
        return "ok"
    return "stale" if before else "no-plans"


def save(bank):
    validate_params.BANK.write_text(json.dumps(bank, indent=2, ensure_ascii=False))


def recheck_ids(args, bank, limit, today):
    cap = json.load(open(sf.CAPTURE))
    base = sf.base_body(cap)
    todo = [(f, o) for f in FIELDS for o in bank["initialize"][f] if args.all or freshness.is_due(o, limit)]
    print(f"IDs due: {len(todo)} (limit {limit} days)")
    if args.dry_run or not todo:
        for f, o in todo:
            print(f"  due  {f:20} {o['label']}")
        return []
    # Mobility product types only have plans in the Mobility request; everything else uses Ontario Streaming.
    bases = {"streaming": (base, TESTED_WITH), "mobility": (cap["body"], MOBILITY_TESTED_WITH)}
    controls = {}
    for name in {("mobility" if o.get("family") == "Mobility" else "streaming") for _, o in todo}:
        ctl = cc.replay(cap, bases[name][0])
        controls[name] = ctl["plans"]
        print(f"control ({name} request, nothing changed): {ctl['plans']} plans", flush=True)
        if not ctl["plans"]:
            sys.exit(f"The {name} control request returned no plans, so its results would be meaningless. Check the shell, BFF and environment.")
    rows = []
    for f, o in todo:
        name = "mobility" if o.get("family") == "Mobility" else "streaming"
        body, tested_with = bases[name]
        r = cc.replay(cap, request_for(body, f, o))
        before = previous_plans(o)
        status = status_for(r["plans"], before, r["http"])
        if r["http"] is not None:  # an unreachable BFF says nothing about the ID, so leave its stamp alone
            what = f"{r['plans']} plans" if r["plans"] is not None else f"HTTP {r['http']}: {(r['alerts'] or [''])[0][:140]}"
            o.update(environment=ENVIRONMENT, status=status, lastTested=today.isoformat(),
                     result=what + (f" (was {before} plans)" if status == "stale" else ""), testedWith=tested_with)
        rows.append({"field": f, "label": o["label"], "plans": r["plans"], "before": before, "status": status})
        print(f"  {status:8} {f:20} {o['label']}  ({r['plans']} plans)", flush=True)
    save(bank)
    return rows


def recheck_kits(args, repo, bank_path, limit, today):
    import server
    bank = json.loads(bank_path.read_text())
    todo = [k for k in bank["scenarios"] if (k.get("verified") or k.get("status") == "stale")
            and (args.all or freshness.is_due(k, limit))]
    print(f"Kits due: {len(todo)}")
    rows = []
    for k in todo:
        if args.dry_run:
            print(f"  due  {k['id']}")
            continue
        out = server.handle_retest(k["id"], repo)  # on a pass this stamps the kit and writes the bank itself
        if out["status"] == "unreachable":  # servers went off mid-run: say nothing about the kit
            print(f"  skip  {k['id']}: {out['result']}")
            continue
        status = "ok" if out["status"] == "ok" else "stale"
        if status == "stale":
            fresh = json.loads(bank_path.read_text())
            kit = next(x for x in fresh["scenarios"] if x["id"] == k["id"])
            kit.update(verified=False, status="stale", lastTested=today.isoformat(), lastResult=out["result"])
            bank_path.write_text(json.dumps(fresh, indent=2, ensure_ascii=False))
        rows.append({"kit": k["id"], "status": status, "result": out["result"]})
        print(f"  {status:5} {k['id']}: {out['result']}", flush=True)
    return rows


def port(url):
    return int(url.rsplit(":", 1)[1])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all", action="store_true", help="test everything, whatever its age")
    ap.add_argument("--max-age", type=int, help="age limit in days for this run")
    ap.add_argument("--dry-run", action="store_true", help="list what is due and test nothing")
    ap.add_argument("--ids-only", action="store_true", help="skip the kit mounts (rate-plan only has IDs)")
    ap.add_argument("--repo", default="all", help="one repo (rate-plan, addons ...) or all (default)")
    args = ap.parse_args()

    today = datetime.date.today()
    repos = paths.repo_names() if args.repo == "all" else [args.repo]
    report, bad, skipped = {"date": today.isoformat(), "repos": {}}, [], []
    for repo in repos:
        cfg = paths.load_repo(repo)
        bank_path = cfg["bank_path"]
        limit = args.max_age if args.max_age is not None else freshness.max_age(json.loads(bank_path.read_text()))
        print(f"\n=== {repo} (limit {limit} days)")
        # A shell or BFF that is down says nothing about the kits, so never stamp a repo whose servers are off.
        if not args.dry_run and not (up(port(cfg["shell"])) and up(port(cfg["bff"]))):
            print(f"SKIPPED: the {repo} shell ({cfg['shell']}) and BFF ({cfg['bff']}) must both be running. Nothing was changed.")
            skipped.append(repo)
            report["repos"][repo] = {"skipped": True}
            continue
        rep = report["repos"][repo] = {"limitDays": limit}
        if repo == "rate-plan":  # IDs and plan IDs only exist in the rate plan bank
            bank = json.loads(bank_path.read_text())
            rep["ids"] = recheck_ids(args, bank, limit, today)
            if not args.dry_run:
                import plan_ids  # imported here: it imports this file
                fresh = json.loads(bank_path.read_text())
                if args.all or plan_ids.due(fresh, limit):
                    print("Plan IDs:")
                    rep["planIds"] = plan_ids.harvest(fresh, json.load(open(sf.CAPTURE)), today)
        if not args.ids_only:
            rep["kits"] = recheck_kits(args, repo, bank_path, limit, today)
        bad += [(repo, r) for r in rep.get("ids", []) + rep.get("kits", []) if r["status"] == "stale"]
    if not args.dry_run:
        (RUNS_DIR / "recheck-report.json").write_text(json.dumps(report, indent=2))
    print(f"\n{len(bad)} stale item(s)." + (" Look at these first." if bad else "")
          + (f" Skipped (servers off): {', '.join(skipped)}." if skipped else ""))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
