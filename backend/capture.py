"""capture: take params copied from the staging site, decode them and check them against the bank.

QA copies `yBootstrap` and `yInitialization` from the `getMfeStatusData` call (browser Network tab). Each is
base64-encoded JSON. This accepts base64 or plain JSON, so a hand-decoded copy works too.
It never saves anything. It returns the params, the file-check report, and a list of values that look
session-specific or like customer data, so a person decides what to keep (ticket assumption A3).
"""
import base64
import binascii
import json

import validate_params

# Values that change per session or may identify a customer. Flagged, never silently removed.
SENSITIVE = {
    "customerId": "customer ID (encoded customer data)",
    "quoteId": "quote ID (expires, session-specific)",
    "billingAccountNumber": "billing account number",
    "salesRepId": "sales rep ID",
    "salesRepInternalId": "sales rep internal ID",
    "transactionId": "transaction ID (session-specific)",
    "subscriberId": "subscriber ID (phone number or subscriber)",
}


def decode(text):
    """base64 JSON or plain JSON -> dict. Raises ValueError with a plain reason."""
    text = (text or "").strip().strip('"')
    if not text:
        raise ValueError("Nothing was pasted.")
    if not text.startswith(("{", "[")):
        try:
            text = base64.b64decode(text + "=" * (-len(text) % 4), validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            raise ValueError("Not JSON and not base64. Paste the value from yBootstrap or yInitialization.")
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("Decoded fine but it is not valid JSON.")
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    return data


def find_sensitive(o, path=""):
    """[(path, why, value)] for every non-empty sensitive field, however deep."""
    out = []
    if isinstance(o, dict):
        for k, v in o.items():
            p = f"{path}.{k}" if path else k
            if k in SENSITIVE and v not in ("", None):
                out.append((p, SENSITIVE[k], v))
            out += find_sensitive(v, p)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            out += find_sensitive(v, f"{path}[{i}]")
    return out


def capture(bootstrap_text, init_text):
    """Decode both boxes and run the file checks. Returns what the UI needs; saves nothing."""
    bootstrap, params = decode(bootstrap_text), decode(init_text)
    report = validate_params.run_checks(params)
    return {
        "status": "captured",
        "bootstrap": bootstrap,
        "params": params,
        "environment": bootstrap.get("downstreamEnvironment"),
        "report": report,
        "sensitive": [{"field": p, "why": w} for p, w, _ in find_sensitive(params) + find_sensitive(bootstrap)],
    }


if __name__ == "__main__":  # self-check
    enc = lambda o: base64.b64encode(json.dumps(o).encode()).decode()
    assert decode(enc({"a": 1})) == {"a": 1} and decode('{"a":1}') == {"a": 1}
    assert decode(enc({"a": 1}).rstrip("=")) == {"a": 1}  # copied without padding
    for bad in ("", "%%%", enc([1]), "e30"[:2]):
        try:
            decode(bad)
            raise SystemExit(f"should have failed: {bad!r}")
        except ValueError:
            pass
    s = find_sensitive({"quoteId": "q1", "customerId": "", "subscribers": [{"subscriberId": "416"}]})
    assert [p for p, _, _ in s] == ["quoteId", "subscribers[0].subscriberId"], s
    print("capture self-check passed")
