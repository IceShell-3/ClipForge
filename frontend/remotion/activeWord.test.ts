import { describe, expect, it } from "vitest";
import { activeCaptionWord, shiftCaptionCues } from "./activeWord";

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

describe("shiftCaptionCues", () => {
  it("moves source-absolute cue times onto the clip timeline", () => {
    const shifted = shiftCaptionCues(
      {
        generated: true,
        lines: [
          {
            start: 60,
            end: 61,
            words: [{ text: "hi", start: 60, end: 61 }],
          },
        ],
      },
      60
    );
    expect(shifted?.lines[0].start).toBe(0);
    expect(shifted?.lines[0].end).toBe(1);
    expect(shifted?.lines[0].words[0].start).toBe(0);
    expect(shifted?.lines[0].words[0].end).toBe(1);
  });
});

describe("activeCaptionWord", () => {
  it("highlights only the word that contains the time", () => {
    expect(activeCaptionWord(cues, 0.5)?.text).toBe("hello");
    expect(activeCaptionWord(cues, 1.2)?.text).toBe("world");
    expect(activeCaptionWord(cues, 2)).toBeNull();
  });

  it("returns null when cues were not generated", () => {
    expect(activeCaptionWord({ generated: false, lines: cues.lines }, 0.5)).toBeNull();
    expect(activeCaptionWord(null, 0.5)).toBeNull();
  });
});