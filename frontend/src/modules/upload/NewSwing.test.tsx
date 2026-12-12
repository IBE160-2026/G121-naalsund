import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Activity } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type ConfigOut, type MeOut, queryKeys } from "@/shared/api";
import { installFakeXhr, lastXhr, type FakeXhr } from "@/shared/api/testing/fakeXhr";
import { EvidencePanel, EvidenceProvider } from "@/shared/evidence";

import { NewSwing } from ".";
import type { BrowserClipInfo } from "./clipInfo";

const replace = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push: vi.fn() }),
  usePathname: () => "/swing/new",
}));

const readClipInfo = vi.fn<(file: File) => Promise<BrowserClipInfo>>();
vi.mock("./clipInfo", () => ({ readClipInfo: (file: File) => readClipInfo(file) }));

const ANALYSIS = "3f2b8c1e-5d4a-4c7b-9e8f-0a1b2c3d4e5f";
const THUMB = "data:image/jpeg;base64,AAAA";

const CONFIG: ConfigOut = {
  mock_mode: true,
  chat_enabled: true,
  history_enabled: false,
  consent: { version: "v", text: "t" },
  guide_steps: ["view", "position", "distance", "frame-rate", "framing", "one-swing-light"],
  upload: { formats: ["mp4", "mov"], max_clip_seconds: 15, max_upload_mb: 300, max_clips_per_player: 50 },
};
let me: MeOut;
let Xhr: typeof FakeXhr;
let fetchMock: ReturnType<typeof vi.fn>;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function stubMatchMedia(desktop: boolean) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      matches: desktop,
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  );
}

beforeEach(() => {
  replace.mockReset();
  readClipInfo.mockReset();
  readClipInfo.mockResolvedValue({ durationS: 3.8, thumbnailUrl: THUMB });
  me = { email: "p@example.com", clips_count: 0, analyses_count: 0 };
  fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/config") return json(CONFIG);
    if (url === "/api/me") return json(me);
    throw new Error(`unexpected ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  Xhr = installFakeXhr();
  stubMatchMedia(true);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

let client: QueryClient;
async function renderPage() {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const view = render(
    <QueryClientProvider client={client}>
      <NewSwing />
    </QueryClientProvider>,
  );
  await screen.findByText("Drop your swing clip here");
  return view;
}

const input = () => document.querySelector<HTMLInputElement>("input[type='file']")!;
function fileOf(name: string, size = 5_000_000): File {
  const file = new File([new Uint8Array(8)], name, { type: "video/quicktime" });
  Object.defineProperty(file, "size", { value: size });
  return file;
}

async function choose(file: File) {
  await act(async () => {
    fireEvent.change(input(), { target: { files: [file] } });
  });
}

const dropZone = () => document.querySelector("[data-slot='drop-zone']")!;
const chooseButton = () => screen.getByRole("button", { name: "choose a file" }) as HTMLButtonElement;

describe("NewSwing", () => {
  it("shows dashed placeholders, never a spinner, while config and me load", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise<Response>(() => {})),
    );
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={qc}>
        <NewSwing />
      </QueryClientProvider>,
    );
    expect(container.querySelector("[data-slot='new-swing-placeholders']")).not.toBeNull();
    expect(container.querySelectorAll("[data-slot='placeholder']").length).toBeGreaterThan(1);
    expect(screen.getByRole("heading", { level: 1, name: "New swing" })).toBeTruthy();
  });

  it("shows Couldn't load this when config fails", async () => {
    fetchMock.mockImplementation(async (url: string) =>
      url === "/api/config" ? json({ error: { code: "internal_error", message: "x" } }, 500) : json(me),
    );
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <NewSwing />
      </QueryClientProvider>,
    );
    expect(await screen.findByText("Couldn't load this. Try again.")).toBeTruthy();
  });

  it("renders the coach request, six checklist rules, the guide link, the drop zone copy and the composer line", async () => {
    const { container } = await renderPage();
    expect(screen.getByText("Ready when you are. Send me one swing, filmed down the line, from behind.")).toBeTruthy();
    const rules = within(screen.getByRole("list", { name: "Before you film" })).getAllByRole("listitem");
    expect(rules.map((li) => li.textContent?.replace(/^\d/, ""))).toEqual([
      "Down the line only",
      "Phone at hand height, level",
      "2.4–3.7 m away, stable",
      "120 fps recommended",
      "Whole body + club in frame",
      "One swing per clip, in good light",
    ]);
    expect(screen.getByRole("link", { name: "Open the full filming guide" }).getAttribute("href")).toBe("/guide");
    expect(dropZone().textContent).toContain("or choose a file · mp4 or mov · max 15 s");
    expect(screen.getByText("Goes into your swing library")).toBeTruthy();
    expect(screen.getByText("Stored on the AIcoach server until you delete it. Only you can see it.")).toBeTruthy();
    expect(screen.getByText("You can ask the coach once the result is ready.")).toBeTruthy();
    expect(container.querySelector("[role='switch'], input[type='checkbox']")).toBeNull();
    expect(container.textContent).not.toMatch(/\bsaved?\b/i);
    expect(input().getAttribute("accept")).toBe("video/mp4,.mp4,video/quicktime,.mov");
    expect(dropZone().querySelector("rect")?.getAttribute("stroke-dasharray")).toBe("7 6");
  });

  it("registers the pre-upload Evidence: the panel's 0-pins line, the diagram, the placeholders and the header chip", async () => {
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={client}>
        <EvidenceProvider>
          <NewSwing />
          <EvidencePanel />
        </EvidenceProvider>
      </QueryClientProvider>,
    );
    await screen.findByText("Drop your swing clip here");
    const aside = container.querySelector("aside[data-slot='evidence']") as HTMLElement;
    expect(within(aside).getByText("0 pins · Nothing measured yet.")).toBeTruthy();
    expect(within(aside).getByRole("heading", { name: "Where to put the phone" })).toBeTruthy();
    expect(
      Array.from(aside.querySelectorAll("[data-slot='evidence-placeholder']")).map((b) => b.textContent),
    ).toEqual(["Address frame", "Impact frame", "Measurement"]);
    const chip = container.querySelector("[data-slot='page-header-action'] [data-slot='evidence-chip']")!;
    expect(chip.textContent).toBe("Evidence · 0");
    expect(chip.getAttribute("class")?.split(/\s+/)).toEqual(
      expect.arrayContaining(["hidden", "md:max-[1344px]:inline-flex"]),
    );
  });

  it("builds the drop line from config, not from literals", async () => {
    CONFIG.upload = { formats: ["mp4"], max_clip_seconds: 9, max_upload_mb: 120, max_clips_per_player: 3 };
    try {
      await renderPage();
      expect(dropZone().textContent).toContain("or choose a file · mp4 · max 9 s");
    } finally {
      CONFIG.upload = { formats: ["mp4", "mov"], max_clip_seconds: 15, max_upload_mb: 300, max_clips_per_player: 50 };
    }
  });

  it("desktop: a valid clip uploads at once, echoes it with progress, disables the drop zone, then moves to the thread", async () => {
    await renderPage();
    const invalidate = vi.spyOn(client, "invalidateQueries");
    await choose(fileOf("swing.MOV"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    const xhr = lastXhr();
    expect(xhr.url).toBe("/api/clips");
    expect(xhr.headers["X-Requested-With"]).toBe("aicoach");
    expect(xhr.file?.name).toBe("swing.MOV");

    expect(screen.getByText("swing.MOV")).toBeTruthy();
    expect(screen.getByText("3.8 s")).toBeTruthy();
    expect(document.querySelector("[data-slot='clip-echo-thumbnail'] img")?.getAttribute("src")).toBe(THUMB);
    expect(dropZone().getAttribute("data-disabled")).toBe("true");
    expect(chooseButton().getAttribute("aria-disabled")).toBe("true");
    expect(input().disabled).toBe(true);

    act(() => xhr.progress(50, 100));
    expect(screen.getByRole("progressbar").getAttribute("aria-valuenow")).toBe("50");
    expect(document.querySelector("[data-slot='player-message']")?.textContent).not.toMatch(/fps/i);

    // A second drop while sending is ignored.
    fireEvent.drop(dropZone(), { dataTransfer: { files: [fileOf("other.mp4")] } });
    expect(Xhr.instances).toHaveLength(1);

    await act(async () => xhr.respond(201, { analysis_id: ANALYSIS, clip_id: "c1" }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith(`/swing/${ANALYSIS}`));
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.me });
    expect(invalidate.mock.invocationCallOrder[0]).toBeLessThan(replace.mock.invocationCallOrder[0]);
  });

  it("desktop: a dropped clip sends at once", async () => {
    await renderPage();
    await act(async () => {
      fireEvent.drop(dropZone(), { dataTransfer: { files: [fileOf("drop.mp4")] } });
    });
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    expect(lastXhr().file?.name).toBe("drop.mp4");
  });

  it.each(["clip.avi", "notes.txt"])("refuses %s without uploading; the next choice clears it", async (name) => {
    await renderPage();
    await choose(fileOf(name));
    expect(await screen.findByText("I read mp4 or mov files.")).toBeTruthy();
    expect(Xhr.instances).toHaveLength(0);
    expect(readClipInfo).not.toHaveBeenCalled();
    readClipInfo.mockReturnValue(new Promise(() => {}));
    await choose(fileOf("swing.mp4"));
    expect(screen.queryByText("I read mp4 or mov files.")).toBeNull();
  });

  it("refuses a clip the browser reads as too long, without uploading", async () => {
    readClipInfo.mockResolvedValue({ durationS: 22.4, thumbnailUrl: null });
    await renderPage();
    await choose(fileOf("long.mp4"));
    expect(
      await screen.findByText("That clip is 22 s. I can read up to 15 s — trim it and send it again."),
    ).toBeTruthy();
    expect(Xhr.instances).toHaveLength(0);
  });

  it("refuses a clip over the size limit, without uploading", async () => {
    await renderPage();
    await choose(fileOf("big.mp4", 300_000_001));
    expect(await screen.findByText("That file is over 300 MB. Trim it and send it again.")).toBeTruthy();
    expect(Xhr.instances).toHaveLength(0);
  });

  it("uploads a clip whose length the browser cannot read, and the echo leaves the length out", async () => {
    readClipInfo.mockResolvedValue({ durationS: null, thumbnailUrl: null });
    await renderPage();
    await choose(fileOf("hevc.mov"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    expect(document.querySelector("[data-slot='clip-echo-length']")).toBeNull();
    expect(document.querySelector("[data-slot='clip-echo-thumbnail']")).not.toBeNull();
    expect(document.querySelector("[data-slot='clip-echo-thumbnail'] img")).toBeNull();
  });

  it.each([
    [415, "unsupported_format", "I read mp4 or mov files."],
    [422, "no_video_stream", "I couldn't find a video in that file. Send an mp4 or mov clip."],
    [422, "clip_too_long", "That clip is longer than 15 s. Trim it and send it again."],
    [413, "upload_too_large", "That file is over 300 MB. Trim it and send it again."],
    [500, "internal_error", "Couldn't send that clip. Try again."],
  ])("shows the inline line for a %i %s and makes the drop zone usable again", async (status, code, text) => {
    await renderPage();
    await choose(fileOf("swing.mp4"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    await act(async () => lastXhr().respond(status, { error: { code, message: code } }));
    expect(await screen.findByText(text)).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain(text);
    expect(dropZone().getAttribute("data-disabled")).toBeNull();
    expect(chooseButton().getAttribute("aria-disabled")).toBeNull();
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(replace).not.toHaveBeenCalled();
  });

  it("maps a bare 413 from the proxy to the too-large line", async () => {
    await renderPage();
    await choose(fileOf("swing.mp4"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    await act(async () => lastXhr().respond(413, "<html>413</html>"));
    expect(await screen.findByText("That file is over 300 MB. Trim it and send it again.")).toBeTruthy();
  });

  it("server clip_too_long with an unknown browser length says 'longer than 15 s'", async () => {
    readClipInfo.mockResolvedValue({ durationS: null, thumbnailUrl: null });
    await renderPage();
    await choose(fileOf("hevc.mov"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    await act(async () => lastXhr().respond(422, { error: { code: "clip_too_long", message: "x" } }));
    expect(await screen.findByText("That clip is longer than 15 s. Trim it and send it again.")).toBeTruthy();
  });

  it("a network drop shows the network line, and Try again re-sends the same file", async () => {
    await renderPage();
    const file = fileOf("swing.mp4");
    await choose(file);
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    await act(async () => lastXhr().fail());
    expect(
      await screen.findByText("Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop."),
    ).toBeTruthy();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Try again" })));
    expect(Xhr.instances).toHaveLength(2);
    expect(lastXhr().file?.name).toBe(file.name);
    expect(lastXhr().file?.size).toBe(Xhr.instances[0].file?.size);
    expect(readClipInfo).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("a non-envelope 502 during upload (backend down behind the proxy) shows the network line", async () => {
    await renderPage();
    await choose(fileOf("swing.mp4"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    await act(async () => lastXhr().respond(502, "<html>Bad gateway</html>"));
    expect(
      await screen.findByText("Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop."),
    ).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
  });

  it("a signed-out 401 leaves no inline message and no Try again (the sign-in redirect takes over)", async () => {
    await renderPage();
    await choose(fileOf("swing.mp4"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    await act(async () => lastXhr().respond(401, { error: { code: "session_invalid", message: "x" } }));
    await waitFor(() => expect(screen.queryByRole("progressbar")).toBeNull());
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
    expect(replace).not.toHaveBeenCalled();
  });

  it("a failed background refetch of me keeps the view (and a running upload) on screen", async () => {
    await renderPage();
    await choose(fileOf("swing.mp4"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    fetchMock.mockImplementation(async (url: string) =>
      url === "/api/me" ? json({ error: { code: "internal_error", message: "x" } }, 500) : json(CONFIG),
    );
    await act(async () => {
      await client.refetchQueries({ queryKey: queryKeys.me });
    });
    expect(client.getQueryState(queryKeys.me)?.status).toBe("error");
    expect(screen.queryByText("Couldn't load this. Try again.")).toBeNull();
    expect(screen.getByRole("progressbar")).toBeTruthy();
    expect(dropZone()).toBeTruthy();
  });

  it("leaving the page mid-upload aborts the upload and never moves to the thread", async () => {
    const { unmount } = await renderPage();
    await choose(fileOf("swing.mp4"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    unmount();
    expect(lastXhr().aborted).toBe(true);
    expect(replace).not.toHaveBeenCalled();
  });

  it("leaving the page while the clip is still being read never starts an upload", async () => {
    let resolveInfo: (info: BrowserClipInfo) => void = () => {};
    readClipInfo.mockReturnValue(new Promise<BrowserClipInfo>((resolve) => (resolveInfo = resolve)));
    const { unmount } = await renderPage();
    await choose(fileOf("swing.mp4"));
    expect(readClipInfo).toHaveBeenCalledTimes(1);
    unmount();
    await act(async () => resolveInfo({ durationS: 3.8, thumbnailUrl: THUMB }));
    expect(Xhr.instances).toHaveLength(0);
    expect(replace).not.toHaveBeenCalled();
  });

  it("a 409 library_full disables the drop zone and links to the library", async () => {
    await renderPage();
    await choose(fileOf("swing.mp4"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    await act(async () => lastXhr().respond(409, { error: { code: "library_full", message: "x" } }));
    expect(
      await screen.findByText("Your swing library is full (50 clips). Delete a clip before sending a new one."),
    ).toBeTruthy();
    expect(dropZone().getAttribute("data-full")).toBe("true");
    expect(chooseButton().getAttribute("aria-disabled")).toBe("true");
  });

  it("library full from /api/me: drop zone disabled in paper-2 with ink-2 text, the message and the library link", async () => {
    me = { ...me, clips_count: 50 };
    await renderPage();
    expect(dropZone().getAttribute("data-full")).toBe("true");
    expect(dropZone().className).toContain("bg-paper-2");
    expect(dropZone().className).toContain("text-ink-2");
    expect(chooseButton().getAttribute("aria-disabled")).toBe("true");
    expect(input().disabled).toBe(true);
    expect(
      screen.getByText("Your swing library is full (50 clips). Delete a clip before sending a new one."),
    ).toBeTruthy();
    expect(screen.getByRole("link", { name: "Go to your swing library" }).getAttribute("href")).toBe("/library");
    fireEvent.drop(dropZone(), { dataTransfer: { files: [fileOf("swing.mp4")] } });
    expect(readClipInfo).not.toHaveBeenCalled();
    expect(Xhr.instances).toHaveLength(0);
  });

  it("phone: a valid clip goes to the ready-to-send preview; Send uploads; Choose a different clip opens the picker", async () => {
    stubMatchMedia(false);
    await renderPage();
    await choose(fileOf("7-iron_dtl.mov"));
    expect(await screen.findByText("3.8 s of 15 s")).toBeTruthy();
    expect(screen.getByText("Looks right. Send it when you're ready.")).toBeTruthy();
    expect(screen.getByText("7-iron_dtl.mov")).toBeTruthy();
    expect(Xhr.instances).toHaveLength(0);

    const click = vi.spyOn(HTMLInputElement.prototype, "click").mockImplementation(() => {});
    fireEvent.click(screen.getByRole("button", { name: "Choose a different clip" }));
    expect(click).toHaveBeenCalledTimes(1);

    const send = screen.getByRole("button", { name: "Send to the coach" });
    expect(send.className).toContain("h-14");
    await act(async () => fireEvent.click(send));
    expect(Xhr.instances).toHaveLength(1);
    expect(lastXhr().file?.name).toBe("7-iron_dtl.mov");
    await act(async () => lastXhr().respond(201, { analysis_id: ANALYSIS, clip_id: "c1" }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith(`/swing/${ANALYSIS}`));
  });
});

// With `cacheComponents`, Next keeps a visited page in React `<Activity>` and hides it instead of
// unmounting it. Every visit to `/swing/new` must still start like a fresh load (CR 2026-12-12).
describe("NewSwing kept in <Activity> across navigations", () => {
  function Page({ visible }: { visible: boolean }) {
    return (
      <QueryClientProvider client={client}>
        <Activity mode={visible ? "visible" : "hidden"}>
          <NewSwing />
        </Activity>
      </QueryClientProvider>
    );
  }

  async function renderInActivity() {
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const view = render(<Page visible />);
    await screen.findByText("Drop your swing clip here");
    const hide = () => act(() => view.rerender(<Page visible={false} />));
    const show = () => act(() => view.rerender(<Page visible />));
    return { hide, show };
  }

  function expectFreshDropZone() {
    expect(dropZone().getAttribute("data-disabled")).toBeNull();
    expect(dropZone().getAttribute("data-full")).toBeNull();
    expect(chooseButton().getAttribute("aria-disabled")).toBeNull();
    expect(input().disabled).toBe(false);
    expect(document.querySelector("[data-slot='player-message']")).toBeNull();
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(document.querySelector("[data-slot='upload-message']")).toBeNull();
  }

  it("after a finished upload, coming back shows an enabled drop zone with no echo, and a second clip uploads", async () => {
    const { hide, show } = await renderInActivity();
    await choose(fileOf("swing.MOV"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    await act(async () => lastXhr().respond(201, { analysis_id: ANALYSIS, clip_id: "c1" }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith(`/swing/${ANALYSIS}`));
    expect(dropZone().getAttribute("data-disabled")).toBe("true");

    hide();
    show();
    expectFreshDropZone();
    expect(screen.queryByText("swing.MOV")).toBeNull();

    await choose(fileOf("second.mp4"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(2));
    expect(lastXhr().file?.name).toBe("second.mp4");
    expect(screen.getByText("second.mp4")).toBeTruthy();
  });

  it("hidden mid-upload: the upload is aborted, never moves to the thread, and the page is idle on return", async () => {
    const { hide, show } = await renderInActivity();
    await choose(fileOf("swing.mp4"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    hide();
    expect(lastXhr().aborted).toBe(true);
    show();
    expectFreshDropZone();
    expect(replace).not.toHaveBeenCalled();
  });

  it("hidden as the 201 comes in: no move to the thread, the library count is refreshed, and the page is fresh on return", async () => {
    const { hide, show } = await renderInActivity();
    const invalidate = vi.spyOn(client, "invalidateQueries");
    await choose(fileOf("swing.MOV"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    // A synchronous act commits the hide before the upload's promise continuation (a microtask) runs.
    act(() => {
      lastXhr().respond(201, { analysis_id: ANALYSIS, clip_id: "c1" });
      hide();
    });
    await act(async () => {});
    expect(replace).not.toHaveBeenCalled();
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.me });
    show();
    expectFreshDropZone();
    expect(screen.queryByText("swing.MOV")).toBeNull();
  });

  it("a 409 library_full refreshes /api/me, so the drop zone is still full after leaving and coming back", async () => {
    const { hide, show } = await renderInActivity();
    const invalidate = vi.spyOn(client, "invalidateQueries");
    await choose(fileOf("swing.mp4"));
    await waitFor(() => expect(Xhr.instances).toHaveLength(1));
    me = { ...me, clips_count: 50 };
    await act(async () => lastXhr().respond(409, { error: { code: "library_full", message: "x" } }));
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.me });
    await waitFor(() => expect(client.getQueryData<MeOut>(queryKeys.me)?.clips_count).toBe(50));
    hide();
    show();
    expect(dropZone().getAttribute("data-full")).toBe("true");
    expect(chooseButton().getAttribute("aria-disabled")).toBe("true");
  });

  it("hidden while the clip is read: no upload starts, even if the read finishes after the return", async () => {
    let resolveInfo: (info: BrowserClipInfo) => void = () => {};
    readClipInfo.mockReturnValueOnce(new Promise<BrowserClipInfo>((resolve) => (resolveInfo = resolve)));
    const { hide, show } = await renderInActivity();
    await choose(fileOf("swing.mp4"));
    expect(dropZone().getAttribute("data-disabled")).toBe("true");
    hide();
    show();
    expectFreshDropZone();
    await act(async () => resolveInfo({ durationS: 3.8, thumbnailUrl: THUMB }));
    expect(Xhr.instances).toHaveLength(0);
    expectFreshDropZone();
  });

  it("an inline refusal is gone after leaving and coming back", async () => {
    const { hide, show } = await renderInActivity();
    await choose(fileOf("clip.avi"));
    expect(await screen.findByText("I read mp4 or mov files.")).toBeTruthy();
    hide();
    show();
    expect(screen.queryByText("I read mp4 or mov files.")).toBeNull();
    expectFreshDropZone();
  });

  it("phone: the ready-to-send preview is gone after leaving and coming back", async () => {
    stubMatchMedia(false);
    const { hide, show } = await renderInActivity();
    await choose(fileOf("7-iron_dtl.mov"));
    expect(await screen.findByRole("button", { name: "Send to the coach" })).toBeTruthy();
    hide();
    show();
    expect(screen.queryByRole("button", { name: "Send to the coach" })).toBeNull();
    expect(screen.queryByText("7-iron_dtl.mov")).toBeNull();
    expectFreshDropZone();
  });

  it("a full library stays disabled with the full message after the reset", async () => {
    me = { ...me, clips_count: 50 };
    const { hide, show } = await renderInActivity();
    hide();
    show();
    expect(dropZone().getAttribute("data-full")).toBe("true");
    expect(chooseButton().getAttribute("aria-disabled")).toBe("true");
    expect(
      screen.getByText("Your swing library is full (50 clips). Delete a clip before sending a new one."),
    ).toBeTruthy();
  });
});
