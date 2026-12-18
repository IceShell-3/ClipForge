# ClipForge AI — Status (master plan)

**Branch:** `main`  
**Updated:** 2026-12-18

## Current

PR [#4](https://github.com/IceShell-3/ClipForge/pull/4) **merged**. Local `main` synced.

### Stripe TEST

- `engine/.env` created from `docs/stripe-test.env.example` (**placeholders** — replace with Dashboard `sk_test_` + `price_`)
- `pip install -e ".[billing]"` done in engine venv
- Checkout will stay `NOT_CONFIGURED` until placeholders are replaced

### Pilot

- Sample rollup: `docs/fixtures/pilot-sample.csv` → A11 **NOT_VERIFIED** (3 synthetic rows)
- Private-alpha `.\tools\smoke.ps1` → **SMOKE_OK** (doctor + engine pytest + Phase 4 host)
- Real human pilot still needed: [PILOT.md](PILOT.md) with owned footage → metrics CSV → `.\tools\pilot-metrics.ps1`

### Doctor (this machine)

- ffmpeg/ffprobe + NVENC encode **PASS**
- Speech deps missing; use `tools\use-rust-toolchain.ps1` when PATH lacks rustc

## Blocked on you

1. Paste real Stripe Dashboard **test** `sk_test_` + `price_` into `engine/.env` (placeholders → `configured: false`)  
2. Run private pilot sessions and fill metrics (≥10 rows for A11)  
3. Separate approval for **live** charges / public download  
4. Merge follow-up [#5](https://github.com/IceShell-3/ClipForge/pull/5) (placeholder guard + smoke pytest scope)  
