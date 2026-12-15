import { describe, expect, it } from "vitest";
import { subjectTrackStatusLine } from "@/lib/reframe";

describe("subjectTrackStatusLine", () => {
  it("returns null when mode is not follow_subject", () => {
    expect(subjectTrackStatusLine("center_crop", "running")).toBeNull();
  });

  it("shows tracking copy for queued and running", () => {
    expect(subjectTrackStatusLine("follow_subject", "queued")).toBe("Tracking subject…");
    expect(subjectTrackStatusLine("follow_subject", "running")).toBe("Tracking subject…");
  });

  it("shows ready and failed copy", () => {
    expect(subjectTrackStatusLine("follow_subject", "ready")).toBe("Subject track ready.");
    expect(subjectTrackStatusLine("follow_subject", "failed")).toBe(
      "Subject track failed — using center crop."
    );
  });
});