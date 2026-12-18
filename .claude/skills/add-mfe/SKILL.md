---
name: add-mfe
description: Add a new MFE (any repo, with or without a contract/ folder) to the test data bank. Drafts its config, bank and swap-rules files from the repo, fills what can be known from the repo, and lists what a person must supply. Use for "add the promotion MFE to the bank" or /add-mfe <repo path>.
---

# Add an MFE to the test bank

Run from `backend/`. Rules: never invent IDs, never mark a kit `verified`, never put an untested option under `swappable`.

1. **Mine the repo.** `venv/bin/python tools/mine_repo.py <repo path> --name <short name>` (it reads the ports from the repo's `config/default.yaml` and the sibling `-bff` repo's `config/svrlocal.yaml`; pass `--bff-repo`, `--shell-port` or `--bff-port` if it says NOT FOUND). It writes `repos/<name>.json`, `bank/<name>.bank.json`, `bank/swap-rules.<name>.json` and prints a TODO list. If the repo has no `contract/` folder it stops: use the no-contract route below instead.
2. **Fill what the repo can tell you.** Read the repo and set, in the config: any port the miner reported NOT FOUND, `mount` (does the shell have Single Click Mount, or is it a wizard) and `call` (the BFF operation it uses, check the BFF repo's routes), and 2 `suggestions` chips. Fix `title`. Use the repo's own mocks or fixtures for tags only; do not copy IDs from them into a kit as if they were verified.
3. **Adapter.** `generic` has no file checks. If the MFE clearly needs checks or a different shell input, copy `adapters/addons.py` to `adapters/<name>.py` and adapt it, then set `"adapter"` in the config. Otherwise leave it.
4. **Validate.** `venv/bin/python tools/check_bank.py --repo <name>`. Fix every ERROR. Notes about an unverified kit or a placeholder port are expected.
5. **Hand over.** Tell the user, in plain words, what is left for a person: real params for the draft kit (from a QA dev, or `capture.py` on params copied from staging), starting the shell and BFF, mounting the kit and marking it verified, then moving each candidate swap from `_candidates` to `swappable` only after a passing mount. Do not do these yourself.

## No contract/ folder (also monorepos with `mfe/` and `bff/` folders)

The miner does not apply. Scan the repo yourself and write the same three files by hand (copy the shape from `backend/repos/addons.json`, `bank/addons.bank.json`, `bank/swap-rules.addons.json`; adapter `generic`). Read at least: README, `package.json`, the MFE's props/types (search for `initialize`, `bootstrap`, `Props`), config files (`config/*.ts` or `*.yaml`) for ports, `*.stories.tsx` and test fixtures for sample params, and the BFF's routes and its own contract json for the operation name (`call`).

- Every value you write must come from a file you read. Put the source (file path) in the kit's `notes`, and list gaps under `knownIssues`.
- Never invent IDs. A sample ID in a story or fixture goes in the draft kit only if the file says what it is, and the kit stays `verified: false`.
- Options seen in code or stories go under `_candidates` in the rules file, never `swappable`.
- Run step 4 (validate) and step 5 (hand over) as usual. Say plainly which parts were inferred from code instead of a contract.
