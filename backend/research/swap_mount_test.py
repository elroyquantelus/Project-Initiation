#!/usr/bin/env python3
"""swap_mount_test: build swapped versions of the verified Mobility kit and really mount each one
in the test shell (headless Chrome). This is the real check; chain_check.py is only the quick one.

Needs the MFE test shell (localhost:3003) and the BFF (localhost:3903) running.

  venv/bin/python -m research.swap_mount_test            # run all variants
  venv/bin/python -m research.swap_mount_test qc-channel # run one variant by name
"""
import copy, json, re, socket, subprocess, sys, tempfile

import validate_params as v
from paths import BANK_DIR, SHELL_RUNNER

KIT = "mobility-on-regular-act"
SHELL_CONFIG = "/Users/elroy.quan/Repositories/commerce-ux-rate-plan-selection-mfe/contract/mfe-test-shell.config.json"
ON_SEG = "bb08e53d-0f4c-4486-bd0d-5c039a1809ac"
QC_SEG = "23fc5471-484d-4766-bc71-76aead3587d6"


def up(port):
    try:
        socket.create_connection(("localhost", port), timeout=1).close()
        return True
    except OSError:
        return False


def sales_channel_sample(province, outlet):
    """The shell's own sample, labelled 'Sales Channel - QC-1100037404' and so on."""
    text = open(SHELL_CONFIG).read()
    m = re.search(r'Sales Channel - %s-%s", "payload": (\{.*?\}\]?[^{}]*\}) ?\}' % (province, outlet), text)
    return json.loads(m.group(1))


def set_province(p, prov):
    p["accountLevelDetails"]["provinceStateCode"] = prov


def variants(base):
    out = {}
    out["control"] = ("verified kit, unchanged", copy.deepcopy(base))

    p = copy.deepcopy(base); p["channelId"] = "CPMS_ORGTYENAME_DL"
    out["dl-channel"] = ("channel format changed to CPMS_ORGTYENAME_DL", p)

    p = copy.deepcopy(base)
    p["channelId"] = "CPMS_CHANNELORGCODE_04517"
    p["salesChannel"] = sales_channel_sample("QC", "1100037404")
    set_province(p, "QC")
    out["qc-channel"] = ("Quebec channel + sales channel + province QC, Ontario segment kept", p)

    p = copy.deepcopy(base)
    p["channelId"] = "CPMS_CHANNELORGCODE_04517"
    p["salesChannel"] = sales_channel_sample("QC", "1100037404")
    set_province(p, "PQ")  # the discount rules API wants PQ for Quebec, not QC
    out["qc-channel-pq"] = ("same as qc-channel but account province written PQ (what the discount API accepts)", p)

    p = copy.deepcopy(base)
    p["channelId"] = "CPMS_CHANNELORGCODE_04517"
    p["salesChannel"] = sales_channel_sample("QC", "1100037404")
    p["marketSegmentId"] = QC_SEG
    set_province(p, "QC")
    out["qc-full"] = ("Quebec channel + sales channel + province QC + Quebec segment 23fc5471", p)
    return out


def mount(params):
    boxes = v.build_boxes(params)
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
    json.dump(boxes, f); f.close()
    r = subprocess.run(["node", str(SHELL_RUNNER), f.name, "--headless", "--close"],
                       capture_output=True, text=True, timeout=180)
    lines = [l for l in r.stdout.splitlines() if l.startswith("RESULT") or "alert:" in l or "downstream" in l.lower()]
    return lines or [r.stdout[-300:] or r.stderr[-300:]]


def main():
    if not (up(3003) and up(3903)):
        sys.exit("The test shell (3003) and the BFF (3903) must both be running. Start them first.")
    bank = json.load(open(BANK_DIR / "init-params.bank.json"))
    base = next(k for k in bank["scenarios"] if k["id"] == KIT)["initParams"]
    todo = variants(base)
    names = sys.argv[1:] or list(todo)
    for n in names:
        label, params = todo[n]
        print(f"\n== {n}: {label}", flush=True)
        for line in mount(params):
            print("  " + line, flush=True)


if __name__ == "__main__":
    main()
