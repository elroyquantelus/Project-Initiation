#!/usr/bin/env python3
"""find_segment: try candidate market segments (Quebec setup) against the BFF with the replay check."""
import copy, json, sys
from . import chain_check as c

CANDIDATES = {
    "Canada 9fd4ad80": "9fd4ad80-38fd-472c-9526-91b1e08d2faf",
    "All c3a2d1fd": "c3a2d1fd-58b8-402e-871a-252e1dd6d7bb",
    "Quebec 23fc5471": "23fc5471-484d-4766-bc71-76aead3587d6",
    "Ontario 9beb6036": "9beb6036-e605-4d42-8e7b-767a50eb8141",
}
cap = json.load(open(c.CAPTURE)); base = cap["body"]
for name, sid in CANDIDATES.items():
    for prov in ("ON", "PQ"):
        b = copy.deepcopy(base); c.set_province(b, prov); b["marketSegmentId"] = sid
        if prov == "PQ": b["channelId"] = "CPMS_CHANNELORGCODE_04517"
        r = c.replay(cap, b)
        print(f"{'PLANS' if (r['plans'] or 0)>0 else 'NONE ':5} {name:18} prov={prov} http={r['http']} plans={r['plans']} {r['alerts'][:1]}")
