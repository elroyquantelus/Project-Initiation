#!/usr/bin/env python3
"""mine_repo: draft the three bank files for a new MFE from that repo's own contract/ folder.

  venv/bin/python tools/mine_repo.py ~/Repositories/commerce-ux-promotion-selection-mfe --name promotion
Writes (never over an existing file unless --force):
  repos/<name>.json               config: title, ports (from config/default.yaml and the BFF's config/svrlocal.yaml), adapter "generic", allowed product families
  bank/<name>.bank.json           one DRAFT kit (never verified) + label lists from the shell's payloadSamples
  bank/swap-rules.<name>.json     no swaps yet; mined options sit under "_candidates" until a mount proves them
Nothing here is verified. Real IDs live in the test environment, not the repo: a person adds real params to the
kit, mounts it, and only then marks it verified. Every guess is listed under TODO in the output.
Reads: contract/mfe-app.contract.json (fields, options, defaults) and contract/mfe-test-shell.config.json (payloadSamples).
"""
import argparse, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run from anywhere: find backend/ modules
import paths

SLUG = re.compile(r"[^a-z0-9]+")


def slug(text):
    return SLUG.sub("-", text.lower()).strip("-")


def load(repo, name):
    f = repo / "contract" / name
    if not f.exists():
        sys.exit(f"{f} not found. This repo has no contract/ folder like the rate plan one, so the files have to be written by hand.")
    return json.loads(f.read_text())


def yaml_port(f):
    """server.port from a config yaml (no yaml library needed: it is always `server:` then `  port: N`)."""
    m = re.search(r"^server:\s*\n\s+port:\s*(\d+)", f.read_text(), re.M) if f.exists() else None
    return int(m.group(1)) if m else None


def label_lists(shell_cfg, section):
    """field -> [{label, value, environment}] from payloadSamples (string values only)."""
    out = {}
    for field, spec in (shell_cfg["overrides"]["props"].get(section) or {}).items():
        samples = [{"label": s["name"], "value": s["payload"], "environment": "unverified"}
                   for s in spec.get("payloadSamples", []) if isinstance(s.get("payload"), str)]
        if samples:
            out[field] = samples
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", help="path to the MFE repo (the folder with contract/)")
    ap.add_argument("--name", required=True, help="short name, e.g. promotion")
    ap.add_argument("--bff-repo", help="path to the BFF repo (default: the sibling whose name ends -bff instead of -mfe)")
    ap.add_argument("--shell-port", type=int, help="port of the MFE test shell")
    ap.add_argument("--bff-port", type=int, help="port of its BFF")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    args = ap.parse_args()

    repo, name = Path(args.repo).expanduser(), slug(args.name)
    bff_repo = Path(args.bff_repo).expanduser() if args.bff_repo else repo.with_name(re.sub(r"-mfe$", "-bff", repo.name))
    shell_port = args.shell_port or yaml_port(repo / "config" / "default.yaml")
    bff_port = args.bff_port or yaml_port(bff_repo / "config" / "svrlocal.yaml")
    app, shell = load(repo, "mfe-app.contract.json"), load(repo, "mfe-test-shell.config.json")
    fields = app["props"]["initialize"]
    todo = []

    # Draft kit: only values the contract itself defaults. Mandatory fields with no default are listed, never invented.
    init = {k: v["defaultValue"] for k, v in fields.items() if "defaultValue" in v}
    missing = [k for k, v in fields.items() if v.get("mandatoryInd") and "defaultValue" not in v]
    if missing:
        todo.append(f"Kit {name}-draft-1 needs real values for mandatory fields: {', '.join(missing)}")

    families = (fields.get("productFamilyName") or {}).get("supportedOptions", [])
    config = {"name": name, "title": app.get("name") or name, "adapter": "generic", "suggestions": [],
              "bank": f"{name}.bank.json", "rules": f"swap-rules.{name}.json",
              "shell": f"http://localhost:{shell_port or 0}", "bff": f"http://localhost:{bff_port or 0}",
              "mount": "wizard", "call": "TODO", "validFamilies": [f for f in families if f], "maxAgeDays": 7}
    print(f"ports: shell {shell_port or 'NOT FOUND'} (config/default.yaml), BFF {bff_port or 'NOT FOUND'} ({bff_repo.name}/config/svrlocal.yaml)")
    if not shell_port or not bff_port:
        todo.append("Set the missing port(s) in the config (placeholder port 0). Pass --shell-port/--bff-port or --bff-repo")
    todo += ["Set \"call\" in the config to the BFF operation the MFE calls (mount: wizard)",
             "Check \"mount\": wizard or single-click, and write adapters/<name>.py if it needs real checks",
             "Add 2 suggestion chips to \"suggestions\" in the config"]

    initialize, bootstrap = label_lists(shell, "initialize"), label_lists(shell, "bootstrap")
    bank = {"_meta": {"repo": name, "maxAgeDays": 7, "generatedFrom": f"{repo.name}/contract (mfe-app.contract.json, mfe-test-shell.config.json)",
                      "note": "DRAFT. Nothing here is verified. Mount a kit with real params, then mark it verified."},
            "bootstrap": bootstrap, "initialize": initialize,
            "scenarios": [{"id": f"{name}-draft-1", "name": f"DRAFT: {config['title']}, fill in a plain-language name",
                           "tags": {"province": "TODO", "productFamily": "TODO", "transactionType": "TODO", "customerCategory": "TODO"},
                           "verified": False, "knownIssues": [f"Mandatory fields without a value: {', '.join(missing) or 'none'}"],
                           "notes": "Drafted from the contract defaults only.", "initParams": init}]}

    # Candidate swaps: not offered to the picker until a person moves them under "swappable" after a passing mount.
    cands = {f: {"label": fields.get(f, {}).get("name", f),
                 "options": {slug(s["label"]): {"words": [slug(s["label"]).replace("-", " ")], f: s["value"],
                                                "tested": "NOT TESTED: mined from payloadSamples"} for s in samples}}
             for f, samples in initialize.items() if f in fields and len(samples) > 1}
    rules = {"_meta": {"repo": name, "note": "No swaps are live. Move an option from _candidates to swappable after a mount proves it."},
             "swappable": {}, "blocked": {}, "incompatible": [], "_candidates": cands}

    targets = {paths.REPOS_DIR / f"{name}.json": config, paths.BANK_DIR / config["bank"]: bank, paths.BANK_DIR / config["rules"]: rules}
    clash = [str(p) for p in targets if p.exists()]
    if clash and not args.force:
        sys.exit("Not written, these already exist (use --force to overwrite):\n  " + "\n  ".join(clash))
    for p, data in targets.items():
        p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        print("wrote", p)
    print(f"\n{len(initialize)} label lists, {len(cands)} candidate swaps, {len(fields)} contract fields.\nTODO:")
    for t in todo:
        print("  -", t)


if __name__ == "__main__":
    main()
