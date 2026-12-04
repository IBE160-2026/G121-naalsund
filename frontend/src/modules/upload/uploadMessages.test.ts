import { describe, expect, it } from "vitest";

import { refusalMessage } from "./uploadMessages";

const limits = { formats: ["mp4", "mov"], max_clip_seconds: 15, max_upload_mb: 300, max_clips_per_player: 50 };
const ctx = (browserSeconds: number | null = null) => ({ browserSeconds, limits });

describe("refusalMessage", () => {
  it("words the client pre-check refusals", () => {
    expect(refusalMessage({ kind: "format" }, ctx())).toEqual({ text: "I read mp4 or mov files.", action: null });
    expect(refusalMessage({ kind: "too_long", seconds: 22.4 }, ctx())).toEqual({
      text: "That clip is 22 s. I can read up to 15 s — trim it and send it again.",
      action: null,
    });
    expect(refusalMessage({ kind: "too_long", seconds: 22.5 }, ctx()).text).toMatch(/^That clip is 23 s\./);
    expect(refusalMessage({ kind: "too_large" }, ctx())).toEqual({
      text: "That file is over 300 MB. Trim it and send it again.",
      action: null,
    });
  });

  it.each([
    ["unsupported_format", "I read mp4 or mov files.", null],
    ["no_video_stream", "I couldn't find a video in that file. Send an mp4 or mov clip.", null],
    ["upload_too_large", "That file is over 300 MB. Trim it and send it again.", null],
    [
      "library_full",
      "Your swing library is full (50 clips). Delete a clip before sending a new one.",
      "library",
    ],
    ["internal_error", "Couldn't send that clip. Try again.", "retry"],
    ["unknown_error", "Couldn't send that clip. Try again.", "retry"],
  ] as const)("words the server code %s", (code, text, action) => {
    expect(refusalMessage({ kind: "server", code }, ctx(3.8))).toEqual({ text, action });
  });

  it("words clip_too_long with the browser length when known, without it when not", () => {
    expect(refusalMessage({ kind: "server", code: "clip_too_long" }, ctx(22.4)).text).toBe(
      "That clip is 22 s. I can read up to 15 s — trim it and send it again.",
    );
    // Rounded to the limit or below: the number would contradict the limit, so no number.
    expect(refusalMessage({ kind: "server", code: "clip_too_long" }, ctx(15.3)).text).toBe(
      "That clip is longer than 15 s. Trim it and send it again.",
    );
    expect(refusalMessage({ kind: "server", code: "clip_too_long" }, ctx(14.9)).text).toBe(
      "That clip is longer than 15 s. Trim it and send it again.",
    );
    expect(refusalMessage({ kind: "too_long", seconds: 15.4 }, ctx()).text).toBe(
      "That clip is longer than 15 s. Trim it and send it again.",
    );
    expect(refusalMessage({ kind: "server", code: "clip_too_long" }, ctx(null)).text).toBe(
      "That clip is longer than 15 s. Trim it and send it again.",
    );
  });

  it("words a network failure with Try again", () => {
    expect(refusalMessage({ kind: "network" }, ctx())).toEqual({
      text: "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.",
      action: "retry",
    });
  });

  it("builds the numbers from config", () => {
    const other = { formats: ["mp4"], max_clip_seconds: 9, max_upload_mb: 120, max_clips_per_player: 3 };
    expect(refusalMessage({ kind: "format" }, { browserSeconds: null, limits: other }).text).toBe("I read mp4 files.");
    expect(refusalMessage({ kind: "too_large" }, { browserSeconds: null, limits: other }).text).toContain("120 MB");
    expect(refusalMessage({ kind: "server", code: "library_full" }, { browserSeconds: null, limits: other }).text).toContain(
      "(3 clips)",
    );
  });
});
