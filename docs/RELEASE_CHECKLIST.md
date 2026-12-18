# Release checklist (private alpha)

Do **not** mark public distribution approved until every gate below is green or explicitly waived with an ADR.

## Build

- [ ] `engine` pytest green on Windows  
- [ ] `apps/desktop` typecheck + build  
- [ ] `cargo build` desktop host with `tools/use-rust-toolchain.ps1`  
- [ ] `.\tools\smoke.ps1` PASS  
- [ ] Version bumped; changelog notes; [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) current  

## Safety / licenses

- [ ] [LICENSES.md](LICENSES.md) reviewed for bundled deps  
- [ ] No secrets/media in git  
- [ ] Unsigned build labeled if shipping privately  
- [ ] Checksums recorded for any shared artifact  

## Gates

| Gate | Status |
|---|---|
| A7 cancel / crash recovery | tests + smoke |
| A8 offline after setup | manual / firewall review |
| A9 path/arg injection | security tests |
| A10 long benchmarks | measure or label NOT VERIFIED |
| Signing / public CDN | blocked until review |

## Packaging note

Preferred path: reviewed FFmpeg install + Python venv worker + Tauri host. PyInstaller one-dir sidecar is optional later. No admin required for ordinary use. No auto-update until signed authenticity is designed.

Private (unsigned) developer share only:

```powershell
.\tools\package-private-alpha.ps1
```

Writes `dist\private-alpha\` with `clipforge-desktop.exe`, `SHA256SUMS.txt`, and `private-alpha-manifest.json` (`publicDownloadApproved: false`). Do not put these on a public CDN until signing/license gates pass.
