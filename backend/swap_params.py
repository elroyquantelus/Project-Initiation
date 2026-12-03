"""swap_params: change single values or groups of values in a verified kit, safely.

The LLM only names a field ("channel", "province") and an option ("dl", "bc"). This code writes the real values,
taken from bank/swap-rules.json (options that were tested to return plans). Anything else is refused with a plain
reason and the kit is left as it was.

An option can set several values at once (a group). A key like "accountLevelDetails.provinceStateCode" sets a
nested value. An option can be limited to product families ("families"); on any other family it is refused.
"""
import copy, json, re
from pathlib import Path

from paths import BANK_DIR

RULES = BANK_DIR / "swap-rules.json"
META_KEYS = ("tested", "words", "families")


def load_rules():
    return json.loads(RULES.read_text())


def menu(family=None):
    """What the LLM may be offered for a kit of this product family: field -> option names. No values."""
    out = {}
    for field, spec in load_rules()["swappable"].items():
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


def apply_swaps(params, swaps, request=None):
    """swaps: {"channel": "dl"}. Returns (new_params, applied, refused). The input is never changed.
    If request (the tester's words) is given, a swap is only applied when the tester used a word for that
    option, so the LLM can never swap in something the tester did not ask for."""
    rules = load_rules()
    new, applied, refused = copy.deepcopy(params), [], []
    family = params.get("productFamilyName")
    ordered = sorted((swaps or {}).items(), key=lambda kv: kv[0] != "province")  # province first: channel can override it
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
        for key, val in values.items():
            if key not in META_KEYS:
                _set(new, key, val)
        applied.append({"field": field, "option": option, "label": spec["label"], "tested": values.get("tested")})
    for rule in rules.get("incompatible", []):
        if all(_current(new, rules, f) == o for f, o in rule["if"].items()):
            refused.append({"field": "+".join(rule["if"]), "option": "+".join(rule["if"].values()), "reason": rule["reason"]})
            return copy.deepcopy(params), [], refused
    return new, applied, refused
