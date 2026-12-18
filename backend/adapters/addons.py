"""Add-ons selection: wizard mount, no Single Click Mount, so only the Initialize form values matter."""
import json

import addons


def run_checks(params):
    return addons.run_checks(params)


def boxes(params):
    return {"bootstrap": json.dumps({"mfeProxyUrl": "/proxyApi"}), "initialize": json.dumps(params), "display": '"edit"', "instance": '"default"'}


def mount_input(params):
    return params
