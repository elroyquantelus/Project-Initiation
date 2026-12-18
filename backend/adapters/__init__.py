"""Per-MFE behaviour. Each repos/<name>.json names an adapter ("adapter": "rate_plan"); the adapter file in this
folder says how that MFE is checked and what is pasted in its shell. server.py and recheck.py never branch on the
repo name: they call these functions.

An adapter module provides:
  run_checks(params) -> list of findings      the file checks (levels ERROR, WARN, OK, INFO)
  boxes(params)      -> dict                  what the UI shows to copy: bootstrap, initialize, display, instance
  mount_input(params)-> JSON-able             what shell-runner is given (single-click: the four boxes; wizard: the params)
  HAS_IDS (optional) -> True                  the repo has bank IDs and plan IDs that recheck.py replays
"""
import importlib

from paths import load_repo


def load(repo):
    return importlib.import_module(f"adapters.{load_repo(repo)['adapter']}")
