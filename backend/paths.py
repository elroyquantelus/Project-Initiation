"""Single source for project paths. Everything resolves from the backend folder, so scripts work from any directory."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent  # .../backend
BANK_DIR = ROOT / "bank"
RUNS_DIR = ROOT / "runs"
SHELL_RUNNER = ROOT / "shell-runner" / "validate-in-shell.js"
ENV_FILE = ROOT / ".env"

REPOS_DIR = ROOT / "repos"


def repo_names():
    return sorted(p.stem for p in REPOS_DIR.glob("*.json"))


def load_repo(name="rate-plan"):
    """Settings for one MFE repo (bank file, swap rules, shell URL, how to mount). Raises ValueError for an unknown repo."""
    import json
    f = REPOS_DIR / f"{name}.json"
    if not f.exists():
        raise ValueError(f"Unknown repo '{name}'. Known: {', '.join(repo_names())}")
    cfg = json.loads(f.read_text())
    cfg["bank_path"] = BANK_DIR / cfg["bank"]
    cfg["rules_path"] = BANK_DIR / cfg["rules"]
    return cfg
