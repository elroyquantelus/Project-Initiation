#!/usr/bin/env python3
"""swap_finder: replay a captured Streaming request with swapped customer category / transaction type
and report which combos return plans. Passing rows go to runs/swap-finder.json as drafts.

Needs the test shell (3003) and BFF (3903) running.

  venv/bin/python -m research.swap_finder            # category x transaction, Ontario Streaming kit
"""
import copy, itertools, json

from paths import RUNS_DIR

from . import chain_check as cc

CAPTURE = str(RUNS_DIR / "mobility-on-act.request.json")
OTT = "a3307ef0-0dc1-47fb-b8bc-f637ef55c787"
ON_SEG = "9beb6036-e605-4d42-8e7b-767a50eb8141"
CATEGORIES = {
    "regular": "d4f04e79-85bc-4233-87df-04838f140ccb",
    "consumer": "4cb42447-b89e-4cc0-bb47-2b00fac2767e",
    "employee": "6ba2b0c9-2595-4c71-aa80-c6a06e7ae0e0",
    "business": "0355def8-0ed6-1f1c-da22-96a711d2b36c",
}
TRANSACTIONS = ["ACT", "RENEW", "AAL", "CHANGE"]


def base_body(cap):
    """The captured Mobility request turned into Ontario Streaming. Every finder starts from this."""
    base = copy.deepcopy(cap["body"])
    base["productFamilyName"] = "Over the Top"
    base["productTypeId"] = OTT
    base["subscribers"][0]["selectedProductTypeId"] = OTT
    base["marketSegmentId"] = ON_SEG
    return base


def main():
    cap = json.load(open(CAPTURE))
    base = base_body(cap)
    ctl = cc.replay(cap, base)
    print("control (Ontario Streaming, unchanged):", ctl["plans"], "plans", flush=True)
    if not ctl["plans"]:
        raise SystemExit("control returns no plans, grid would mean nothing")
    rows = []
    for (cn, cid), tx in itertools.product(CATEGORIES.items(), TRANSACTIONS):
        b = copy.deepcopy(base)
        b["customerCategoryId"] = cid
        b["transactionTypeCd"] = tx
        r = cc.replay(cap, b)
        ok = (r["plans"] or 0) > 0
        print(f"{'PLANS' if ok else 'NONE ':5} category={cn:9} transaction={tx:7} plans={r['plans']} http={r['http']}", flush=True)
        for a in r["alerts"][:1]:
            print("        " + a)
        rows.append({"category": cn, "transaction": tx, **r, "ok": ok})
    json.dump(rows, open(RUNS_DIR / "swap-finder.json", "w"), indent=2)


if __name__ == "__main__":
    main()
