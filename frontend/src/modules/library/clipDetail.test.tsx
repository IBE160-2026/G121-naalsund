import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type LibraryRow, queryKeys, setUnauthorizedHandler } from "@/shared/api";

import { ClipDetail } from ".";
import { CLIP_POLL_MS, clipPollInterval } from "./useClip";

const notFound = vi.fn();
vi.mock("next/navigation", () => ({
  notFound: () => notFound(),
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  usePathname: () => "/library/c-1",
}));

const CLIP = "3f2b8c1e-5d4a-4c7b-9e8f-0a1b2c3d4e5f";
const CLIP_URL = `/api/clips/${CLIP}`;
const DATE = "11 Nov 2026";

function row(overrides: Partial<LibraryRow> = {}): LibraryRow {
  return {
    row_id: CLIP,
    clip_id: CLIP,
    analysis_id: "a-1",
    created_at: "2026-11-11T12:00:00Z",
    state: "result",
    main_finding_label: "Early extension",
    band: "high",
    playback_state: "ready",
    thumbnail_url: `/api/clips/${CLIP}/thumb`,
    ...overrides,
  };
}

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

let reply: () => Response | Promise<Response>;
let fetchMock: ReturnType<typeof vi.fn>;
const clipCalls = () => fetchMock.mock.calls.filter(([url]) => url === CLIP_URL).length;

beforeEach(() => {
  setUnauthorizedHandler(vi.fn());
  notFound.mockReset();
  reply = () => json(row());
  fetchMock = vi.fn(async (url: string) => {
    if (url !== CLIP_URL) throw new Error(`unexpected ${url}`);
    return reply();
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  setUnauthorizedHandler(null);
});

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return {
    client,
    ...render(
      <QueryClientProvider client={client}>
        <ClipDetail clipId={CLIP} />
      </QueryClientProvider>,
    ),
  };
}

const video = (container: HTMLElement) => container.querySelector("video");
const openAnalysis = () => screen.queryByRole("link", { name: "Open analysis" });

describe("ClipDetail", () => {
  it("ready: the header, the native video and 'Open analysis'", async () => {
    const { container } = renderPage();
    expect(await screen.findByRole("heading", { level: 1, name: DATE })).toBeTruthy();
    expect(screen.getByText("Early extension · high")).toBeTruthy();
    const v = video(container)!;
    expect(v.getAttribute("src")).toBe(`/api/clips/${CLIP}/video`);
    expect(v.getAttribute("poster")).toBe(`/api/clips/${CLIP}/thumb`);
    expect(v.hasAttribute("controls")).toBe(true);
    expect(v.hasAttribute("playsinline")).toBe(true);
    expect(v.getAttribute("preload")).toBe("metadata");
    // Exactly these attributes: the clip never starts by itself.
    expect(v.getAttributeNames().sort()).toEqual(["class", "controls", "playsinline", "poster", "preload", "src"]);
    const frame = container.querySelector("[data-slot='clip-frame']")!;
    expect(frame.className).toContain("rounded-md");
    expect(frame.className).toContain("overflow-hidden");
    expect(frame.className).toContain("bg-keyframe-ground");
    const link = openAnalysis()!;
    expect(link.getAttribute("href")).toBe("/swing/a-1");
    expect(link.className).toContain("bg-clay");
  });

  it("no poster without a thumbnail; a label without a band", async () => {
    reply = () => json(row({ thumbnail_url: null, main_finding_label: "No verified fault found", band: null }));
    const { container } = renderPage();
    expect(await screen.findByText("No verified fault found")).toBeTruthy();
    expect(video(container)!.hasAttribute("poster")).toBe(false);
  });

  it.each([
    ["analysing", "Analysing…"],
    ["rejection", "Cannot analyse"],
    ["failed", "Not analysed"],
  ] as const)("%s: meta '%s' and 'Open analysis' still shown", async (state, meta) => {
    reply = () => json(row({ state, main_finding_label: state === "rejection" ? "Cannot analyse" : null, band: null }));
    renderPage();
    expect(await screen.findByText(meta)).toBeTruthy();
    expect(openAnalysis()!.getAttribute("href")).toBe("/swing/a-1");
  });

  it("pending: the dashed 'Preparing playback…' tile and no video; swaps to the video when ready", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let current = row({ state: "analysing", playback_state: "pending", main_finding_label: null, band: null, thumbnail_url: null });
    reply = () => json(current);
    const { container } = renderPage();
    const tile = await screen.findByText("Preparing playback…");
    expect(tile.closest("[data-slot='placeholder']")).toBeTruthy();
    expect(video(container)).toBeNull();
    expect(openAnalysis()).toBeTruthy();
    expect(clipCalls()).toBe(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(CLIP_POLL_MS);
    });
    expect(clipCalls()).toBe(2);
    current = row();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(CLIP_POLL_MS);
    });
    await vi.waitFor(() => expect(video(container)).toBeTruthy());
    expect(screen.queryByText("Preparing playback…")).toBeNull();
    const settled = clipCalls();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10000);
    });
    expect(clipCalls()).toBe(settled);
  });

  it("failed playback: the line in place of the video; 'Open analysis' shown", async () => {
    reply = () => json(row({ playback_state: "failed" }));
    const { container } = renderPage();
    expect(await screen.findByText("This clip can't be played back.")).toBeTruthy();
    expect(video(container)).toBeNull();
    expect(openAnalysis()).toBeTruthy();
  });

  it("a browser error replaces the frame; 'Open analysis' shown", async () => {
    const { container } = renderPage();
    await screen.findByRole("heading", { level: 1, name: DATE });
    fireEvent.error(video(container)!);
    expect(screen.getByText("This clip can't play in this browser.")).toBeTruthy();
    expect(video(container)).toBeNull();
    expect(container.querySelector("[data-slot='clip-frame']")).toBeNull();
    expect(openAnalysis()).toBeTruthy();
  });

  it("analysis deleted: meta 'Analysis deleted', no 'Open analysis', the video still plays", async () => {
    reply = () => json(row({ state: "analysis_deleted", analysis_id: null, main_finding_label: null, band: null }));
    const { container } = renderPage();
    expect(await screen.findByText("Analysis deleted")).toBeTruthy();
    expect(openAnalysis()).toBeNull();
    expect(video(container)).toBeTruthy();
  });

  it("not found: a 404 goes to the not-found view", async () => {
    reply = () => json({ error: { code: "not_found", message: "Not found." } }, 404);
    renderPage();
    await vi.waitFor(() => expect(notFound).toHaveBeenCalled());
  });

  it("a failed load shows the inline retry line and retries", async () => {
    reply = () => json({ error: { code: "internal_error", message: "x" } }, 500);
    renderPage();
    expect(await screen.findByText("Couldn't load this. Try again.")).toBeTruthy();
    expect(notFound).not.toHaveBeenCalled();
    reply = () => json(row());
    await userEvent.setup().click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { level: 1, name: DATE })).toBeTruthy();
  });

  it("signed out (401): the unauthorized handler runs; placeholders stay, no failure line", async () => {
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);
    reply = () => json({ error: { code: "not_authenticated", message: "x" } }, 401);
    const { container } = renderPage();
    await vi.waitFor(() => expect(onUnauthorized).toHaveBeenCalled());
    expect(screen.queryByText("Couldn't load this. Try again.")).toBeNull();
    expect(container.querySelector("[data-slot='clip-loading']")).toBeTruthy();
    expect(container.querySelectorAll("[data-slot='clip-loading'] [data-slot='placeholder']").length).toBe(4);
  });

  it("loading: dashed placeholders for the header, the frame and the button, never a spinner", () => {
    reply = () => new Promise<Response>(() => {});
    const { container } = renderPage();
    const loading = container.querySelector("[data-slot='clip-loading']")!;
    expect(loading.getAttribute("aria-busy")).toBe("true");
    expect(loading.querySelectorAll("[data-slot='placeholder']").length).toBe(4);
    expect(container.querySelector("[role='progressbar'], .animate-spin, video")).toBeNull();
  });

  it("has no keep-it control: the only button is 'Delete clip' (Story 5.5)", async () => {
    const { container } = renderPage();
    await screen.findByRole("heading", { level: 1, name: DATE });
    expect(container.textContent).not.toMatch(/saved?\b/i);
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["Delete clip"]);
  });
});

describe("useClip polling", () => {
  it("polls about once a second only while playback is pending", () => {
    expect(clipPollInterval(undefined)).toBe(false);
    expect(clipPollInterval(row())).toBe(false);
    expect(clipPollInterval(row({ playback_state: "failed" }))).toBe(false);
    expect(clipPollInterval(row({ playback_state: "pending" }))).toBe(1000);
  });

  it("uses the ['clip', id] key", () => {
    expect(queryKeys.clip(CLIP)).toEqual(["clip", CLIP]);
  });
});
