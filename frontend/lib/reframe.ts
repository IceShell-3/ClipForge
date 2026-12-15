export function subjectTrackStatusLine(
  reframeMode: string,
  reframeTrackStatus: string | undefined
): string | null {
  if (reframeMode !== "follow_subject") return null;
  switch (reframeTrackStatus) {
    case "queued":
    case "running":
      return "Tracking subject…";
    case "ready":
      return "Subject track ready.";
    case "failed":
      return "Subject track failed — using center crop.";
    default:
      return null;
  }
}