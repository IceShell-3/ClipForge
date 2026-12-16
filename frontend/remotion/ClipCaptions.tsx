import {
  AbsoluteFill,
  OffthreadVideo,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type { CaptionCues } from "@/lib/types";
import { activeCaptionWord } from "./activeWord";

export type ClipCaptionProps = {
  cues: CaptionCues | null;
  clipSrc: string;
  durationSeconds: number;
  width: number;
  height: number;
};

const shadow = "0 0 4px #000, 0 2px 0 #000, 2px 0 0 #000, -2px 0 0 #000";

export const ClipCaptions: React.FC<ClipCaptionProps> = ({ cues, clipSrc }) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const fontSize = Math.round((height * 64) / 1920);
  const time = frame / fps;
  const videoSrc = clipSrc ? staticFile(clipSrc) : null;
  const active = activeCaptionWord(cues, time);
  const line = cues?.generated
    ? cues.lines.find((item) => time >= item.start && time <= item.end)
    : undefined;

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent" }}>
      {videoSrc ? <OffthreadVideo src={videoSrc} /> : null}
      {line ? (
        <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
          <p
            style={{
              maxWidth: "18ch",
              textAlign: "center",
              fontSize,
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