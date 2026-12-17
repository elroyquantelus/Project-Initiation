"""Add-ons repo: file checks and a replay of the call the MFE makes, so a kit can be tested without a browser.

replay(params) sends getAvailableAddOns to the add-ons test shell's proxy (the same call the MFE sends when you
click Initialize) and reports how many add-ons came back. HTTP 200 with 0 add-ons and HTTP 424 are both bad:
the plan, brand, channel and segment have to agree or the catalog finds no plan.
"""
import json
import re
import time
import urllib.request

from paths import load_repo

UUID = re.compile(r"^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$")
MODES = ("addOnSelection", "addOnSelectionDay2")


def run_checks(p):
    """File checks on add-ons init params. Returns [{level, field, message}], worst first."""
    cfg, out = load_repo("addons"), []
    add = lambda level, field, msg: out.append({"level": level, "field": field, "message": msg})
    if p.get("operationMode") not in MODES:
        add("ERROR", "operationMode", f"Must be one of {', '.join(MODES)}.")
    if p.get("productFamilyName") not in cfg["validFamilies"]:
        add("ERROR", "productFamilyName", f"'{p.get('productFamilyName')}' gets HTTP 400. Use one of {', '.join(cfg['validFamilies'])}.")
    if p.get("mfeBrand") not in ("Telus", "Koodo"):
        add("ERROR", "mfeBrand", "Must be Telus or Koodo.")
    subs = p.get("subscribers")
    if not isinstance(subs, list) or not subs:
        add("ERROR", "subscribers", "Needs at least one subscriber.")
    else:
        for i, s in enumerate(subs):
            if not UUID.match(str(s.get("ratePlanProductOfferingId", ""))):
                add("ERROR", f"subscribers[{i}].ratePlanProductOfferingId", "Missing or not an ID. The catalog cannot find the plan.")
            if not s.get("selectedMarketSegmentId"):
                add("ERROR", f"subscribers[{i}].selectedMarketSegmentId", "Missing. The plan is tied to its segment.")
    if not isinstance(p.get("selectedOptionalAddOns", []), list):
        add("ERROR", "selectedOptionalAddOns", "Must be a list. The shell has no sample for it: type [].")
    if not isinstance(p.get("salesChannel"), dict):
        add("ERROR", "salesChannel", "Missing.")
    if not isinstance(p.get("accountLevelDetails"), dict):
        add("ERROR", "accountLevelDetails", "Missing.")
    if p.get("quoteId"):
        add("INFO", "quoteId", "Not checked: the add-ons call does not use it. A quote ID can be expired and the kit still works.")
    if not out:
        add("OK", "structure", "Add-ons file checks passed.")
    order = {"ERROR": 0, "WARN": 1, "INFO": 2, "OK": 3}
    return sorted(out, key=lambda r: order[r["level"]])


def build_body(p):
    """The getAvailableAddOns request body, built from init params the way the MFE builds it."""
    s0, acc = p["subscribers"][0], p.get("accountLevelDetails", {})
    pid, seg, brand = s0["ratePlanProductOfferingId"], s0["selectedMarketSegmentId"], p["mfeBrand"]
    cust = p.get("customerId") or ""

    def subscriber(s):
        # The MFE sorts the subscriber's product type IDs, keeps the first as selectedProductTypeId and joins all of them into the group key.
        ids = sorted(s.get("selectedProductTypeIds") or ([s["selectedProductTypeId"]] if s.get("selectedProductTypeId") else []))
        out = {k: v for k, v in s.items() if k != "selectedProductTypeIds"}
        out.update(selectedProductTypeId=ids[0] if ids else "", currentActiveSubscriberInd=True,
                   addOnCategoryGroupKey=f"{s['ratePlanProductOfferingId']}-{s['selectedMarketSegmentId']}-{','.join(ids)}")
        return out
    subs = [subscriber(s) for s in p["subscribers"]]
    return {
        "brandName": brand, "channelId": p["channelId"], "customerCategoryId": acc.get("customerCategoryId"),
        "marketSegmentId": seg, "relatedParty": [{"id": cust, "role": "Customer"}] if cust else [],
        "accountLevelDetails": {"accountSubType": acc.get("accountSubType"), "accountType": acc.get("accountType"),
                                "provinceStateCode": acc.get("billingProvinceCode", ""),
                                "billingAccountNumber": acc.get("billingAccountNumber", ""),
                                "internationalDialingAllowed": acc.get("internationalDialingAllowed"),
                                "internationalRoamingAllowed": acc.get("internationalRoamingAllowed")},
        "target": [],
        "productOfferingQualificationItem": [{"id": "1", "transactionTypeCd": p.get("transactionType"),
                                              "businessGroupId": s0.get("subscriberBusinessGroupId"), "productOffering": {"id": pid}}],
        "note": [],
        "subscribers": subs,
        "customerId": cust, "salesChannel": p.get("salesChannel"), "productFamilyName": p["productFamilyName"],
        "transactionTypeCd": p.get("transactionType"), "contentfulBrandId": brand.lower(), "contentfulLangCd": p.get("mfeLang", "en"),
        "contentfulProvinceCd": (p.get("mfeContentfulConfig") or {}).get("provinceCd"),
        "couponCodeDetails": s0.get("couponCodeDetails"), "productTypeId": subs[0]["selectedProductTypeId"],
    }


def replay(p):
    """-> {"http", "addOns" (count or None), "error", "secs"}. http None means the shell or BFF is not running."""
    cfg = load_repo("addons")
    req = urllib.request.Request(cfg["shell"] + "/proxyApi/getAvailableAddOns", data=json.dumps(build_body(p)).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-mfe-env": "itn01", "x-mfe-host-id": "21961",
                                          "x-mfe-transaction-id": "84274a92-7628-474e-8e0e-c2b8082eefab", "x-version-name": p.get("tmfVersionName", "active")})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    except Exception as e:
        return {"http": None, "addOns": None, "error": f"could not reach the add-ons shell: {e!r}", "secs": 0}
    try:
        j = json.loads(text)
    except ValueError:
        j = {}
    data = j.get("data") or {}
    n = len(data["addOns"]) if isinstance(data.get("addOns"), list) else None
    err = (j.get("bffError") or {}).get("message")
    return {"http": status, "addOns": n, "error": err, "secs": round(time.time() - t0, 1)}


if __name__ == "__main__":
    import sys
    bank = json.loads(load_repo("addons")["bank_path"].read_text())
    for k in bank["scenarios"]:
        print(k["id"], run_checks(k["initParams"])[0]["level"], replay(k["initParams"]))
