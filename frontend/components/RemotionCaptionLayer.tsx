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

const PREVIEW_HEIGHT = 640;

export function RemotionCaptionLayer({
  cues,
  currentTime,
  durationSeconds,
  compositionWidth,
  compositionHeight,
}: {
  cues: CaptionCues | null | undefined;
  currentTime: number;
  durationSeconds: number;
  compositionWidth: number;
  compositionHeight: number;
}) {
  const playerRef = useRef<PlayerRef>(null);
  const safeCues = cues?.generated ? cues : null;
  const duration = Math.max(durationSeconds, 0.1);
  const previewWidth = Math.round((compositionWidth / compositionHeight) * PREVIEW_HEIGHT);
  const overlay = <CaptionOverlay cues={safeCues} currentTime={currentTime} />;

  useEffect(() => {
    const frame = Math.max(0, Math.min(Math.floor(currentTime * CAPTION_FPS), Math.floor(duration * CAPTION_FPS) - 1));
    playerRef.current?.seekTo(frame);
  }, [currentTime, duration]);

  return (
    <CaptionBoundary fallback={overlay}>
      <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
        <Player
          ref={playerRef}
          component={ClipCaptions}
          inputProps={{
            cues: safeCues,
            clipSrc: "",
            durationSeconds: duration,
            width: compositionWidth,
            height: compositionHeight,
          }}
          durationInFrames={Math.max(1, Math.ceil(duration * CAPTION_FPS))}
          fps={CAPTION_FPS}
          compositionWidth={compositionWidth}
          compositionHeight={compositionHeight}
          controls={false}
          autoPlay={false}
          clickToPlay={false}
          style={{ width: previewWidth, height: PREVIEW_HEIGHT }}
        />
      </div>
    </CaptionBoundary>
  );
}