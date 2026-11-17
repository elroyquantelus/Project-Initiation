# Test data assistant

Describe the test you need in plain English. The LLM picks a verified kit from the bank, the file checks run on it,
and one button mounts it in the test shell.

## Run the chat screen

You need the MFE and BFF running first (`pnpm serve` in each, `localhost:3003` for the shell).

Terminal 1, the API:

```bash
cd /Users/elroy.quan/test_bank_project
venv/bin/python server.py
```

Terminal 2, the screen:

```bash
cd /Users/elroy.quan/test_bank_project/ui
npm run dev
```

Open http://localhost:5173 (use `localhost`, not `127.0.0.1`; Vite only listens on `localhost`)

If `npm run dev` says it cannot find a `package.json` or a `dev` script, you are in the wrong folder. Run it from the `ui` folder, not the project root.

## Command line (no screen)

```bash
venv/bin/python ask_llm.py "Mobility activation in Ontario for a regular customer"   # pick + check + mount
python3 validate_params.py                                                           # check + mount init_params.json
```

## What is where

| Path | What it does |
| --- | --- |
| `ui/` | React chat screen (components in `ui/src/components`) |
| `server.py` | Small local API the screen talks to |
| `ask_llm.py` | Sends the request to the LLM, which only picks a kit id |
| `validate_params.py` | File checks, then mounts in the shell |
| `shell-runner/` | Drives Chrome on the test shell |
| `bank/` | Kits, known IDs, shell defaults |
