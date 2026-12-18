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
- Real pilot: follow [PILOT.md](PILOT.md) with owned footage; append rows to metrics CSV; run `.\tools\pilot-metrics.ps1`

### Doctor (this machine)

- ffmpeg/ffprobe + NVENC encode **PASS**
- Speech deps missing; Rust stubs may need `tools\use-rust-toolchain.ps1` on PATH for Tauri

## Blocked on you

1. Edit `engine/.env` with real Stripe **test** secret + price (never commit)  
2. Run private pilot sessions and fill metrics  
3. Separate approval for **live** charges / public download  
