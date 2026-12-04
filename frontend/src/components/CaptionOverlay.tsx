import type { CaptionCues } from "@/lib/types";

interface CaptionOverlayProps {
  cues: CaptionCues | null | undefined;
  currentTime: number;
}

export function CaptionOverlay({ cues, currentTime }: CaptionOverlayProps) {
  const line = cues?.lines.find((item) => currentTime >= item.start && currentTime <= item.end);
  if (!line) return null;
  return (
    <div className="pointer-events-none absolute inset-0 flex items-center justify-center px-8">
      <p
        className="max-w-[18ch] text-center text-2xl font-black uppercase leading-tight tracking-wide text-white"
        style={{ textShadow: "0 0 4px #000, 0 2px 0 #000, 2px 0 0 #000, -2px 0 0 #000" }}
        data-testid="tiktok-caption"
      >
        {line.words.map((word) => {
          const active = currentTime >= word.start && currentTime < word.end;
          return (
            <span key={`${word.start}-${word.text}`} className={active ? "text-[#FFE14A]" : undefined}>
              {word.text}{" "}
            </span>
          );
        })}
      </p>
    </div>
  );
}
