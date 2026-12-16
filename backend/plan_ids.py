#!/usr/bin/env python3
"""plan_ids: collect ratePlanProductOfferingId values that the BFF returns, and stamp them in the bank.

A plan the BFF returns for a request has qualified for that request. So each ID is saved together with the
context it qualified under (province, product type, market segment, channel, customer category). The same ID can
return nothing under another context.

List: initialize.ratePlanProductOfferingId in the bank. Same stamps as the other IDs (environment, status,
lastTested, result, testedWith). An ID that was returned before and is missing now is marked stale.

Needs the test shell (3003) and the BFF (3903). Run from backend/:
  venv/bin/python plan_ids.py            # collect now
  recheck.py also calls this when the list is empty or older than the age limit.
"""
import datetime, json, sys

import freshness
import recheck
import validate_params
from research import chain_check as cc, swap_finder as sf

LIST = "ratePlanProductOfferingId"
CONTEXT_KEYS = ("productTypeId", "marketSegmentId", "channelId", "customerCategoryId")


def context_of(body):
    return {"province": body["accountLevelDetails"]["provinceStateCode"], "productFamilyName": body["productFamilyName"],
            **{k: body.get(k) for k in CONTEXT_KEYS}}


def contexts(bank, cap, base):
    """(label, body, tested_with) for each context we know has plans: ok product types in Ontario, and ok segments of other provinces."""
    out = []
    for o in bank["initialize"]["selectedProductTypeId"]:
        if o.get("status") != "ok":
            continue
        mobility = o.get("family") == "Mobility"
        out.append((o["label"], recheck.request_for(cap["body"] if mobility else base, "selectedProductTypeId", o),
                    recheck.MOBILITY_TESTED_WITH if mobility else recheck.TESTED_WITH))
    for o in bank["initialize"]["marketSegmentId"]:
        seg = recheck.SEGMENTS.get(o["value"])
        if o.get("status") == "ok" and seg and seg["province"] != "ON":
            out.append((f"Streaming, {o['label']}", recheck.request_for(base, "marketSegmentId", o), recheck.TESTED_WITH))
    return out


def due(bank, limit):
    items = bank["initialize"].get(LIST, [])
    return not items or any(freshness.is_due(i, limit) for i in items)


def harvest(bank, cap, today):
    base = sf.base_body(cap)
    items = bank["initialize"].setdefault(LIST, [])
    key = lambda c: tuple(c[k] for k in CONTEXT_KEYS)
    rows = []
    for label, body, tested_with in contexts(bank, cap, base):
        r = cc.replay(cap, body)
        if r["http"] is None or not r["offerings"]:  # BFF unreachable, or no plans: leave this context's stamps alone
            print(f"  skip   {label}: {r['plans']} plans", flush=True)
            continue
        ctx = context_of(body)
        stamp = dict(environment=recheck.ENVIRONMENT, lastTested=today.isoformat(), testedWith=tested_with)
        seen = set()
        for off in r["offerings"]:
            name = next((n["text"] for n in off["name"] or [] if n.get("lang") == "en"), off["id"])
            seen.add(off["id"])
            entry = next((i for i in items if i["value"] == off["id"] and key(i["context"]) == key(ctx)), None)
            if entry is None:
                entry = {"label": f"{name} ({label}, {ctx['province']})", "value": off["id"], "context": ctx}
                items.append(entry)
            entry.update(stamp, status="ok", result="returned by getEligibleRatePlans")
        for i in items:  # it qualified here before and was not returned now
            if key(i["context"]) == key(ctx) and i["value"] not in seen and i["status"] == "ok":
                i.update(stamp, status="stale", result="not returned any more (was ok)")
        rows.append({"context": label, "ids": len(seen)})
        print(f"  ok     {label}: {len(seen)} plan IDs", flush=True)
    recheck.save(bank)
    return rows


def main():
    if not (recheck.up(3003) and recheck.up(3903)):
        sys.exit("The test shell (3003) and the BFF (3903) must both be running. Start them first.")
    bank = json.loads(validate_params.BANK.read_text())
    rows = harvest(bank, json.load(open(sf.CAPTURE)), datetime.date.today())
    print(f"{sum(r['ids'] for r in rows)} plan IDs in {len(rows)} contexts.")


if __name__ == "__main__":
    main()
