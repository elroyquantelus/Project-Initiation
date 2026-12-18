# Adding an MFE to the test bank

Each MFE has three files and, if it needs real checks, one adapter:

| File | What it holds |
|---|---|
| `repos/<name>.json` | title, adapter, shell and BFF URLs, mount type, suggestion chips |
| `bank/<name>.bank.json` | the kits (real params that mounted), plus label lists |
| `bank/swap-rules.<name>.json` | the tested swap options |
| `adapters/<adapter>.py` | optional: file checks and what is pasted in the shell |

## Quick path

1. Draft the files from the repo's `contract/` folder:
   `venv/bin/python tools/mine_repo.py ~/Repositories/<mfe repo> --name <name>`
   (ports come from the repo's `config/default.yaml` and the sibling `-bff` repo's `config/svrlocal.yaml`)
   (or ask Claude Code: `/add-mfe <repo path>`).
2. Fill the TODOs it prints (`call`, `mount`, suggestion chips, any port it could not find).
3. Add real params to the draft kit. The repo cannot tell you which IDs work in the test environment: ask a QA dev, or decode params copied from staging with `capture.py`.
4. Start the MFE's shell and BFF, restart `server.py`, pick the kit in the app and click **Mount**. Only after it mounts, set `"verified": true` with `verifiedOn`, `lastTested` and `result`.
5. For each swap you want, mount the swapped kit. Move the option from `_candidates` to `swappable` only if it works, with a `tested` note.
6. `venv/bin/python tools/check_bank.py` must pass. Open a pull request.

## Rules that keep the bank trustworthy
- Nothing is verified until a real mount passes. The generator never sets `verified`.
- The AI picker only offers verified kits and tested swap options, and never writes a value itself.
- A kit older than `maxAgeDays` shows Old on the dashboard. Re-test it.
