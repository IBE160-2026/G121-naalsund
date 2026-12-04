// What the browser can read from a chosen clip before it is sent: its length and a first-frame
// thumbnail for the echo and the ready-to-send preview. Nothing here is uploaded, and it never
// throws: a clip the browser cannot decode (HEVC on some browsers) gives nulls and the server decides.

export type BrowserClipInfo = {
  /** Seconds; null when unknown. */
  durationS: number | null;
  /** A JPEG data URL of the first frame; null when it could not be drawn. */
  thumbnailUrl: string | null;
};

const TIMEOUT_MS = 4000;
const THUMB_PX = 160;
/** A hardware-decoded frame can read back all black just after `seeked`; retry this often, this long. */
const DARK_RETRY_MS = 100;
const DARK_RETRY_MAX_MS = 1500;

type Drawn = { url: string; dark: boolean };

/** True when every sampled pixel is black: the decoded frame has not reached the canvas yet. */
function isAllBlack(context: CanvasRenderingContext2D, width: number, height: number): boolean {
  try {
    const data = context.getImageData(0, 0, width, height).data;
    for (let i = 0; i < data.length; i += 4) {
      if (data[i] + data[i + 1] + data[i + 2] > 0) return false;
    }
    return true;
  } catch {
    return false;
  }
}

function drawFrame(video: HTMLVideoElement): Drawn | null {
  try {
    const { videoWidth: w, videoHeight: h } = video;
    if (!w || !h) return null;
    const scale = Math.min(1, THUMB_PX / Math.max(w, h));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(w * scale));
    canvas.height = Math.max(1, Math.round(h * scale));
    const context = canvas.getContext("2d");
    if (!context) return null;
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    const url = canvas.toDataURL("image/jpeg", 0.7);
    return url.startsWith("data:image/jpeg") ? { url, dark: isAllBlack(context, canvas.width, canvas.height) } : null;
  } catch {
    return null;
  }
}

export function readClipInfo(file: File): Promise<BrowserClipInfo> {
  return new Promise<BrowserClipInfo>((resolve) => {
    let objectUrl: string | null = null;
    let video: HTMLVideoElement | null = null;
    let durationS: number | null = null;
    let done = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const finish = (thumbnailUrl: string | null) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      if (video) {
        video.onloadedmetadata = null;
        video.onseeked = null;
        video.onerror = null;
        video.removeAttribute("src");
        try {
          video.load();
        } catch {
          // Ignore: the element is discarded anyway.
        }
      }
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      resolve({ durationS, thumbnailUrl });
    };

    try {
      objectUrl = URL.createObjectURL(file);
      video = document.createElement("video");
      video.preload = "metadata";
      video.muted = true;
      video.playsInline = true;
      timer = setTimeout(() => finish(null), TIMEOUT_MS);
      video.onerror = () => finish(null);
      video.onloadedmetadata = () => {
        const d = video!.duration;
        durationS = Number.isFinite(d) && d > 0 ? d : null;
        // Seek a hair past zero so the first frame is decoded and can be drawn.
        try {
          video!.currentTime = Math.min(0.05, durationS ?? 0.05);
        } catch {
          finish(null);
        }
      };
      video.onseeked = () => {
        const started = Date.now();
        const attempt = () => {
          if (done) return;
          const drawn = drawFrame(video!);
          if (drawn?.dark && Date.now() - started < DARK_RETRY_MAX_MS) {
            setTimeout(attempt, DARK_RETRY_MS);
            return;
          }
          finish(drawn?.url ?? null);
        };
        attempt();
      };
      video.src = objectUrl;
    } catch {
      finish(null);
    }
  });
}
