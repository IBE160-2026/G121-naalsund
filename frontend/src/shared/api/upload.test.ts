import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, setUnauthorizedHandler } from "./client";
import { installFakeXhr, lastXhr } from "./testing/fakeXhr";
import { UploadNetworkError, uploadClip } from "./upload";

const clip = () => new File(["frames"], "swing.MOV", { type: "video/quicktime" });
const envelope = (code: string) => ({ error: { code, message: code } });

beforeEach(() => {
  installFakeXhr();
});

afterEach(() => {
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

describe("uploadClip", () => {
  it("POSTs the clip as multipart field `file` to /api/clips with the CSRF header", async () => {
    const file = clip();
    const sent = uploadClip(file);
    const xhr = lastXhr();
    expect(xhr.method).toBe("POST");
    expect(xhr.url).toBe("/api/clips");
    expect(xhr.headers["X-Requested-With"]).toBe("aicoach");
    expect(xhr.file).not.toBeNull();
    expect(xhr.file?.name).toBe("swing.MOV");
    xhr.respond(201, { analysis_id: "a1", clip_id: "c1" });
    await expect(sent).resolves.toEqual({ analysis_id: "a1", clip_id: "c1" });
  });

  it("reports the sent fraction while uploading", async () => {
    const onProgress = vi.fn();
    const sent = uploadClip(clip(), { onProgress });
    const xhr = lastXhr();
    xhr.progress(25, 100);
    xhr.progress(100, 100);
    expect(onProgress.mock.calls.map(([f]) => f)).toEqual([0.25, 1]);
    xhr.respond(201, { analysis_id: "a1", clip_id: "c1" });
    await sent;
  });

  it.each([
    [409, "library_full"],
    [415, "unsupported_format"],
    [422, "no_video_stream"],
    [422, "clip_too_long"],
    [413, "upload_too_large"],
  ])("turns a %i %s envelope into an ApiError", async (status, code) => {
    const sent = uploadClip(clip());
    lastXhr().respond(status, envelope(code));
    const error = await sent.catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status, code });
  });

  it("maps a bare (non-envelope) 413 from the proxy to upload_too_large", async () => {
    const sent = uploadClip(clip());
    lastXhr().respond(413, "");
    await expect(sent).rejects.toMatchObject({ status: 413, code: "upload_too_large" });
  });

  it("maps any other non-envelope answer to unknown_error", async () => {
    const sent = uploadClip(clip());
    lastXhr().respond(502, "<html>Bad gateway</html>");
    await expect(sent).rejects.toMatchObject({ status: 502, code: "unknown_error" });
  });

  it("rejects with UploadNetworkError on a network error or a timeout", async () => {
    const dropped = uploadClip(clip());
    lastXhr().fail();
    await expect(dropped).rejects.toBeInstanceOf(UploadNetworkError);
    const slow = uploadClip(clip());
    lastXhr().timeout();
    await expect(slow).rejects.toBeInstanceOf(UploadNetworkError);
  });

  it("runs the unauthorized handler on a signed-out 401, not on other errors", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    const signedOut = uploadClip(clip());
    lastXhr().respond(401, envelope("session_invalid"));
    await expect(signedOut).rejects.toMatchObject({ status: 401, code: "session_invalid" });
    expect(handler).toHaveBeenCalledTimes(1);
    const refused = uploadClip(clip());
    lastXhr().respond(415, envelope("unsupported_format"));
    await expect(refused).rejects.toBeInstanceOf(ApiError);
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("aborts through the signal", async () => {
    const controller = new AbortController();
    const sent = uploadClip(clip(), { signal: controller.signal });
    controller.abort();
    await expect(sent).rejects.toMatchObject({ name: "AbortError" });
    expect(lastXhr().aborted).toBe(true);
  });
});
