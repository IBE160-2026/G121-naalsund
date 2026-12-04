import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { readClipInfo } from "./clipInfo";

/** The parts of a <video> that `readClipInfo` touches; the test fires its events by hand. */
class FakeVideo {
  preload = "";
  muted = false;
  playsInline = false;
  src = "";
  duration = Number.NaN;
  videoWidth = 0;
  videoHeight = 0;
  currentTime = 0;
  onloadedmetadata: (() => void) | null = null;
  onseeked: (() => void) | null = null;
  onerror: (() => void) | null = null;
  removeAttribute(name: string) {
    if (name === "src") this.src = "";
  }
  load() {}
}

/** A canvas whose pixels are all black (`dark`) or not, with a JPEG data URL. */
function fakeCanvas(dark: () => boolean) {
  return {
    width: 0,
    height: 0,
    getContext: () => ({
      drawImage: vi.fn(),
      getImageData: (_x: number, _y: number, w: number, h: number) => ({
        data: new Uint8ClampedArray(w * h * 4).fill(dark() ? 0 : 120),
      }),
    }),
    toDataURL: () => "data:image/jpeg;base64,AAAA",
  };
}

let video: FakeVideo;
let dark: boolean;
const createObjectURL = vi.fn(() => "blob:clip");
const revokeObjectURL = vi.fn();
const file = () => new File([new Uint8Array(8)], "swing.mov", { type: "video/quicktime" });

beforeEach(() => {
  vi.useFakeTimers();
  dark = false;
  createObjectURL.mockClear();
  revokeObjectURL.mockClear();
  vi.stubGlobal("URL", Object.assign(Object.create(URL), { createObjectURL, revokeObjectURL }));
  const create = document.createElement.bind(document);
  vi.spyOn(document, "createElement").mockImplementation(((tag: string) => {
    if (tag === "video") return (video = new FakeVideo()) as unknown as HTMLElement;
    if (tag === "canvas") return fakeCanvas(() => dark) as unknown as HTMLElement;
    return create(tag);
  }) as typeof document.createElement);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function metadata(duration: number, width = 1920, height = 1080) {
  video.duration = duration;
  video.videoWidth = width;
  video.videoHeight = height;
  video.onloadedmetadata?.();
}

describe("readClipInfo", () => {
  it("reads the length and a first-frame JPEG, and revokes the object URL", async () => {
    const info = readClipInfo(file());
    expect(video.src).toBe("blob:clip");
    metadata(3.8);
    expect(video.currentTime).toBeGreaterThan(0);
    video.onseeked?.();
    await expect(info).resolves.toEqual({ durationS: 3.8, thumbnailUrl: "data:image/jpeg;base64,AAAA" });
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:clip");
  });

  it("gives nulls when the video cannot be decoded", async () => {
    const info = readClipInfo(file());
    video.onerror?.();
    await expect(info).resolves.toEqual({ durationS: null, thumbnailUrl: null });
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:clip");
  });

  it("resolves with nulls when no metadata arrives within 4 s", async () => {
    const info = readClipInfo(file());
    await vi.advanceTimersByTimeAsync(3999);
    let settled = false;
    void info.then(() => (settled = true));
    await Promise.resolve();
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    await expect(info).resolves.toEqual({ durationS: null, thumbnailUrl: null });
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:clip");
  });

  it.each([Number.POSITIVE_INFINITY, 0, Number.NaN])("reads a %s duration as unknown", async (duration) => {
    const info = readClipInfo(file());
    metadata(duration);
    video.onseeked?.();
    await expect(info).resolves.toEqual({ durationS: null, thumbnailUrl: "data:image/jpeg;base64,AAAA" });
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:clip");
  });

  it("keeps the length when the frame never seeks before the timeout", async () => {
    const info = readClipInfo(file());
    metadata(5);
    await vi.advanceTimersByTimeAsync(4000);
    await expect(info).resolves.toEqual({ durationS: 5, thumbnailUrl: null });
    expect(revokeObjectURL).toHaveBeenCalledTimes(1);
  });

  it("retries an all-black frame until the decoded frame reaches the canvas", async () => {
    dark = true;
    const info = readClipInfo(file());
    metadata(1.7, 2160, 3840);
    video.onseeked?.();
    await vi.advanceTimersByTimeAsync(100);
    dark = false;
    await vi.advanceTimersByTimeAsync(100);
    await expect(info).resolves.toEqual({ durationS: 1.7, thumbnailUrl: "data:image/jpeg;base64,AAAA" });
  });

  it("never rejects, even when the object URL cannot be created", async () => {
    createObjectURL.mockImplementationOnce(() => {
      throw new Error("no blob URLs");
    });
    await expect(readClipInfo(file())).resolves.toEqual({ durationS: null, thumbnailUrl: null });
  });
});
