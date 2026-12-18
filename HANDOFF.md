# Test Data Bank: Handoff

Jira: CSEG-576 spike. Status: working MVP, local only, ready to demo.

## What it is

A bank of labelled, verified init params ("kits") for MFEs. You type a plain-language prompt and get init params back. The AI picks a kit and names swaps. Our code refuses anything unverified or untested, writes the real values into the params, and mounting in the real test shell proves they work. The AI never invents IDs.

## How to run

- Backend: `backend/server.py` (port 8000). Use `backend/venv/bin/python`. Restart it after switching branches or changing server code.
- Frontend: `frontend/` (`npm run build`).
- Backend secrets are in `backend/.env` (git-ignored). Never print or commit it.
- Mounting needs the test shell and BFF running: rate-plan 3003/3903, add-ons 3021/3921, promotion 3023/3982.

## Layout

- `backend/repos/<mfe>.json`: one config per MFE.
- `backend/bank/`: the kit files and swap rules (`init-params.bank.json`, `addons.bank.json`, `swap-rules*.json`).
- `backend/swap_params.py`: the swap gate.
- `backend/freshness.py`: the Fresh / Old / Failed / Untested badge. The age limit is 7 days.
- `backend/recheck.py`: re-tests IDs and old kits.
- `backend/tools/check_bank.py`: validates the bank files.
- `backend/tools/mine_repo.py`: drafts files for a new MFE.
- `.claude/skills/add-mfe/SKILL.md`: the `/add-mfe` skill. Use it to add a new MFE, with or without a `contract/` folder.
- `backend/docs/adding-an-mfe.md`: how to add an MFE by hand.

## State today (2026-12-18)

On the demo data, these are old: Streaming ON, Streaming QC, Optik MB, Amazon Prime, Koodo add-ons. These are fresh: Mobility ON, the two saved `+channel-dl` kits, Telus add-ons. Wireline Unlimited 60 and Mobility Unlimited 25G are untested.

The re-aging edits are not committed. Demo dates are hardcoded and must never be merged to `main`.

## Known limits

- Promotion MFE is blocked (expired quote IDs, broken staging).
- Port-In (`cse-port-in`) does not fit: no `contract/`, Storybook-based, no shell mount. No bank files were written for it.
- Three rate-plan kits are unverified: `ott-amazon-prime-on-regular-act` (mount failed on itn01, POQ-0102), `wireline-unlimited-60-on-regular-act` and `mobility-unlimited-25g-on-regular-act` (never tested). Chat never offers them and falls back to the closest verified kit with a warning.
- Mobility province swaps are refused (only the Ontario segment works). BC with internet has 0 plans.
- "Verified" means mounted on that date in itn01.
- The add-ons real mount and `tests/test_addons.py` were not run this round (servers were off).
- `backend/runs/mobility-on-act.request.json` is in git history and has an encoded customer ID and phone number from shell samples.

## Open decisions

- Delete `.DS_Store` files, `frontend/.vite/` and `backend/runs/ott-on.request.json` from disk. They are already untracked and ignored.
- Delete the two never-tested kits after the demo.
- Merge the modular work into `main`. Do not push or merge without the owner's word.

## Open features to add

- UI to paste params, mount and save as a draft kit (today this is a manual bank edit).
- Draft files for Port-In (`cse-port-in`) using the `/add-mfe` no-contract route.
- Real mount test for add-ons, and an end-to-end run of the no-contract `/add-mfe` route.
- Chat note when an exact but unverified kit was skipped (today it falls back silently).
- Fresh promotion quote IDs once staging is fixed, to unblock the promotion MFE.
- Province swaps for Mobility once more than the Ontario segment is verified.
