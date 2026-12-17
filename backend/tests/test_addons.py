#!/usr/bin/env python3
"""Add-ons swap battery. Needs the add-ons shell (3021) and BFF (3921) running.
For every kit, replays getAvailableAddOns once unchanged, then once per swap option the rules allow for its family.
Pass = HTTP 200 (the catalog found the plan). A kit with 0 add-ons is reported but is not a swap failure.
Run: venv/bin/python -m tests.test_addons
"""
import json
import sys

import addons
import swap_params
from paths import load_repo

bank = json.loads(load_repo("addons")["bank_path"].read_text())
fails = 0
for kit in bank["scenarios"]:
    base = kit["initParams"]
    r = addons.replay(base)
    print(f"{kit['id']}: unchanged -> HTTP {r['http']}, {r['addOns']} add-ons")
    fails += r["http"] != 200 or not r["addOns"]
    for field, options in swap_params.menu(base["productFamilyName"], "addons").items():
        for opt in options:
            params, applied, refused = swap_params.apply_swaps(base, {field: opt}, None, "addons")
            if not applied:
                print(f"  {field}={opt}: refused {refused[0]['reason'][:70]}")
                fails += 1
                continue
            r = addons.replay(params)
            ok = r["http"] == 200
            fails += not ok
            print(f"  {'PASS' if ok else 'FAIL'} {field}={opt}: HTTP {r['http']}, {r['addOns']} add-ons {r['error'] or ''}")
print("\nFailures:", fails)
sys.exit(1 if fails else 0)
