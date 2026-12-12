import { describe, expect, it } from "vitest";

import { extensionOf, precheckClip } from "./precheck";

const LIMITS = { formats: ["mp4", "mov"], max_clip_seconds: 15, max_upload_mb: 300, max_clips_per_player: 50 };
const clip = (name: string, durationS: number | null = 3.8, size = 1_000_000) => ({ name, size, durationS });

describe("precheckClip", () => {
  it.each(["swing.mp4", "swing.MOV", "swing.Mp4", "my.swing.mov"])("accepts %s (case-insensitive)", (name) => {
    expect(precheckClip(clip(name), LIMITS)).toBeNull();
  });

  it.each(["clip.avi", "notes.txt", "swing", "swing.", "mp4", ".mov"])("refuses the format of %s", (name) => {
    expect(precheckClip(clip(name), LIMITS)).toEqual({ kind: "format" });
  });

  it("reads the extension from the file name", () => {
    expect(extensionOf("A.B.MOV")).toBe("mov");
    expect(extensionOf("noext")).toBe("");
  });

  it.each([
    [14.9, null],
    [15.0, null],
    [15.4, { kind: "too_long", seconds: 15.4 }],
    [22.4, { kind: "too_long", seconds: 22.4 }],
  ])("checks a %s s clip against 15 s", (seconds, expected) => {
    expect(precheckClip(clip("a.mp4", seconds), LIMITS)).toEqual(expected);
  });

  it.each([null, Number.NaN, Number.POSITIVE_INFINITY, 0])("passes an unknown length (%s)", (seconds) => {
    expect(precheckClip(clip("a.mov", seconds), LIMITS)).toBeNull();
  });

  it("refuses above max_upload_mb in decimal megabytes, not at the boundary", () => {
    expect(precheckClip(clip("a.mp4", 3, 300_000_000), LIMITS)).toBeNull();
    expect(precheckClip(clip("a.mp4", 3, 300_000_001), LIMITS)).toEqual({ kind: "too_large" });
  });

  it("checks in order: format, then length, then size", () => {
    expect(precheckClip(clip("a.avi", 40, 400_000_000), LIMITS)).toEqual({ kind: "format" });
    expect(precheckClip(clip("a.mp4", 40, 400_000_000), LIMITS)).toEqual({ kind: "too_long", seconds: 40 });
  });

  it("follows the config limits", () => {
    const strict = { ...LIMITS, formats: ["mp4"], max_clip_seconds: 5, max_upload_mb: 1 };
    expect(precheckClip(clip("a.mov"), strict)).toEqual({ kind: "format" });
    expect(precheckClip(clip("a.mp4", 5.5), strict)).toEqual({ kind: "too_long", seconds: 5.5 });
    expect(precheckClip(clip("a.mp4", 3, 1_000_001), strict)).toEqual({ kind: "too_large" });
  });
});
