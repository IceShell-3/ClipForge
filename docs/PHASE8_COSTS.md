# Phase 8 costs & payment posture

**Live charges:** not authorized. Test-mode / local grants only until a separate launch approval after pilot metrics.

## Premium product (local)

| Feature | Free | Premium (`premium_local`) |
|---|---|---|
| Import / analyze / edit / undo | Yes | Yes |
| Draft presets `balanced`, `balanced_short` | Yes | Yes |
| Draft presets `youtube_long`, `highlight_dense` | No | Yes |
| Export `720p30`, `1080p30` | Yes | Yes |
| Export `1440p30` | No | Yes |

Offline: free paths never require network or an account. Missing entitlement → `ENTITLEMENT_REQUIRED` on premium presets only.

## Local test grant (private alpha)

```text
entitlement.activateLocal { "confirmation": "I_UNDERSTAND_TEST_ONLY" }
```

Writes `entitlement.json` under the workspace. Not a payment receipt.

## Stripe (documented, not provisioned)

If/when launch is approved:

- Use Stripe **test mode** first: Checkout Session + Customer Portal + webhooks.
- Verify signatures; idempotent webhook processing; store only `user_id`, customer id, subscription status, period end — never card data, media, paths, or EDL.
- Hosted tables stay minimal (see MASTER_PLAN §4.3).
- Approximate costs (verify on Stripe’s current pricing page before launch): percentage + fixed fee per successful charge; webhook/hosting on a small always-on endpoint; no ClipForge cloud GPU.

## Decline list

- No cloud rendering
- No automatic short-clip / thumbnail / analytics products
- No secrets in the desktop client
- No production keys in this repository
