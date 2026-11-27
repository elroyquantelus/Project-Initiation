"""swap_params: change single values or groups of values in a verified kit, safely.

The LLM only names a field ("channel", "province") and an option ("dl", "bc"). This code writes the real values,
taken from bank/swap-rules.json (options that were tested to return plans). Anything else is refused with a plain
reason and the kit is left as it was.

An option can set several values at once (a group). A key like "accountLevelDetails.provinceStateCode" sets a
nested value. An option can be limited to product families ("families"); on any other family it is refused.
"""
import copy, json, re
from pathlib import Path

RULES = Path(__file__).parent / "bank" / "swap-rules.json"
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
        node = node.setdefault(p, {})
    node[parts[-1]] = copy.deepcopy(value)


def apply_swaps(params, swaps, request=None):
    """swaps: {"channel": "dl"}. Returns (new_params, applied, refused). The input is never changed.
    If request (the tester's words) is given, a swap is only applied when the tester used a word for that
    option, so the LLM can never swap in something the tester did not ask for."""
    rules = load_rules()
    new, applied, refused = copy.deepcopy(params), [], []
    family = params.get("productFamilyName")
    for field, option in (swaps or {}).items():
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
    return new, applied, refused
