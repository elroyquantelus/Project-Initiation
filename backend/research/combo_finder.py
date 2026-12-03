#!/usr/bin/env python3
"""combo_finder: replay every province x product type x customer category x channel combo (values from swap-rules.json)."""
import copy, itertools, json
import swap_params as sp
from paths import RUNS_DIR

from . import chain_check as cc, swap_finder as sf

cap = json.load(open(sf.CAPTURE))
R = sp.load_rules()["swappable"]
base = copy.deepcopy(cap["body"])
rows = []
def put(body, field, opt):
    for k, v in R[field]["options"][opt].items():
        if k not in sp.META_KEYS: sp._set(body, k, v)
names = [list(R[f]["options"]) for f in ("province", "productType", "customerCategory", "channel")]
for prov, pt, cat, ch in itertools.product(*names):
    b = copy.deepcopy(base)
    for f, o in zip(("province", "productType", "customerCategory", "channel"), (prov, pt, cat, ch)): put(b, f, o)
    r = cc.replay(cap, b)
    rows.append({"province": prov, "productType": pt, "category": cat, "channel": ch, "plans": r["plans"], "http": r["http"]})
json.dump(rows, open(RUNS_DIR / "combo-finder.json", "w"), indent=2)
from collections import defaultdict
g = defaultdict(list)
for r in rows: g[(r["province"], r["productType"])].append(r["plans"] or 0)
for (p, t), v in sorted(g.items()):
    print(f"{p:3} {t:10} combos={len(v)} with plans={sum(1 for x in v if x)}  plan counts={sorted(set(v))}")
