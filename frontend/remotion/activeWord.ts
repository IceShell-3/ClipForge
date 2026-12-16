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