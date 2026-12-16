# Remotion Captions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preview and export ClipForge word-level karaoke captions from one Remotion composition, while FFmpeg still trims, reframes, and encodes.

**Architecture:** `ClipCaptions` draws the current overlay look. Preview mounts it in `@remotion/player` as a caption layer synced to the existing `<video>` clock, with `CaptionOverlay` if the player throws. Export runs FFmpeg without the ASS filter, then `npx remotion render` over that file. Remotion failure falls back to the ASS burn-in when an ASS file exists.

**Tech Stack:** Remotion 4, `@remotion/player`, `@remotion/cli`, Next.js client components, FastAPI render queue, FFmpeg, Vitest, pytest.

## Global Constraints

- Caption cues stay the existing JSON: `lines[].words[].start/end/text`. No new caption style.
- Look: centered, uppercase, active word `#FFE14A`, same text shadow as `CaptionOverlay`.
- A word is active when time is `>= word.start` and `< word.end` (seconds on the clip timeline).
- Preview does not play a second copy of the source. The existing `<video>` stays. The player is the caption layer, seeked to `currentTime`.
- If the player throws, that view shows `CaptionOverlay`.
- Export step 1: FFmpeg without the ASS subtitles filter. Step 2: `npx remotion render` in `frontend/` with a props JSON file under the data directory.
- If Remotion is missing, times out, or exits non-zero, and an ASS file exists, re-run FFmpeg with the ASS burn-in. The job still completes.
- If there is no ASS file either, keep the caption-free FFmpeg output and finish the job.
- Log exactly one of `captions=remotion`, `captions=ass`, `captions=none`.
- Props path must stay inside the data directory. Do not pass arbitrary paths to the CLI.
- CI does not run `remotion render` and does not download a browser.
- No crop, follow-subject, or encoder work moves into Remotion. No cloud render.

## File map

| File | Responsibility |
| --- | --- |
| `frontend/remotion/activeWord.ts` | Pure active-word helper |
| `frontend/remotion/activeWord.test.ts` | Vitest for that helper |
| `frontend/remotion/ClipCaptions.tsx` | Composition: optional video plus karaoke words |
| `frontend/remotion/index.ts` | Registers composition id `ClipCaptions` |
| `frontend/remotion.config.ts` | Remotion config |
| `frontend/components/RemotionCaptionLayer.tsx` | Player wrapper and overlay fallback |
| `frontend/components/RemotionCaptionLayer.test.tsx` | Player throw falls back |
| `frontend/views/AnalysisPage.tsx` | Use the layer with clip-relative time |
| `frontend/views/StudioPage.tsx` | Use the layer with clip-relative time |
| `frontend/next.config.ts` | Transpile Remotion packages |
| `frontend/package.json` | `remotion`, `@remotion/player`, `@remotion/cli` |
| `backend/app/services/remotion_captions.py` | Props file, CLI argv, path check |
| `backend/app/services/render.py` | Two-step export and log line |
| `backend/tests/test_remotion_captions.py` | Argv with and without ASS; CLI argv shape |

---

### Task 1: Active word helper and Remotion composition

**Files:**
- Modify: `frontend/package.json` (via npm install)
- Modify: `frontend/next.config.ts`
- Create: `frontend/remotion/activeWord.ts`
- Create: `frontend/remotion/activeWord.test.ts`
- Create: `frontend/remotion/ClipCaptions.tsx`
- Create: `frontend/remotion/index.ts`
- Create: `frontend/remotion.config.ts`
- Test: `frontend/remotion/activeWord.test.ts`

**Interfaces:**
- Consumes: `CaptionCues` from `@/lib/types`
- Produces:
  - `activeCaptionWord(cues: CaptionCues | null | undefined, timeSeconds: number): { text: string; start: number; end: number } | null`
  - `ClipCaptions` props: `{ cues: CaptionCues | null; clipSrc: string; durationSeconds: number }`
  - Composition id string `ClipCaptions`
  - `CAPTION_FPS = 30`

- [ ] **Step 1: Write the failing test**

Create `frontend/remotion/activeWord.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { activeCaptionWord } from "./activeWord";

const cues = {
  generated: true,
  lines: [
    {
      start: 0,
      end: 2,
      words: [
        { text: "hello", start: 0, end: 1 },
        { text: "world", start: 1, end: 2 },
      ],
    },
  ],
};

describe("activeCaptionWord", () => {
  it("highlights only the word that contains the time", () => {
    expect(activeCaptionWord(cues, 0.5)?.text).toBe("hello");
    expect(activeCaptionWord(cues, 1.2)?.text).toBe("world");
    expect(activeCaptionWord(cues, 2)?.text).toBeNull();
  });

  it("returns null when cues were not generated", () => {
    expect(activeCaptionWord({ generated: false, lines: cues.lines }, 0.5)).toBeNull();
    expect(activeCaptionWord(null, 0.5)).toBeNull();
  });
});
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd frontend; npx vitest run remotion/activeWord.test.ts`

Expected: FAIL because `./activeWord` does not exist.

- [ ] **Step 3: Implement the helper, composition, and Remotion entry**

Run:

```powershell
cd frontend
npm install remotion@^4.0.0 @remotion/player@^4.0.0
npm install -D @remotion/cli@^4.0.0
```

Create `frontend/remotion/activeWord.ts`:

```ts
import type { CaptionCues, CaptionWord } from "@/lib/types";

export const CAPTION_FPS = 30;

export function activeCaptionWord(
  cues: CaptionCues | null | undefined,
  timeSeconds: number
): CaptionWord | null {
  if (!cues?.generated) return null;
  for (const line of cues.lines) {
    for (const word of line.words) {
      if (timeSeconds >= word.start && timeSeconds < word.end) return word;
    }
  }
  return null;
}
```

Create `frontend/remotion/ClipCaptions.tsx`:

```tsx
import { AbsoluteFill, OffthreadVideo, useCurrentFrame, useVideoConfig } from "remotion";
import type { CaptionCues } from "@/lib/types";
import { activeCaptionWord } from "./activeWord";

export type ClipCaptionProps = {
  cues: CaptionCues | null;
  clipSrc: string;
  durationSeconds: number;
};

const shadow = "0 0 4px #000, 0 2px 0 #000, 2px 0 0 #000, -2px 0 0 #000";

export const ClipCaptions: React.FC<ClipCaptionProps> = ({ cues, clipSrc }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;
  const active = activeCaptionWord(cues, time);
  const line = cues?.generated
    ? cues.lines.find((item) => time >= item.start && time <= item.end)
    : undefined;

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent" }}>
      {clipSrc ? <OffthreadVideo src={clipSrc} /> : null}
      {line ? (
        <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
          <p
            style={{
              maxWidth: "18ch",
              textAlign: "center",
              fontSize: 64,
              fontWeight: 900,
              textTransform: "uppercase",
              letterSpacing: "0.05em",
              color: "white",
              textShadow: shadow,
              margin: 0,
            }}
          >
            {line.words.map((word) => (
              <span
                key={`${word.start}-${word.text}`}
                style={{ color: active && active.start === word.start ? "#FFE14A" : "white" }}
              >
                {word.text}{" "}
              </span>
            ))}
          </p>
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};
```

Create `frontend/remotion/index.ts`:

```tsx
import { Composition } from "remotion";
import { CAPTION_FPS } from "./activeWord";
import { ClipCaptions, type ClipCaptionProps } from "./ClipCaptions";

const defaultProps: ClipCaptionProps = {
  cues: null,
  clipSrc: "",
  durationSeconds: 1,
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ClipCaptions"
      component={ClipCaptions}
      fps={CAPTION_FPS}
      width={1080}
      height={1920}
      durationInFrames={CAPTION_FPS}
      defaultProps={defaultProps}
      calculateMetadata={({ props }) => ({
        durationInFrames: Math.max(1, Math.ceil(props.durationSeconds * CAPTION_FPS)),
      })}
    />
  );
};
```

Create `frontend/remotion.config.ts`:

```ts
import { Config } from "@remotion/cli/config";

Config.setEntryPoint("./remotion/index.ts");
```

In `frontend/next.config.ts`, add `transpilePackages: ["remotion", "@remotion/player"]` to `nextConfig`.

- [ ] **Step 4: Run the test to verify it passes**

Run: `cd frontend; npx vitest run remotion/activeWord.test.ts`

Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/next.config.ts frontend/remotion
git commit -m "feat(captions): add Remotion karaoke composition"
```

---

### Task 2: Preview layer in Analysis and Studio

**Files:**
- Create: `frontend/components/RemotionCaptionLayer.tsx`
- Create: `frontend/components/RemotionCaptionLayer.test.tsx`
- Modify: `frontend/views/AnalysisPage.tsx`
- Modify: `frontend/views/StudioPage.tsx`
- Test: `frontend/components/RemotionCaptionLayer.test.tsx`

**Interfaces:**
- Consumes: `ClipCaptions`, `CAPTION_FPS`, `CaptionCues`, `CaptionOverlay`
- Produces: `RemotionCaptionLayer({ cues, currentTime, durationSeconds }: { cues: CaptionCues | null | undefined; currentTime: number; durationSeconds: number })`

- [ ] **Step 1: Write the failing test**

Create `frontend/components/RemotionCaptionLayer.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RemotionCaptionLayer } from "./RemotionCaptionLayer";

vi.mock("@remotion/player", () => ({
  Player: () => {
    throw new Error("player failed");
  },
}));

const cues = {
  generated: true,
  lines: [
    {
      start: 0,
      end: 1,
      words: [{ text: "hello", start: 0, end: 1 }],
    },
  ],
};

describe("RemotionCaptionLayer", () => {
  it("falls back to the caption overlay when the player throws", () => {
    render(<RemotionCaptionLayer cues={cues} currentTime={0.2} durationSeconds={10} />);
    expect(screen.getByTestId("tiktok-caption")).toHaveTextContent(/hello/i);
  });
});
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd frontend; npx vitest run components/RemotionCaptionLayer.test.tsx`

Expected: FAIL because `RemotionCaptionLayer` is not defined.

- [ ] **Step 3: Implement the layer and swap both call sites**

Create `frontend/components/RemotionCaptionLayer.tsx`:

```tsx
"use client";

import { Component, type ReactNode, useEffect, useRef } from "react";
import { Player, type PlayerRef } from "@remotion/player";
import { CaptionOverlay } from "@/components/CaptionOverlay";
import type { CaptionCues } from "@/lib/types";
import { CAPTION_FPS } from "@/remotion/activeWord";
import { ClipCaptions } from "@/remotion/ClipCaptions";

class CaptionBoundary extends Component<{ fallback: ReactNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) return this.props.fallback;
    return this.props.children;
  }
}

export function RemotionCaptionLayer({
  cues,
  currentTime,
  durationSeconds,
}: {
  cues: CaptionCues | null | undefined;
  currentTime: number;
  durationSeconds: number;
}) {
  const playerRef = useRef<PlayerRef>(null);
  const safeCues = cues?.generated ? cues : null;
  const duration = Math.max(durationSeconds, 0.1);
  const overlay = <CaptionOverlay cues={safeCues} currentTime={currentTime} />;

  useEffect(() => {
    const frame = Math.max(0, Math.min(Math.floor(currentTime * CAPTION_FPS), Math.floor(duration * CAPTION_FPS) - 1));
    playerRef.current?.seekTo(frame);
  }, [currentTime, duration]);

  return (
    <CaptionBoundary fallback={overlay}>
      <div className="pointer-events-none absolute inset-0">
        <Player
          ref={playerRef}
          component={ClipCaptions}
          inputProps={{ cues: safeCues, clipSrc: "", durationSeconds: duration }}
          durationInFrames={Math.max(1, Math.ceil(duration * CAPTION_FPS))}
          fps={CAPTION_FPS}
          compositionWidth={1080}
          compositionHeight={1920}
          controls={false}
          autoPlay={false}
          clickToPlay={false}
          style={{ width: "100%", height: "100%" }}
        />
      </div>
    </CaptionBoundary>
  );
}
```

In `frontend/views/AnalysisPage.tsx`, replace the `CaptionOverlay` block with:

```tsx
<RemotionCaptionLayer
  cues={selected ? { generated: true, lines: selected.caption_lines ?? [] } : null}
  currentTime={selected ? Math.max(0, playhead - selected.start_time) : 0}
  durationSeconds={selected ? Math.max(0.1, selected.end_time - selected.start_time) : 1}
/>
```

Import `RemotionCaptionLayer` from `@/components/RemotionCaptionLayer` and drop the `CaptionOverlay` import if nothing else in the file uses it.

In `frontend/views/StudioPage.tsx`, replace the `CaptionOverlay` block. Find the clip whose range contains `playhead` (the same `clips.find` already there) and render:

```tsx
<RemotionCaptionLayer
  cues={matchedClip?.caption_cues ?? null}
  currentTime={matchedClip ? Math.max(0, playhead - matchedClip.start_time) : 0}
  durationSeconds={matchedClip ? Math.max(0.1, matchedClip.end_time - matchedClip.start_time) : 1}
/>
```

`matchedClip` is the result of the existing `clips.find(...)`. Keep that predicate.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd frontend; npx vitest run components/RemotionCaptionLayer.test.tsx remotion/activeWord.test.ts; npm run typecheck`

Expected: both Vitest files PASS and `tsc --noEmit` is clean.

- [ ] **Step 5: Commit**

```bash
git add frontend/components/RemotionCaptionLayer.tsx frontend/components/RemotionCaptionLayer.test.tsx frontend/views/AnalysisPage.tsx frontend/views/StudioPage.tsx
git commit -m "feat(captions): preview karaoke captions with the Remotion player"
```

---

### Task 3: Export through Remotion with ASS fallback

**Files:**
- Create: `backend/app/services/remotion_captions.py`
- Modify: `backend/app/services/render.py` (the successful encode path that builds argv and writes logs)
- Test: `backend/tests/test_remotion_captions.py`

**Interfaces:**
- Consumes: `_build_ffmpeg_argv`, `ensure_within_directory`, caption cue JSON on the clip, `caption_ass_path`
- Produces:
  - `remotion_render_argv(props_path: Path, output_path: Path) -> list[str]`
  - `write_remotion_props(captions_dir: Path, job_id: str, cues: dict, clip_src: Path, duration_seconds: float) -> Path`
  - `run_remotion_render(frontend_dir: Path, props_path: Path, output_path: Path, timeout_s: int = 180) -> bool`
  - Log token `captions=remotion` | `captions=ass` | `captions=none`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_remotion_captions.py`:

```python
from pathlib import Path

from app.services.remotion_captions import remotion_render_argv, write_remotion_props
from app.services.render import _build_ffmpeg_argv


def test_caption_free_ffmpeg_argv_has_no_subtitles(tmp_path: Path):
    argv = _build_ffmpeg_argv(
        ffmpeg_path="ffmpeg",
        source_path=tmp_path / "in.mp4",
        output_path=tmp_path / "out.mp4",
        start_time=0,
        duration=5,
        aspect_ratio="9:16",
        reframe_mode="center_crop",
        encoder="libx264",
        has_audio=True,
        caption_ass=None,
    )
    assert "subtitles=" not in " ".join(argv)


def test_ass_fallback_argv_includes_subtitles(tmp_path: Path):
    ass = tmp_path / "clip.ass"
    ass.write_text("[Script Info]", encoding="utf-8")
    argv = _build_ffmpeg_argv(
        ffmpeg_path="ffmpeg",
        source_path=tmp_path / "in.mp4",
        output_path=tmp_path / "out.mp4",
        start_time=0,
        duration=5,
        aspect_ratio="9:16",
        reframe_mode="center_crop",
        encoder="libx264",
        has_audio=True,
        caption_ass=ass,
    )
    assert "subtitles=" in " ".join(argv)


def test_remotion_argv_passes_props_file(tmp_path: Path):
    props = tmp_path / "job.remotion.json"
    output = tmp_path / "out.mp4"
    argv = remotion_render_argv(props_path=props, output_path=output)
    assert argv[:3] == ["npx", "remotion", "render"]
    assert "ClipCaptions" in argv
    assert "--props" in argv
    assert str(props) in argv
    assert str(output) in argv
    joined = " ".join(argv)
    assert "generated" not in joined


def test_write_remotion_props_stays_in_captions_dir(tmp_path: Path):
    captions = tmp_path / "captions"
    captions.mkdir()
    clip = tmp_path / "exports" / "clip.mp4"
    clip.parent.mkdir()
    clip.write_bytes(b"x")
    path = write_remotion_props(
        captions_dir=captions,
        job_id="job-1",
        cues={"generated": True, "lines": []},
        clip_src=clip,
        duration_seconds=4.5,
    )
    assert path.parent == captions
    text = path.read_text(encoding="utf-8")
    assert "job-1" in path.name
    assert "4.5" in text
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_remotion_captions.py -v`

Expected: FAIL with `ImportError` for `remotion_captions`. The two `_build_ffmpeg_argv` tests can pass before the module exists; the import failure is the expected red bar. After the import exists, `remotion_render_argv` and `write_remotion_props` must still be implemented until Step 3.

- [ ] **Step 3: Implement the helper and the render-job branch**

Create `backend/app/services/remotion_captions.py`:

```python
"""Render karaoke captions with the local Remotion CLI. Never uploads media."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from app.core.security import ensure_within_directory

REMOTION_TIMEOUT_S = 180


def remotion_render_argv(*, props_path: Path, output_path: Path) -> list[str]:
    return [
        "npx",
        "remotion",
        "render",
        "remotion/index.ts",
        "ClipCaptions",
        str(output_path),
        "--props",
        str(props_path),
    ]


def write_remotion_props(
    *,
    captions_dir: Path,
    job_id: str,
    cues: dict,
    clip_src: Path,
    duration_seconds: float,
) -> Path:
    target = captions_dir / f"{job_id}.remotion.json"
    path = ensure_within_directory(captions_dir, target)
    payload = {
        "cues": cues,
        "clipSrc": str(clip_src),
        "durationSeconds": duration_seconds,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def run_remotion_render(
    *,
    frontend_dir: Path,
    props_path: Path,
    output_path: Path,
    timeout_s: int = REMOTION_TIMEOUT_S,
) -> bool:
    argv = remotion_render_argv(props_path=props_path, output_path=output_path)
    try:
        completed = subprocess.run(
            argv,
            cwd=str(frontend_dir),
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0 and output_path.is_file()
```

In `backend/app/services/render.py`, where a successful FFmpeg attempt currently treats the output as final:

- If the clip has generated caption cues, call `_build_ffmpeg_argv` with `caption_ass=None` for that attempt.
- After FFmpeg succeeds, call `write_remotion_props` using `settings.captions_dir`, the render job id, `clip.caption_cues_json`, the FFmpeg output path, and the clip duration.
- Render into a sibling file `output.remotion.mp4` under the same exports directory via `ensure_within_directory`.
- Call `run_remotion_render` with `frontend_dir` = the repo `frontend/` directory (`Path(__file__).resolve().parents[3] / "frontend"` from `backend/app/services/render.py` is `parents[2]` because the file is `backend/app/services/render.py`; use `parents[3]` only if that resolves to the repo root — count from the file: `services` → `app` → `backend` → repo, so `parents[3]`).
- On success, replace the download output with the Remotion file and append `captions=remotion`.
- On failure, if `caption_ass` is a real file, run FFmpeg again with `caption_ass` set and append `captions=ass`.
- If that second pass is not possible, keep the caption-free file and append `captions=none`.
- If there were no generated cues, keep today’s single FFmpeg call with `caption_ass` when the file exists (`captions=ass`) or without it (`captions=none`).

Do not log the props JSON. Log only the argv and the `captions=` token.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_remotion_captions.py tests/test_captions.py tests/test_reframe_ffmpeg.py -q`

Expected: PASS. Do not run `npx remotion render`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/remotion_captions.py backend/app/services/render.py backend/tests/test_remotion_captions.py
git commit -m "feat(render): burn karaoke captions with Remotion and fall back to ASS"
```

---

## Self-review

1. **Spec coverage:** Shared composition and look — Task 1. Preview plus overlay fallback and clip-relative time — Task 2. Two-step export, ASS fallback, log token, props inside the data dir, no CI render — Task 3.
2. **Placeholders:** none. The render-job edit names the existing argv helper, the cue field, and the three log tokens.
3. **Types:** `ClipCaptionProps` fields `cues`, `clipSrc`, `durationSeconds` match the props JSON keys. `activeCaptionWord` uses `>= start` and `< end`. Composition id is `ClipCaptions` in both the Remotion entry and the CLI argv.

## Execution handoff

Plan complete and saved to `docs/superpowers/plans/2026-12-16-remotion-captions.md`. Two execution options:

**1. Subagent-Driven (recommended)** — fresh subagent per task, review between tasks

**2. Inline Execution** — execute tasks in this session with checkpoints

Which approach?
