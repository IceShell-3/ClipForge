export const site = {
  brand: "ClipForge AI",
  versionLabel: "private-alpha",
  headline: "Cut long recordings into a keep-list you control.",
  support:
    "A Windows-first local editor: import, analyze, draft, revise, and export 1080p on your machine. No login. No cloud render.",
  feedbackEmail: "feedback@clipforge.local",
  feedbackSubject: "[ClipForge feedback]",
};

export const features = [
  "Import local MP4/MKV without mutating the source",
  "Optional on-device analysis and deterministic rough cut",
  "Editable timeline: split, trim, remove, restore, reorder, undo/redo",
  "Watermark-free 1080p export to a folder you choose",
  "Optional premium (later): longer draft targets and 1440p — free offline MVP always works",
];

export const requirements = [
  "Windows 10/11 x64",
  "FFmpeg and FFprobe available locally",
  "Developer builds currently need Node, Python, Rust/MSVC, and WebView2",
  "GPU encode helps when available; CPU (libx264) is the minimum path",
];

export const installSteps = [
  "Clone the repository and run tools\\bootstrap.ps1 then tools\\doctor.ps1",
  "Use tools\\use-rust-toolchain.ps1 if Defender blocks Cargo stubs",
  "From apps\\desktop: npm install, then npm run tauri -- dev",
  "A public installer is not published yet — do not expect a download button that ships a binary",
];

export const privacyPoints = [
  "Media, transcripts, and edit lists stay on your PC by default",
  "No required account and no media upload endpoint on this site",
  "Speech models are never auto-downloaded; install only with explicit consent later",
  "Transcripts and project metadata are stored locally unencrypted unless your disk encryption covers them",
];

export const limitations = [
  {
    area: "Distribution",
    detail: "Private / unsigned alpha. Not approved for public download until license and signing gates clear.",
  },
  {
    area: "Preview",
    detail: "Timeline preview is approximate (playhead + list), not frame-exact seamless cuts.",
  },
  {
    area: "Packaging",
    detail: "Developer cargo/npm build path only; no public installer artifact yet.",
  },
  {
    area: "Benchmarks",
    detail: "60/120-minute founder benchmarks may be NOT VERIFIED until measured on founder hardware.",
  },
  {
    area: "Network",
    detail: "Offline by default after setup; no unsolicited model or network calls from the editor.",
  },
];

export const checksums = [
  { file: "ClipForge-Setup-win64.exe", version: "—", sha256: "not published" },
  { file: "ClipForge-portable-win64.zip", version: "—", sha256: "not published" },
];
