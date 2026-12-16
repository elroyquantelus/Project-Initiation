#!/usr/bin/env python3
"""Validate init params (e.g. LLM output) before they go into the test shell.

It checks the file, then pastes the params into the test shell and clicks Initialize (needs the MFE running).
The file checks:
  1. Structure: valid JSON object, known param names, same types as the shell's defaults.
  2. MFE rules: the same required-field checks the MFE runs at init (baseInitializationManager.ts).
  3. IDs: every catalog ID must already exist in the bank (or the repos' market-segment maps).
     An ID that is not found is reported, never accepted silently. The LLM must not invent IDs.
  4. Pairing: province, market segment, channel and sales channel must agree with each other.

Usage
  python3 validate_params.py examples/mobility-on.init.json
  cat output.json | python3 validate_params.py -
  python3 validate_params.py FILE --bootstrap BOOT.json --display '"edit"' --instance '"simple"'
  Options: --no-shell (file checks only), --boxes (print the 4 boxes), --headless, --close, --strict
Exit code is 1 if there is any ERROR.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import freshness
from paths import BANK_DIR, RUNS_DIR, SHELL_RUNNER

BANK = BANK_DIR / "init-params.bank.json"
DEFAULTS = BANK_DIR / "shell-defaults.json"
SEGMENTS = BANK_DIR / "market-segments.json"

ID_PARAMS = ["ratePlanId", "customerCategoryId", "marketSegmentId", "channelId"]
SUBSCRIBER_ID_FIELDS = ["selectedProductTypeId", "subscriberBusinessGroupId", "selectedProductTierId"]
ENUM_PARAMS = ["operationMode", "productFamilyName", "transactionType", "pageTheme", "tmfVersionName"]
JSON_BOXES_DEFAULT = {"displayMode": "edit", "instanceMode": "simple"}

issues = []  # (level, field, message)


def add(level, field, msg):
    issues.append((level, field, msg))


def norm(v):
    if isinstance(v, str) and v.strip()[:1] in ("{", "["):
        try:
            return json.loads(v)
        except ValueError:
            pass
    return v


def flatten_strings(o, acc):
    if isinstance(o, str):
        acc.add(o)
    elif isinstance(o, dict):
        for v in o.values():
            flatten_strings(v, acc)
    elif isinstance(o, list):
        for v in o:
            flatten_strings(v, acc)
    return acc


def build_known(bank, defaults, segments):
    """value -> where we know it from"""
    known = {}
    for section in ("initialize", "bootstrap"):
        for param, options in bank[section].items():
            for o in options:
                for s in flatten_strings(norm(o["value"]), set()):
                    known.setdefault(s, f"bank: {param} = '{o['label']}'")
    for kit in bank.get("scenarios", []):
        if kit.get("verified"):  # values from a kit that mounted OK count as known
            for s in flatten_strings(kit.get("initParams", {}), set()):
                known.setdefault(s, f"verified kit '{kit.get('id', kit.get('name'))}' ({kit.get('verifiedOn')}, {kit.get('environment')})")
    for g, e in segments["segments"].items():
        known.setdefault(g, f"market segment {e['province']} (in {', '.join(e['sources'])})")
    for s in flatten_strings(defaults, set()):
        known.setdefault(s, "shell default")
    for name, ids in (bank.get("inferredIds") or {}).items():
        for s in flatten_strings(ids, set()):
            known.setdefault(s, f"bank: inferredIds.{name} (guessed meaning)")
    return known


def build_freshness(bank):
    """value -> sentence, for known IDs whose last test is too old or failed. Untested entries stay quiet."""
    limit, out = freshness.max_age(bank), {}
    for section in ("initialize", "bootstrap"):
        for options in bank[section].values():
            for o in options:
                note = freshness.problem(o, limit)
                if note:
                    for s in flatten_strings(norm(o["value"]), set()):
                        out.setdefault(s, note)
    return out


def type_name(v):
    return "null" if v is None else type(v).__name__


def check_structure(p, defaults_init, bank):
    known_keys = set(defaults_init) | set(bank["initialize"]) | {"selectedProductTypeId"}
    for k in p:
        if k not in known_keys:
            add("WARN", k, "not a param the shell knows about (typo?)")
    for k, v in p.items():
        if k in defaults_init and defaults_init[k] is not None and v is not None:
            d = defaults_init[k]
            same_flag = isinstance(v, bool) and isinstance(d, str) and d.lower() in ("true", "false")
            if type_name(v) != type_name(d) and not same_flag:
                add("WARN", k, f"is {type_name(v)} but the shell default is {type_name(defaults_init[k])} "
                               f"({json.dumps(defaults_init[k])[:30]}). The MFE may not read it the same way")


def check_mfe_rules(p):
    family = p.get("productFamilyName")
    op = p.get("operationMode")
    day2 = op == "ratePlanSelectionDay2"
    if not day2 and not family:
        add("ERROR", "productFamilyName", "required for day 1 (MFE rejects it)")
    subs = p.get("subscribers")
    if not isinstance(subs, list) or not subs:
        add("ERROR", "subscribers", "missing or empty (MFE rejects it)")
    else:
        for i, s in enumerate(subs):
            needs = not day2 and (family != "Mobility" or not s.get("virtualSubscriberInd"))
            if needs and not s.get("selectedProductTypeId"):
                add("ERROR", f"subscribers[{i}].selectedProductTypeId", "required (MFE rejects it)")
            if not s.get("subscriberAlias"):
                add("INFO", f"subscribers[{i}].subscriberAlias", "empty (allowed, MFE only logs it)")
            if family == "Mobility" and not s.get("virtualSubscriberInd") and not s.get("subscriberBusinessGroupId"):
                add("INFO", f"subscribers[{i}].subscriberBusinessGroupId", "empty (allowed, MFE only logs it)")
    sc = p.get("salesChannel")
    if not isinstance(sc, dict) or not sc:
        add("ERROR", "salesChannel", "mandatory for initialization")
    elif str(sc.get("salesPresence", "")).upper() == "OTP" and not sc.get("storeId"):
        add("ERROR", "salesChannel.storeId", "required when salesPresence is OTP")
    acct = p.get("accountLevelDetails")
    ttype = p.get("transactionType")
    if family == "Mobility" and isinstance(acct, dict):
        if not ttype:
            add("ERROR", "transactionType", "account details were given but transaction type is missing")
        else:
            req = {"ACT": ["accountType", "accountSubType", "chargingType", "provinceStateCode"],
                   "AAL": ["billingAccountNumber", "accountType", "accountSubType", "chargingType",
                           "accountStatus", "provinceStateCode"]}.get(ttype, [])
            for f in req:
                if not acct.get(f):
                    add("ERROR", f"accountLevelDetails.{f}", f"required for Mobility {ttype} (MFE rejects it)")
    if not p.get("ratePlanId") and op in ("ratePlanSelectionDay2", "selectedRatePlanDetails"):
        add("ERROR", "ratePlanId", f"required for operationMode {op}")
    elif not p.get("ratePlanId"):
        add("INFO", "ratePlanId", "empty (fine for plain ratePlanSelection)")


def check_ids(p, known, segments, strict, fresh=None):
    level = "ERROR" if strict else "WARN"

    def one(field, value):
        if not value:
            return
        src = known.get(value)
        if src and fresh and fresh.get(value):
            add("WARN", field, f"known ({src}) but {fresh[value]}. Run recheck.py")
        elif src:
            add("OK", field, f"known: {src}")
        else:
            add(level, field, f"'{value}' is NOT in the bank. Do not trust it until someone has seen it work")

    for k in ID_PARAMS:
        one(k, p.get(k))
    one("selectedProductTypeId", p.get("selectedProductTypeId"))
    for i, s in enumerate(p.get("subscribers") or []):
        for f in SUBSCRIBER_ID_FIELDS:
            one(f"subscribers[{i}].{f}", s.get(f))
    acct = p.get("accountLevelDetails") or {}
    one("accountLevelDetails.customerCategoryId", acct.get("customerCategoryId"))


def check_pairing(p, segments):
    prov = (p.get("accountLevelDetails") or {}).get("provinceStateCode")
    seg = segments["segments"].get(p.get("marketSegmentId") or "")
    seg_prov = seg["province"] if seg else None
    outlet = (p.get("salesChannel") or {}).get("outletAssociatedProvinces") or []
    cf = ((p.get("mfeContentfulConfig") or {}).get("provinceCd") or "").upper()
    seen = {"account province": prov, "market segment province": seg_prov,
            "contentful provinceCd": cf or None, "outlet provinces": ",".join(outlet) or None}
    norm = lambda x: {"PQ": "QC"}.get(x.upper(), x.upper())  # Quebec is PQ in the discount API, QC elsewhere
    vals = {norm(v) for k, v in seen.items() if v and k != "outlet provinces"}
    if outlet and prov and norm(prov) not in [norm(o) for o in outlet]:
        vals.add("outlet:" + ",".join(outlet))
    if len(vals) > 1:
        add("WARN", "province", "values disagree: " + "; ".join(f"{k}={v}" for k, v in seen.items() if v)
            + ". Pairings like this can fail downstream")
    elif vals:
        add("OK", "province", "consistent: " + "; ".join(f"{k}={v}" for k, v in seen.items() if v))
    if p.get("marketSegmentId") and not seg:
        add("WARN", "marketSegmentId", "not in either repo's market-segment map, so its province can't be checked")

    ch, sc = p.get("channelId") or "", p.get("salesChannel") or {}
    m = re.fullmatch(r"CPMS_CHANNELORGCODE_(\w+)", ch)
    if m and m.group(1) != str(sc.get("channelOrganizationNumber", "")):
        add("WARN", "channelId", f"ends in {m.group(1)} but salesChannel.channelOrganizationNumber is "
                                 f"'{sc.get('channelOrganizationNumber')}'")
    m = re.fullmatch(r"CPMS_ORGTYENAME_(\w+)", ch)
    if m and m.group(1) != str(sc.get("channelOrganizationTypeCd", "")):
        add("WARN", "channelId", f"ends in {m.group(1)} but salesChannel.channelOrganizationTypeCd is "
                                 f"'{sc.get('channelOrganizationTypeCd')}'")
    cc, acct_cc = p.get("customerCategoryId"), (p.get("accountLevelDetails") or {}).get("customerCategoryId")
    if cc and acct_cc and cc != acct_cc:
        add("WARN", "customerCategoryId", "differs from accountLevelDetails.customerCategoryId")
    top, sub0 = p.get("selectedProductTypeId"), ((p.get("subscribers") or [{}])[0]).get("selectedProductTypeId")
    if top and sub0 and top != sub0:
        add("WARN", "selectedProductTypeId", "top-level value differs from subscribers[0]")


def run_checks(p, strict=False):
    """Run every file check on an init params dict. Returns [{level, field, message}], worst first."""
    issues.clear()
    bank = json.loads(BANK.read_text())
    saved_defaults = json.loads(DEFAULTS.read_text())
    segments = json.loads(SEGMENTS.read_text())
    defaults_init = saved_defaults["initializeParams"]
    known = build_known(bank, saved_defaults, segments)

    check_structure(p, defaults_init, bank)
    check_mfe_rules(p)
    check_ids(p, known, segments, strict, build_freshness(bank))
    check_pairing(p, segments)

    filled = [k for k in defaults_init if k not in p]
    if filled:
        add("INFO", "defaults", "filled from shell defaults: " + ", ".join(filled))

    order = {"ERROR": 0, "WARN": 1, "OK": 2, "INFO": 3}
    return [{"level": l, "field": f, "message": m} for l, f, m in sorted(issues, key=lambda x: order[x[0]])]


def build_boxes(p, bootstrap=None, display=None, instance=None):
    """The four shell boxes as text. Missing init params are filled from the shell defaults."""
    saved_defaults = json.loads(DEFAULTS.read_text())
    merged = dict(saved_defaults["initializeParams"])
    merged.update(p)
    one = lambda v: json.dumps(v, separators=(",", ":"))
    return {"bootstrap": one(bootstrap if bootstrap is not None else saved_defaults["bootstrapParams"]),
            "initialize": one(merged),
            "display": display or one(saved_defaults.get("displayMode", "edit")),
            "instance": instance or one(saved_defaults.get("instanceMode", "simple"))}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("init", nargs="?", default=str(RUNS_DIR / "init_params.json"),
                    help="file with the init params JSON, or - for stdin (default: runs/init_params.json)")
    ap.add_argument("--bootstrap", help="file with bootstrap params JSON (default: shell defaults)")
    ap.add_argument("--display", help='Display Mode box text, e.g. \'"edit"\'')
    ap.add_argument("--instance", help='Instance Mode box text, e.g. \'"simple"\'')
    ap.add_argument("--strict", action="store_true", help="IDs not in the bank are errors")
    ap.add_argument("--no-shell", action="store_true", help="only run the file checks, do not open the test shell")
    ap.add_argument("--boxes", action="store_true", help="also print the four boxes (to paste by hand)")
    ap.add_argument("--headless", action="store_true", help="run the shell in a hidden browser")
    ap.add_argument("--close", action="store_true", help="close the browser when done instead of leaving it open")
    ap.add_argument("--quiet", action="store_true", help=argparse.SUPPRESS)  # old flag, kept so old commands still run
    args = ap.parse_args()

    raw = sys.stdin.read() if args.init == "-" else Path(args.init).read_text()
    try:
        p = json.loads(raw)
    except ValueError as e:
        print(f"ERROR: not valid JSON: {e}")
        sys.exit(1)
    if not isinstance(p, dict):
        print("ERROR: init params must be a JSON object")
        sys.exit(1)

    report = run_checks(p, args.strict)
    print("Validation report")
    for r in report:
        print(f"  {r['level']:<5} {r['field']}: {r['message']}")
    n = {l: sum(1 for r in report if r["level"] == l) for l in ("ERROR", "WARN", "OK", "INFO")}
    print(f"\n{n['ERROR']} error(s), {n['WARN']} warning(s), {n['OK']} ok\n")

    boot = json.loads(Path(args.bootstrap).read_text()) if args.bootstrap else None
    boxes = build_boxes(p, boot, args.display, args.instance)

    if args.boxes:
        print("Bootstrap Params:\n" + boxes["bootstrap"])
        print("\nInitialize Params:\n" + boxes["initialize"])
        print("\nDisplay Mode:\n" + boxes["display"])
        print("\nInstance Mode:\n" + boxes["instance"] + "\n")

    if not args.no_shell:
        print("Running it in the test shell...", flush=True)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(boxes, f)
            boxes_file = f.name
        cmd = ["node", str(SHELL_RUNNER), boxes_file]
        cmd += (["--headless"] if args.headless else []) + (["--close"] if args.close else [])
        try:
            subprocess.run(cmd, check=False)
        except KeyboardInterrupt:
            print("\nStopped.")
        except FileNotFoundError:
            print("Could not run node. Install Node.js, or use --no-shell for file checks only.")
        finally:
            Path(boxes_file).unlink(missing_ok=True)

    sys.exit(1 if n["ERROR"] else 0)


if __name__ == "__main__":
    main()
