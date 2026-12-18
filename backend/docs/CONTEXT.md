# Test Data Bank for Rate Plan Selection MFE: Project Context

Jira: CSEG-576 spike (sprint ended 2026-11-19). Notes written 2026-12-02.

## Goal

Build a bank of labelled, real init params for the Rate Plan Selection MFE, plus an AI lookup. A tester types a scenario in plain words and gets init params back. The AI never invents IDs.

Phase 2: match the tester's scenario to the closest verified kit, then swap single values (or groups of linked values) to fit the scenario, without creating mismatches. The LLM decides which kit and which swaps. Code decides whether a swap is allowed and writes the values.

## How init params work

Init params have two layers that must agree:

- Story layer: province, customer type, product family, transaction type.
- ID layer: `marketSegmentId`, `channelId`, `customerCategoryId`, `selectedProductTypeId`, `salesChannel`.

Request chain: test shell (localhost:3003, `/proxyApi`) → BFF (localhost:3903, POST `getEligibleRatePlans`) → apigw-st test gateway, env itn01.

Known behaviours:

- Empty results are HTTP 200 with `data: []` and alert `BFF-NO-ELIGIBLE-RATE-PLANS-FOUND-ALERT`.
- Quebec province code must be `PQ` for the discount rules API.
- The BFF mostly ignores `productFamilyName`. Product type decides the plans.
- Mobility plans exist only in segment `bb08e53d` (Ontario).

## Architecture

1. Bank (`bank/init-params.bank.json`) holds kits. Verified kits: `mobility-on-regular-act`, `ott-streaming-on-regular-act`, `ott-streaming-qc-regular-act`. Unverified kits are hidden and do not mount.
2. LLM (`backend/ask_llm.py`) gets a catalog of kits, each with the swaps allowed for its family (`swap_params.menu(family)`). It returns `{"kit_id", "swaps", "unmet", "reason"}`. It names field and option only, never IDs. One shot, no retry. It is not told about refusals.
3. Swap engine (`backend/swap_params.py`) reads `backend/bank/swap-rules.json`. For each swap it runs gates: not blocked → known field → known option → family allowed → tester used a word for the option → write. After the loop it checks `incompatible` rules (for example BC + Internet). Any refusal is shown on the card.
4. File checks (`validate_params.run_checks`) run on the swapped copy. Warnings only.
5. Mount (`shell-runner/validate-in-shell.js`) opens the shell in Chrome via Playwright, pastes four boxes, clicks Mount, and reports plans and alerts. A real mount is the final verdict.

Two loops:

- A: live chat. Does not use `runs/`.
- B: research. Replay captures from `runs/`, then real mount, then hand-edit `swap-rules.json`. The only automatic bank write is the re-test button.

## Swappable fields (`bank/swap-rules.json`)

| Field | Options | Writes |
| --- | --- | --- |
| `channel` | dir, dl, ki, rt, idr | `channelId`, `salesChannel.channelOrganizationTypeCd` |
| `province` | on, qc, bc | segment, province code (ON/PQ/BC), sales channel sample, contentful province, `channelId` |
| `customerCategory` | regular, consumer | `customerCategoryId` (top level and account details) |
| `productType` | streaming, internet, smarthome | type ID (subscriber and top level), `productFamilyName` |

Blocked: `marketSegment`, `transactionType`.
Incompatible: province `bc` with productType `internet` (0 plans in replay).

## Verified findings (itn01, 2026-12-01)

- Regular and Consumer categories return 20 plans on Streaming Ontario. Employee and Business return 0.
- Streaming, Internet, SmartHome work in ON and QC. BC + Internet returns 0.
- 90-combo replay (province × productType × category × channel): all return plans except BC + Internet.
- Transaction types returned plans in replay but are not unlocked (RENEW and CHANGE need an existing plan or phone number).
- Quebec Mobility returns 0 plans. Cause unknown. Tech lead asked.

## Files (see README.md for the folder layout)

- `backend/server.py`: API on 8000. Chat, mount, re-test, diff of changes.
- `backend/ask_llm.py`: LLM kit picker. Uses `openai` client to `https://api.fuelix.ai/v1`, model `claude-sonnet-4-5`, key in `.env`.
- `backend/swap_params.py`: swap engine and gates.
- `backend/validate_params.py`: file checks and `build_boxes` (four compact-JSON boxes).
- `bank/`: `init-params.bank.json`, `swap-rules.json`, `shell-defaults.json`, `market-segments.json`, `segment-support.json` (reference), `swap-results.json` (old log, reference).
- `shell-runner/validate-in-shell.js`: headless or visible Playwright mount.
- Research scripts in `backend/research/`: `chain_check.py` (quick BFF replay, ~2 s), `swap_finder.py` (category × transaction), `product_finder.py`, `combo_finder.py`, `swap_mount_test.py`. Battery: `backend/tests/test_battery.py` (16 prompts, `--mount`).
- `backend/runs/` (git-ignored, local only): replay captures and results. Key file `mobility-on-act.request.json` (real MFE → BFF capture, base for all finders; contains encoded customer ID and phone from shell samples, so check before any commit). Others: `combo-finder.json`, `swap-finder.json`, `product-finder.json`, `last-chain-check.json`, `paste/*.txt`. `ott-on.request.json` is a bad capture, ignore.
- `frontend/src`: React/Vite on 5173. `KitCard.jsx`, `ParamsPanel.jsx` (view and copy init params), `RetestButton.jsx`, `MountPanel.jsx`, `api.js`, `styles.css`.

## Done in phase 2

- Customer category and product type swaps unlocked and validated by replay and real mounts. Combined swaps tested.
- Chat screen click-through for 2 prompts.
- "What changed" panel, mount alerts box, last-verified date and re-test button, leftover warnings.
- View/copy init params, button at bottom right of the card.
- Consistency fixes: province code, channel type, category on account details, PQ/QC mix-up, QC kit contentful province, top-level product type. Kits now show 0 warnings.

## Staleness (added 2026-12-03)

- Each bank ID entry (customerCategoryId, marketSegmentId, channelId, selectedProductTypeId) has `environment`, `status` (ok / no-plans / stale / error), `lastTested`, `result`, `testedWith`. Limit: `_meta.maxAgeDays` = 7.
- `backend/recheck.py` replays due IDs against the BFF and mounts due kits, then stamps the bank. A kit that fails is marked stale and `verified=false`. It never edits `swap-rules.json`.
- `validate_params` warns on any ID older than the limit or stale.
- First run (2026-12-03): 39 IDs and 2 kits tested, 0 stale. Employee, Business, segment "All", and 6 channels (ALL, F2F, DL Outlet QC, DL Outlet NF, IDR Outlet ON) returned 0 plans on this base request, recorded as no-plans.
- Product types (added 2026-12-03): six in `initialize.selectedProductTypeId` (Streaming, Internet, SmartHome, Security, Mobility Smart Phone, Mobility Tablet), each with a `family`. Streaming/Internet/SmartHome and both Mobility types return plans (20/3/2/6/1). Security fails: the BFF rejects family `Security` (HTTP 400) and any other family gives HTTP 500 (TMF 620 Category API). Recorded as `error`.
- Not covered yet: ratePlanId, the swap rule values themselves (product type IDs are duplicated in `swap-rules.json`, copied by hand), and a schedule (run it by hand).

## Open items and unverified

- Alert box never shown with a real alert. Clipboard copy not confirmed in the browser pane.
- Only 2 of 16 battery prompts run through the screen. Battery not re-run on the new swaps.
- SmartHome mounts with an intermittent default-term alert.
- Not unlocked: transaction type, Employee/Business, AB/SK (no sales channel samples), Quebec Mobility, Mobility swaps beyond channel.
- Swap values were copied by hand from the shell config (`contract/mfe-test-shell.config.json` in the MFE repo) and can go stale unchecked.
- No retry loop that feeds a refusal back to the LLM. No "save as verified kit" loop.

## Proposed next steps (none started)

1. "Save as verified kit" button after a clean mount (tag `source: "chat"`, name prompt).
2. Re-run the 16-prompt battery with `--mount` on the new swaps.
3. Retry loop that sends refusal reasons back to the LLM once.
4. Multi-repo rollout: one shared bank with `repo` tags, per-repo settings, repo selector, configurable shell port and localStorage key, own repo with `.env.example`, no hard-coded paths. Promotion repo trial needs the promotion shell running (`pnpm install`, `pnpm serve` in `/Users/elroy.quan/Repositories/commerce-ux-promotion-selection-mfe`).
5. Unlock transaction type, Employee/Business, AB/SK, Quebec Mobility.
6. Scheduled re-tests of all kits.
7. Zoomed-in diagram of the single-value swap gates.

## Run it

Services needed: API 8000, Vite 5173, test shell 3003, BFF 3903.

```bash
cd backend
venv/bin/python server.py                # API
venv/bin/python -m tests.test_battery --mount        # 16-prompt battery with real mounts
venv/bin/python -m research.chain_check              # quick replay of the Mobility capture
cd ../frontend && npm run dev                        # UI
```

## Repo hygiene

Before committing: ignore `backend/.env`, `backend/venv/`, `frontend/node_modules/`, `__pycache__/` (all already in the root `.gitignore`). Keep or move `runs/mobility-on-act.request.json` after checking it for sensitive values. The rest of `runs/` can be gitignored, since results regenerate from the research scripts.
