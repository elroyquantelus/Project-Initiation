#!/usr/bin/env python3
"""check_bank: sanity-check the config, bank and swap-rules files of each MFE (or one: --repo <name>).
Run from backend/:  venv/bin/python tools/check_bank.py
Catches the mistakes that otherwise show up as a crash in the app. Exit code 1 if anything is wrong."""
from pathlib import Path
import argparse, importlib, json, sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run from anywhere: find backend/ modules
import paths

CONFIG_KEYS = ("name", "title", "adapter", "bank", "rules", "shell", "bff", "mount")


def check(name):
    errs, warns = [], []
    try:
        cfg = paths.load_repo(name)
    except (ValueError, KeyError) as e:
        return [f"config: {e}"], warns
    for k in CONFIG_KEYS:
        if k not in cfg:
            errs.append(f"config: missing \"{k}\"")
    if cfg.get("mount") == "wizard" and cfg.get("call") in (None, "", "TODO"):
        warns.append("config: \"call\" is not set (needed for a wizard mount)")
    for key in ("shell", "bff"):
        if str(cfg.get(key, "")).endswith(":0"):
            warns.append(f"config: {key} port is a placeholder")
    try:
        ad = importlib.import_module(f"adapters.{cfg['adapter']}")
        for fn in ("run_checks", "boxes", "mount_input"):
            if not hasattr(ad, fn):
                errs.append(f"adapter {cfg['adapter']}: missing {fn}()")
    except Exception as e:
        errs.append(f"adapter: cannot import adapters.{cfg.get('adapter')} ({e})")
    for label, p in (("bank", cfg.get("bank_path")), ("rules", cfg.get("rules_path"))):
        if not p or not p.exists():
            errs.append(f"{label}: file not found ({p})")
    if errs:
        return errs, warns
    bank, rules = json.loads(cfg["bank_path"].read_text()), json.loads(cfg["rules_path"].read_text())
    ids = [k.get("id") for k in bank.get("scenarios", [])]
    for i in {i for i in ids if ids.count(i) > 1}:
        errs.append(f"bank: kit id \"{i}\" appears more than once")
    for k in bank.get("scenarios", []):
        kid = k.get("id", "?")
        for f in ("id", "name", "tags", "initParams"):
            if f not in k:
                errs.append(f"kit {kid}: missing \"{f}\"")
        if k.get("verified") and not (k.get("verifiedOn") and k.get("result")):
            errs.append(f"kit {kid}: verified but has no verifiedOn/result (was it really mounted?)")
        if not k.get("verified") and k.get("status") != "stale":
            warns.append(f"kit {kid}: not verified, so the picker will not offer it")
    for k in ("swappable", "blocked", "incompatible"):
        if k not in rules:
            errs.append(f"rules: missing \"{k}\"")
    for field, spec in rules.get("swappable", {}).items():
        for opt, v in spec.get("options", {}).items():
            if not v.get("tested"):
                errs.append(f"rules: {field}/{opt} has no \"tested\" note. Only mounted options belong here.")
    return errs, warns


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", help="one repo; default all")
    args = ap.parse_args()
    bad = 0
    for name in [args.repo] if args.repo else paths.repo_names():
        errs, warns = check(name)
        print(f"{name}: {'OK' if not errs else str(len(errs)) + ' error(s)'}" + (f", {len(warns)} note(s)" if warns else ""))
        for e in errs:
            print("  ERROR", e)
        for w in warns:
            print("  note ", w)
        bad += bool(errs)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
