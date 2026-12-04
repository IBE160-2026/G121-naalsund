// The one XHR call in the app (AR-24): `POST /api/clips` with the clip as multipart field `file`.
// XHR, not fetch, so the page can show upload progress. Same origin, cookies, the CSRF header, and
// the same error mapping and signed-out handling as `apiRequest`.
import { ApiError, CSRF_HEADER, CSRF_VALUE, isEnvelope, isSignedOutError, runUnauthorizedHandler } from "./client";
import type { components } from "./schema";

type UploadOut = components["schemas"]["UploadOut"];

export const UPLOAD_PATH = "/api/clips";

/** The request never got an answer: the connection dropped, or it timed out. */
export class UploadNetworkError extends Error {
  constructor(message = "The upload could not reach the server.") {
    super(message);
    this.name = "UploadNetworkError";
  }
}

export type UploadOptions = {
  /** Called with the sent fraction (0–1) while the body uploads. */
  onProgress?: (fraction: number) => void;
  /** Aborting rejects with a DOMException named "AbortError". */
  signal?: AbortSignal;
};

function parse(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

function toUploadError(status: number, body: unknown): ApiError {
  if (isEnvelope(body)) return new ApiError(status, body.error.code, body.error.message);
  // Caddy's `request_body max_size` answers a bare 413 with no envelope.
  if (status === 413) return new ApiError(413, "upload_too_large", "The clip is too large.");
  return new ApiError(status, "unknown_error", `Upload failed with status ${status}.`);
}

/** Send one clip. Resolves with `{analysis_id, clip_id}` on `201`. */
export function uploadClip(file: File, { onProgress, signal }: UploadOptions = {}): Promise<UploadOut> {
  return new Promise<UploadOut>((resolve, reject) => {
    const abortError = () => new DOMException("The upload was aborted.", "AbortError");
    if (signal?.aborted) {
      reject(abortError());
      return;
    }
    const xhr = new XMLHttpRequest();
    const onAbort = () => xhr.abort();
    const settle = () => signal?.removeEventListener("abort", onAbort);

    xhr.open("POST", UPLOAD_PATH);
    xhr.setRequestHeader(CSRF_HEADER, CSRF_VALUE);
    xhr.setRequestHeader("Accept", "application/json");
    xhr.upload.onprogress = (event: ProgressEvent) => {
      if (event.lengthComputable && event.total > 0) onProgress?.(Math.min(event.loaded / event.total, 1));
    };
    xhr.onload = () => {
      settle();
      const body = parse(xhr.responseText);
      if (xhr.status >= 200 && xhr.status < 300) {
        const out = body as Partial<UploadOut> | undefined;
        if (out && typeof out.analysis_id === "string" && typeof out.clip_id === "string") {
          onProgress?.(1);
          resolve({ analysis_id: out.analysis_id, clip_id: out.clip_id });
        } else {
          reject(new ApiError(xhr.status, "unknown_error", `Response with status ${xhr.status} is not an upload answer.`));
        }
        return;
      }
      if (xhr.status === 0) {
        reject(new UploadNetworkError());
        return;
      }
      const error = toUploadError(xhr.status, body);
      if (isSignedOutError(error)) runUnauthorizedHandler();
      reject(error);
    };
    xhr.onerror = () => {
      settle();
      reject(new UploadNetworkError());
    };
    xhr.ontimeout = () => {
      settle();
      reject(new UploadNetworkError("The upload timed out."));
    };
    xhr.onabort = () => {
      settle();
      reject(abortError());
    };
    signal?.addEventListener("abort", onAbort, { once: true });

    const form = new FormData();
    form.append("file", file, file.name);
    xhr.send(form);
  });
}
