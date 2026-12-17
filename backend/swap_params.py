"""swap_params: change single values or groups of values in a verified kit, safely.

The LLM only names a field ("channel", "province") and an option ("dl", "bc"). This code writes the real values,
taken from bank/swap-rules.json (options that were tested to return plans). Anything else is refused with a plain
reason and the kit is left as it was.

An option can set several values at once (a group). A key like "accountLevelDetails.provinceStateCode" sets a
nested value. An option can be limited to product families ("families"); on any other family it is refused.
"""
import copy, json, re
from pathlib import Path

import freshness
from paths import BANK_DIR, load_repo

RULES = BANK_DIR / "swap-rules.json"
META_KEYS = ("tested", "words", "families")
BANK = BANK_DIR / "init-params.bank.json"
UUID = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
# Fields whose value does not come from swap-rules.json: path to write, and the words that must come before a typed value.
SOURCED = {"ratePlanProductOfferingId": ("subscribers.0.ratePlanProductOfferingId", r"(?:plan|offering)\s*(?:product\s*)?(?:offering\s*)?id"),
           "quoteId": ("quoteId", r"quote\s*(?:id)?")}


def load_rules(repo="rate-plan"):
    return json.loads(load_repo(repo)["rules_path"].read_text())


def menu(family=None, repo="rate-plan"):
    """What the LLM may be offered for a kit of this product family: field -> option names. No values."""
    out = {}
    for field, spec in load_rules(repo)["swappable"].items():
        names = [o for o, v in spec["options"].items() if not family or not v.get("families") or family in v["families"]]
        if names:
            out[field] = names
    return out


def _set(params, path, value):
    parts = path.split(".")
    node = params
    for p in parts[:-1]:
        node = node[int(p)] if isinstance(node, list) else node.setdefault(p, {})
    last = parts[-1]
    node[int(last) if isinstance(node, list) else last] = copy.deepcopy(value)


def _get(params, path):
    node = params
    for p in path.split("."):
        try:
            node = node[int(p)] if isinstance(node, list) else node[p]
        except (KeyError, IndexError, TypeError, ValueError):
            return None
    return node


def _current(params, rules, field):
    """Which option of this field the params match now (compares the option's first real key)."""
    for name, vals in rules["swappable"][field]["options"].items():
        keys = [k for k in vals if k not in META_KEYS]
        if keys and all(_get(params, k) == vals[k] for k in keys[:1]):
            return name
    return None


def _sourced(params, field, option, request):
    """Value for a field that comes from the bank ("qualified") or from the tester's own words ("typed").
    Returns (path, value, note) or raises ValueError with the reason. Nothing is ever invented."""
    path, before = SOURCED[field]
    if option == "typed":
        m = re.search(r"%s\s*[:=]?\s*(%s)" % (before, UUID), request or "", re.I)
        if not m:
            raise ValueError(f"No {field} found in your request. Write it as: {field} <id>.")
        return path, m.group(1), "Typed by you. Not verified: it is not checked against the bank."
    bank = json.loads(BANK.read_text())
    limit = freshness.max_age(bank)
    want = {"productTypeId": params.get("selectedProductTypeId"), "marketSegmentId": params.get("marketSegmentId"),
            "channelId": params.get("channelId"), "customerCategoryId": params.get("customerCategoryId")}
    for e in bank["initialize"].get(field, []):
        if e["status"] == "ok" and not freshness.is_due(e, limit) and all(e["context"].get(k) == v for k, v in want.items()):
            return path, e["value"], f"Qualified for this combination (tested {e['lastTested']}, {e['environment']})."
    raise ValueError("No fresh tested plan ID for this exact combination of product type, segment, channel and customer category. "
                     "Run plan_ids.py, or type the ID yourself.")


def apply_swaps(params, swaps, request=None, repo="rate-plan"):
    """swaps: {"channel": "dl"}. Returns (new_params, applied, refused). The input is never changed.
    If request (the tester's words) is given, a swap is only applied when the tester used a word for that
    option, so the LLM can never swap in something the tester did not ask for."""
    rules = load_rules(repo)
    new, applied, refused = copy.deepcopy(params), [], []
    family = params.get("productFamilyName")
    # province first (channel can override it); sourced fields last (the plan ID depends on everything else)
    ordered = sorted((swaps or {}).items(), key=lambda kv: (kv[0] in SOURCED, kv[0] != "province"))
    for field, option in ordered:
        if field in rules["blocked"]:
            refused.append({"field": field, "option": option, "reason": rules["blocked"][field]})
            continue
        spec = rules["swappable"].get(field)
        if not spec:
            refused.append({"field": field, "option": option, "reason": "Not a field the program knows how to swap."})
            continue
        values = spec["options"].get(str(option).lower())
        if not values:
            refused.append({"field": field, "option": option,
                            "reason": f"'{option}' is not a tested option. Tested: {', '.join(spec['options'])}."})
            continue
        if values.get("families") and family not in values["families"]:
            refused.append({"field": field, "option": option,
                            "reason": f"The {field} swap is only tested for {', '.join(values['families'])}, not {family}."})
            continue
        words = values.get("words", [str(option).lower()])
        if request is not None and not any(re.search(r"\b%s\b" % re.escape(w), request.lower()) for w in words):
            refused.append({"field": field, "option": option,
                            "reason": f"You did not ask for '{option}' ({', '.join(words)}), so it was not applied."})
            continue
        tested = values.get("tested")
        if field in SOURCED:
            try:
                path, val, tested = _sourced(new, field, str(option).lower(), request)
            except ValueError as e:
                refused.append({"field": field, "option": option, "reason": str(e)})
                continue
            _set(new, path, val)
        else:
            for key, val in values.items():
                if key not in META_KEYS:
                    _set(new, key, val)
        applied.append({"field": field, "option": option, "label": spec["label"], "tested": tested})
    for rule in rules.get("incompatible", []):
        if all(_current(new, rules, f) == o for f, o in rule["if"].items()):
            refused.append({"field": "+".join(rule["if"]), "option": "+".join(rule["if"].values()), "reason": rule["reason"]})
            return copy.deepcopy(params), [], refused
    return new, applied, refused
