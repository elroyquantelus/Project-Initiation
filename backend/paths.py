"""Single source for project paths. Everything resolves from the backend folder, so scripts work from any directory."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent  # .../backend
BANK_DIR = ROOT / "bank"
RUNS_DIR = ROOT / "runs"
SHELL_RUNNER = ROOT / "shell-runner" / "validate-in-shell.js"
ENV_FILE = ROOT / ".env"
