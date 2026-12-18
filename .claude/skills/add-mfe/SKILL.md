---
name: add-mfe
description: Add a new MFE (a repo with a contract/ folder) to the test data bank. Drafts its config, bank and swap-rules files from the repo, fills what can be known from the repo, and lists what a person must supply. Use for "add the promotion MFE to the bank" or /add-mfe <repo path>.
---

# Add an MFE to the test bank

Run from `backend/`. Rules: never invent IDs, never mark a kit `verified`, never put an untested option under `swappable`.

1. **Mine the repo.** `venv/bin/python tools/mine_repo.py <repo path> --name <short name>` (it reads the ports from the repo's `config/default.yaml` and the sibling `-bff` repo's `config/svrlocal.yaml`; pass `--bff-repo`, `--shell-port` or `--bff-port` if it says NOT FOUND). It writes `repos/<name>.json`, `bank/<name>.bank.json`, `bank/swap-rules.<name>.json` and prints a TODO list. If the repo has no `contract/` folder it stops: tell the user the files must be written by hand and point to `backend/docs/adding-an-mfe.md`.
2. **Fill what the repo can tell you.** Read the repo and set, in the config: any port the miner reported NOT FOUND, `mount` (does the shell have Single Click Mount, or is it a wizard) and `call` (the BFF operation it uses, check the BFF repo's routes), and 2 `suggestions` chips. Fix `title`. Use the repo's own mocks or fixtures for tags only; do not copy IDs from them into a kit as if they were verified.
3. **Adapter.** `generic` has no file checks. If the MFE clearly needs checks or a different shell input, copy `adapters/addons.py` to `adapters/<name>.py` and adapt it, then set `"adapter"` in the config. Otherwise leave it.
4. **Validate.** `venv/bin/python tools/check_bank.py --repo <name>`. Fix every ERROR. Notes about an unverified kit or a placeholder port are expected.
5. **Hand over.** Tell the user, in plain words, what is left for a person: real params for the draft kit (from a QA dev, or `capture.py` on params copied from staging), starting the shell and BFF, mounting the kit and marking it verified, then moving each candidate swap from `_candidates` to `swappable` only after a passing mount. Do not do these yourself.
