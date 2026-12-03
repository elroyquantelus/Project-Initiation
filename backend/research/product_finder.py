#!/usr/bin/env python3
"""product_finder: replay Ontario/Quebec with each product type x family name, report which return plans."""
import copy, itertools, json
from paths import RUNS_DIR

from . import chain_check as cc, swap_finder as sf

TYPES = {"internet": "f5c549e6-1cb1-490e-8b70-aca0f90aee9c", "security": "e59ebe8c-40fc-4fb9-8ca7-7678d0c4cf0e",
         "smarthome": "d7beb593-0e0f-4c9b-ae49-089e4e38d949", "streaming": sf.OTT}
FAMILIES = ["Over the Top", "Wireline", "SmartHome", "Internet", "Security"]
SEGS = {"ON": sf.ON_SEG, "QC": "23fc5471-484d-4766-bc71-76aead3587d6"}

cap = json.load(open(sf.CAPTURE)); rows = []
for (sn, sid), (tn, tid), fam in itertools.product(SEGS.items(), TYPES.items(), FAMILIES):
    b = copy.deepcopy(cap["body"]); b["marketSegmentId"] = sid
    b["productTypeId"] = tid; b["subscribers"][0]["selectedProductTypeId"] = tid; b["productFamilyName"] = fam
    if sn == "QC":
        b["accountLevelDetails"]["provinceStateCode"] = "PQ"
    r = cc.replay(cap, b)
    if r["plans"]: print(f"PLANS {sn} type={tn:9} family={fam:13} plans={r['plans']}", flush=True)
    rows.append({"seg": sn, "type": tn, "family": fam, "plans": r["plans"], "http": r["http"]})
json.dump(rows, open(RUNS_DIR / "product-finder.json", "w"), indent=2)
print("done", len(rows))
