# Remotion captions for preview and export

Shared Remotion composition for ClipForge word-level captions. Preview and the downloaded file use the same component. FFmpeg still trims, reframes, and encodes. Remotion only draws captions on top.

## Goals

- Analysis and Studio preview captions with the Remotion composition instead of `CaptionOverlay`.
- Export plays the same composition over the FFmpeg clip, and that file is the download.
- If Remotion cannot run, export falls back to the current ASS burn-in and the render job still completes.
- Caption cues stay the existing JSON (`lines[].words[].start/end/text`). No new caption style.

## Non-goals

- Remotion cropping, follow-subject tracking, or replacing the FFmpeg encoder.
- New motion, fonts, or layouts beyond the current karaoke look.
- Cloud rendering. Media stays on the machine.
- A full Remotion render inside CI.

## Composition

`ClipCaptions` is a Remotion composition:

- Centered, uppercase, active word `#FFE14A`, same shadow treatment as `CaptionOverlay`.
- Input props: caption cue JSON, and for export the local clip path.
- A word is active when the composition time is within that word’s `start` and `end` (seconds on the clip timeline).
- No cues: video only, no caption layer.

## Preview

- `@remotion/player` mounts `ClipCaptions` in Analysis and Studio where `CaptionOverlay` is used today.
- The player seeks with the existing video clock. It does not start a second independent playback of the source file in this slice. The underlying `<video>` stays; the player is the caption layer synced to `currentTime`.
- If the player fails to load, fall back to `CaptionOverlay` for that view.

## Export

Two steps inside the existing render job:

1. FFmpeg trims, reframes (including follow-subject), and encodes **without** the ASS subtitles filter.
2. The backend runs `npx remotion render` in `frontend/` with a props JSON file under the data directory (clip path + cues). The rendered file replaces the download output.

Fallback: if the clip has no caption cues, or the Remotion command is missing, times out, or exits non-zero, re-run the current FFmpeg command **with** the ASS burn-in. Do not fail the job only because Remotion failed when an ASS file exists. If there is no ASS file either, keep the caption-free FFmpeg output and finish the job.

Record which path ran on the render job log line: `captions=remotion` or `captions=ass` or `captions=none`.

## Layout

- `frontend/remotion/ClipCaptions.tsx` — composition component.
- `frontend/remotion/index.ts` — Remotion entry that registers the composition.
- `frontend/remotion.config.ts` — Remotion config.
- `frontend/components/RemotionCaptionLayer.tsx` — client wrapper around `@remotion/player`, with `CaptionOverlay` fallback.
- Backend render code shells out to the Remotion CLI. It does not embed Node. The command’s working directory is `frontend/`. Props JSON is passed by file path, not on a long argv.

## Testing

- Vitest: at a given time, the active word is the one whose interval contains that time, and words outside it are not active. No browser download.
- Pytest: when the Remotion path is selected, the FFmpeg argv does not include the ASS subtitles filter. When falling back, it does.
- CI does not run `remotion render`.

## Failures

- Remotion CLI missing or non-zero exit: ASS fallback when an ASS file exists; otherwise caption-free FFmpeg output.
- Props path escapes the data directory: reject and fall back. Do not pass arbitrary paths to the CLI.
- Preview player error: show `CaptionOverlay`.

## Success criteria

- Analysis and Studio show karaoke captions from the Remotion layer, falling back to the overlay if the player throws.
- A render with cues attempts Remotion after a caption-free FFmpeg pass.
- A forced Remotion failure still produces a downloadable file via ASS burn-in when cues exist.
- Automated tests above pass without a Remotion browser render.

## Out of scope (later)

- Remotion owning crop, reframe, or audio.
- New caption themes.
- Rendering in CI or in the cloud.
