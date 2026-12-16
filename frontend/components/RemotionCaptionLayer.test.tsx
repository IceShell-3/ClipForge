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
    render(
      <RemotionCaptionLayer
        cues={cues}
        currentTime={0.2}
        durationSeconds={10}
        compositionWidth={1080}
        compositionHeight={1920}
      />
    );
    expect(screen.getByTestId("tiktok-caption")).toHaveTextContent(/hello/i);
  });
});