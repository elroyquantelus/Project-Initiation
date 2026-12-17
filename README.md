# Test data assistant

Describe the test you need in plain English. The LLM picks a verified kit from the bank, swaps a few linked values to fit, the file checks run on it, and one button mounts it in the test shell.

## Layout

```
backend/
  server.py        local API the chat screen talks to
  ask_llm.py       LLM picks a kit and names swaps
  swap_params.py   swap rules engine and gates
  validate_params.py  file checks, then mounts in the shell
  recheck.py       re-tests IDs and kits older than the age limit and stamps them
  freshness.py     age rules shared by recheck.py and the file checks
  paths.py         project paths
  bank/            kits, swap rules, known IDs, shell defaults
  research/        one-off scripts that replay captures against the BFF to find what works
  tests/           test_battery.py (16 prompts, optional real mounts)
  runs/            captures and results from research scripts
  shell-runner/    Node + Playwright script that drives Chrome on the test shell
  examples/        sample bootstrap and init params
  docs/            CONTEXT.md (project background), mobility-call-map.md
  .env             FUELIX_API_KEY (not committed)
frontend/          React + Vite chat screen
```

## Run the chat screen

You need the MFE test shell (`localhost:3003`) and the BFF (`localhost:3903`) running first (`pnpm serve` in each).

Terminal 1, the API:

```bash
cd backend
venv/bin/python server.py
```

Terminal 2, the screen:

```bash
cd frontend
npm run dev
```

Open http://localhost:5173 (use `localhost`, not `127.0.0.1`; Vite only listens on `localhost`).

## Command line (no screen)

Run these from `backend/`:

```bash
venv/bin/python ask_llm.py "Mobility activation in Ontario for a regular customer"   # pick + check + mount
venv/bin/python validate_params.py                                                           # check + mount runs/init_params.json
venv/bin/python -m tests.test_battery --mount                                                 # 16 prompts, real mounts
```

## Keeping IDs fresh

Every ID in the bank (customer category, market segment, channel, product type) carries `environment`, `status`, `lastTested`, `result` and `testedWith`. The age limit is `_meta.maxAgeDays` in the bank (7). The file checks warn on any ID older than that or marked stale.

```bash
venv/bin/python recheck.py --dry-run   # what is due
venv/bin/python recheck.py             # re-test what is due, in every repo (each repo's shell + BFF must be running)
venv/bin/python recheck.py --repo addons   # one repo only. A repo whose servers are off is skipped, never marked stale
venv/bin/python recheck.py --all       # re-test everything
```

`stale` means it had plans last time and has none now. A failed kit is marked stale and the picker stops offering it. The re-test button on the card brings it back after a pass. Results go to `runs/recheck-report.json`.

Each kit card shows a badge from these stamps: **Fresh** (tested inside the age limit), **Old** (past it), **Failed** (its last re-test failed) or **Untested**. The re-test button on the card updates it at once.

**Save as verified kit.** After a swapped kit mounts OK, the mount panel offers this button. It adds the swapped version to the bank as a new verified kit (id `<base>+<swaps>`). The server only accepts it when that mount's own result says `MOUNTED OK`, and refuses a kit with no swaps.

To run the re-check on a timer, add a cron line (the shells and BFFs must be up at that time), for example every weekday at 08:00:

```
0 8 * * 1-5  cd /Users/elroy.quan/test_bank_project/backend && venv/bin/python recheck.py >> runs/recheck.log 2>&1
```

## Asking for a value

Devs often ask for one value, not a scenario: "give me a plan ID that qualifies", "use plan id <id>", "quote id <id>". The AI picks a kit (the first verified kit if none is named) and the code fills in the value:

- **Plan ID, "qualified":** taken from the bank list `initialize.ratePlanProductOfferingId`, only if it qualified for the kit's exact product type, segment, channel and customer category and is fresh. If there is none, the swap is refused with a reason.
- **Plan ID or quote ID, "typed":** only an ID written in the request. It is not verified, and the card says so.
- Quote IDs expire and the bank cannot create them. A mount passing does not prove a quote ID is good.

`venv/bin/python plan_ids.py` collects plan IDs from the BFF. `recheck.py` runs it when the list is empty or older than the age limit.

## Research scripts

Run from `backend/`. Each needs the shell and BFF running.

```bash
venv/bin/python -m research.chain_check                 # replay the Mobility capture
venv/bin/python -m research.swap_finder                 # customer category x transaction type
venv/bin/python -m research.product_finder              # product type x family x province
venv/bin/python -m research.combo_finder                # 90-combo replay
venv/bin/python -m research.swap_mount_test [variant]   # real mounts of swapped Mobility kits
```

## Setup on a new machine

```bash
cd backend && python3 -m venv venv && venv/bin/pip install -r requirements.txt
cd shell-runner && npm install
cd ../../frontend && npm install
```

Put `FUELIX_API_KEY=...` in `backend/.env`.

## More than one MFE (repos)

Each MFE repo has a settings file in `backend/repos/` (bank file, swap rules, shell URL, how to mount). The chat screen has an **MFE** picker; the API takes `"repo"` on `/api/chat`, `/api/mount` and `/api/retest` (default `rate-plan`).

| Repo | Bank | Swap rules | Mount |
|---|---|---|---|
| `rate-plan` | `bank/init-params.bank.json` | `bank/swap-rules.json` | Single Click Mount (`shell-runner/validate-in-shell.js`) |
| `addons` | `bank/addons.bank.json` | `bank/swap-rules.addons.json` | Mount Wizard (`shell-runner/mount-wizard.js`) |

Add-ons needs its shell (3021) and BFF (3921). `venv/bin/python addons.py` replays every add-ons kit; `venv/bin/python -m tests.test_addons` replays every allowed swap. Restart `server.py` after pulling these changes.
Promotion is not set up: its sample quote IDs are expired and staging has no working params yet.
