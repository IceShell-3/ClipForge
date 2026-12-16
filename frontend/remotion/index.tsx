import { Composition, registerRoot } from "remotion";
import { CAPTION_FPS } from "./activeWord";
import { ClipCaptions, type ClipCaptionProps } from "./ClipCaptions";

const defaultProps: ClipCaptionProps = {
  cues: null,
  clipSrc: "",
  durationSeconds: 1,
  width: 1080,
  height: 1920,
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
        width: props.width,
        height: props.height,
      })}
    />
  );
};

registerRoot(RemotionRoot);