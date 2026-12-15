import { describe, expect, it } from "vitest";
import { formatBytes, formatDuration, validateTrimRange } from "@/lib/utils";

describe("Utility validators & formatters", () => {
  it("formats bytes and durations accurately", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(1024 * 1024)).toBe("1.0 MB");
    expect(formatDuration(65.4)).toBe("01:05.4");
    expect(formatDuration(null)).toBe("--:--");
  });

  it("validates clip trim bounds safely", () => {
    expect(validateTrimRange(1, 5, 10)).toBeNull();
    expect(validateTrimRange(-1, 5, 10)).toMatch(/negative/i);
    expect(validateTrimRange(5, 5, 10)).toMatch(/greater than/i);
    expect(validateTrimRange(1, 20, 10)).toMatch(/exceeds/i);
  });
});