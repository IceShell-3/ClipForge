import type { CaptionCues, CaptionWord } from "@/lib/types";

export const CAPTION_FPS = 30;

export function shiftCaptionCues(
  cues: CaptionCues | null | undefined,
  clipStart: number
): CaptionCues | null {
  if (!cues?.generated) return cues ?? null;
  const offset = clipStart;
  return {
    generated: true,
    lines: cues.lines.map((line) => ({
      start: line.start - offset,
      end: line.end - offset,
      words: line.words.map((word) => ({
        ...word,
        start: word.start - offset,
        end: word.end - offset,
      })),
    })),
  };
}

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