#!/usr/bin/env python3
"""mine_repo: draft the three bank files for a new MFE from that repo's own contract/ folder.

  venv/bin/python tools/mine_repo.py ~/Repositories/commerce-ux-promotion-selection-mfe --name promotion
Writes (never over an existing file unless --force):
  repos/<name>.json               config: title, ports (from config/default.yaml and the BFF's config/svrlocal.yaml), adapter "generic"
  bank/<name>.bank.json           one DRAFT kit (never verified) + label lists from the shell's payloadSamples
  bank/swap-rules.<name>.json     no swaps yet; mined options sit under "_candidates" until a mount proves them
Nothing here is verified. Real IDs live in the test environment, not the repo: a person adds real params to the
kit, mounts it, and only then marks it verified. Every guess is listed under TODO in the output.
The app's "Add MFE" tab uses build() and write() below.
"""
import argparse, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run from anywhere: find backend/ modules
import paths

SLUG = re.compile(r"[^a-z0-9]+")
EDITABLE = ("title", "mount", "call", "suggestions")  # config fields a person may set before the files are written


def slug(text):
    return SLUG.sub("-", text.lower()).strip("-")


def load(repo, name):
    f = repo / "contract" / name
    if not f.exists():
        raise ValueError(f"{f} not found. This repo has no contract/ folder like the rate plan one, so the files have to be written by hand.")
    return json.loads(f.read_text())


def port_in(text):
    """server.port from yaml text (no yaml library needed: it is always `server:` then `  port: N`)."""
    m = re.search(r"^server:\s*\n\s+port:\s*(\d+)", text or "", re.M)
    return int(m.group(1)) if m else None


def yaml_port(f):
    return port_in(f.read_text()) if f.exists() else None


def label_lists(shell_cfg, section):
    """field -> [{label, value, environment}] from payloadSamples (string values only)."""
    out = {}
    for field, spec in (shell_cfg["overrides"]["props"].get(section) or {}).items():
        samples = [{"label": s["name"], "value": s["payload"], "environment": "unverified"}
                   for s in spec.get("payloadSamples", []) if isinstance(s.get("payload"), str)]
        if samples:
            out[field] = samples
    return out


def build(repo_path, name, shell_port=None, bff_port=None, bff_repo=None, edits=None):
    """Draft the files in memory. Returns {name, config, bank, rules, targets, todo, ports, counts, clash}. Writes nothing.
    edits: optional {title, mount, call, suggestions} to set in the config. Raises ValueError with a plain reason."""
    name = slug(name or "")
    if not name:
        raise ValueError("Give the MFE a short name, for example promotion.")
    repo = Path(repo_path).expanduser()
    if not repo.is_dir():
        raise ValueError(f"{repo} is not a folder.")
    bff = Path(bff_repo).expanduser() if bff_repo else repo.with_name(re.sub(r"-mfe$", "-bff", repo.name))
    shell_port = shell_port or yaml_port(repo / "config" / "default.yaml")
    bff_port = bff_port or yaml_port(bff / "config" / "svrlocal.yaml")
    app, shell = load(repo, "mfe-app.contract.json"), load(repo, "mfe-test-shell.config.json")
    repo_name, bff_name = repo.name, bff.name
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
    for k, v in (edits or {}).items():
        if k in EDITABLE and v not in (None, ""):
            config[k] = v
    if not shell_port or not bff_port:
        todo.append("Set the missing port(s) in the config (placeholder port 0). Pass them yourself or point to the BFF repo")
    if config["mount"] == "wizard" and config["call"] == "TODO":
        todo.append("Set \"call\" to the BFF operation the MFE calls (needed for a wizard mount)")
    if not config["suggestions"]:
        todo.append("Add 2 suggestion chips (example requests shown in Chat)")
    todo.append("Check the mount type, and write adapters/<name>.py if the MFE needs real file checks")

    initialize, bootstrap = label_lists(shell, "initialize"), label_lists(shell, "bootstrap")
    bank = {"_meta": {"repo": name, "maxAgeDays": 7, "generatedFrom": f"{repo_name}/contract (mfe-app.contract.json, mfe-test-shell.config.json)",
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
    return {"name": name, "config": config, "bank": bank, "rules": rules, "targets": targets, "todo": todo,
            "ports": {"shell": shell_port, "bff": bff_port, "bffRepo": bff_name},
            "counts": {"labelLists": len(initialize), "candidateSwaps": len(cands), "contractFields": len(fields),
                       "missingMandatory": missing},
            "clash": [str(p) for p in targets if p.exists()]}


def write(result, force=False):
    """Write the drafted files. Refuses to overwrite unless force. Returns the written paths."""
    if result["clash"] and not force:
        raise FileExistsError("Not written, these already exist:\n  " + "\n  ".join(result["clash"]))
    for p, data in result["targets"].items():
        p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return [str(p) for p in result["targets"]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", help="path to the MFE repo (the folder with contract/)")
    ap.add_argument("--name", required=True, help="short name, e.g. promotion")
    ap.add_argument("--bff-repo", help="path to the BFF repo (default: the sibling whose name ends -bff instead of -mfe)")
    ap.add_argument("--shell-port", type=int, help="port of the MFE test shell")
    ap.add_argument("--bff-port", type=int, help="port of its BFF")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    args = ap.parse_args()
    try:
        r = build(args.repo, args.name, args.shell_port, args.bff_port, args.bff_repo)
        written = write(r, args.force)
    except (ValueError, FileExistsError) as e:
        sys.exit(str(e))
    p = r["ports"]
    print(f"ports: shell {p['shell'] or 'NOT FOUND'} (config/default.yaml), BFF {p['bff'] or 'NOT FOUND'} ({p['bffRepo']}/config/svrlocal.yaml)")
    for w in written:
        print("wrote", w)
    c = r["counts"]
    print(f"\n{c['labelLists']} label lists, {c['candidateSwaps']} candidate swaps, {c['contractFields']} contract fields.\nTODO:")
    for t in r["todo"]:
        print("  -", t)


if __name__ == "__main__":
    main()
