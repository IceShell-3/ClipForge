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