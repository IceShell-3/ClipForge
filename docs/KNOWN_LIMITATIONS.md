# Known limitations — private alpha

**Distribution status:** private / unsigned. Not approved for public download until license and signing gates clear.

| Area | Limitation |
|---|---|
| Signing | Desktop builds may be unsigned; Windows SmartScreen / Defender may warn |
| Rust stubs | Defender may quarantine `%USERPROFILE%\.cargo\bin` proxies — use `tools/use-rust-toolchain.ps1` |
| Preview | Timeline preview is approximate (playhead + list), not frame-exact seamless cuts |
| Speech | faster-whisper optional; no auto model download |
| A10 | 60/120‑minute founder benchmarks may be **NOT VERIFIED** until measured on founder hardware |
| Packaging | Developer `cargo`/`npm` build path only; no public installer yet |
| Scaling | 125%/150% UI scaling **NOT VERIFIED** in automated CI |
| Burn-in captions | Sidecar SRT path tested; burn-in font/license path incomplete |
| Symlinks | Symlinked media/export paths are rejected |
| Network | Offline by default after setup; no unsolicited model/network calls |

See [LICENSES.md](LICENSES.md) and [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).
