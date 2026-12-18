"""Starting adapter for a new MFE (what tools/mine_repo.py writes into repos/<name>.json).
No MFE-specific file checks yet and a plain wizard mount: paste the Initialize values. Copy this file to
adapters/<your_mfe>.py and fill it in when the MFE needs real checks or a different shell input."""
import json


def run_checks(params):
    return [{"level": "INFO", "field": "-", "message": "No file checks for this MFE yet (adapter: generic). A real mount is the only verdict."}]


def boxes(params):
    return {"bootstrap": json.dumps({"mfeProxyUrl": "/proxyApi"}), "initialize": json.dumps(params), "display": '"edit"', "instance": '"default"'}


def mount_input(params):
    return params
