import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  type AnalysisResult,
  type AnalysisView,
  type ReasonItem,
  type StepProgress,
  queryKeys,
  setUnauthorizedHandler,
} from "@/shared/api";
import { EvidencePanel, EvidenceProvider } from "@/shared/evidence";
import { ShellHeaderProvider, useShellHeader } from "@/shared/layout";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import { SwingThread } from ".";

const notFound = vi.fn();
vi.mock("next/navigation", () => ({
  notFound: () => notFound(),
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  usePathname: () => "/swing/x",
}));

const ID = "3f2b8c1e-5d4a-4c7b-9e8f-0a1b2c3d4e5f";
const URL_ = `/api/analyses/${ID}`;
const IDS: StepProgress["id"][] = ["pose", "events", "measurements", "rules", "explanation"];
const CREATED = new Date(2026, 11, 4, 18, 2).toISOString();
const STARTED = new Date(2026, 11, 4, 18, 3).toISOString();

function steps(...states: Array<[StepProgress["state"], string?]>): StepProgress[] {
  return IDS.map((id, i) => ({ id, state: states[i]?.[0] ?? "pending", detail: states[i]?.[1] ?? null }));
}

function view(overrides: Partial<AnalysisView> = {}): AnalysisView {
  return {
    id: ID,
    status: "queued",
    created_at: CREATED,
    started_at: null,
    finished_at: null,
    clip: { clip_id: "c1", original_filename: "7-iron_dtl.mov", duration_ms: 3800 },
    progress: { steps: steps(), partial_evidence: [], fps: null, fps_warning: null },
    fps: null,
    fps_warning: null,
    slow: false,
    result: null,
    ...overrides,
  };
}

const QUEUED = view();
const POSE_DONE = view({
  status: "running",
  started_at: STARTED,
  fps: 119.6,
  progress: {
    steps: steps(["done", "Read 300 frames at 120 fps"], ["running"]),
    partial_evidence: [],
    fps: 120,
    fps_warning: null,
  },
});

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number) => json({ error: { code, message: code } }, status);

type Reply = () => Response | Error | Promise<Response>;
let replies: Reply[];
let fallback: Reply;
let configReply: Reply;
const GUIDE_STEPS = ["view", "position", "distance", "frame-rate", "framing", "one-swing-light"];
let fetchMock: ReturnType<typeof vi.fn>;
const calls = () => fetchMock.mock.calls.filter(([url]) => url === URL_).length;
const RETRY_URL = `${URL_}/retry`;
/** Replies for `POST …/retry`, in order; a POST with none queued fails the test's fetch. */
let retryReplies: Reply[];
const retryCalls = () => fetchMock.mock.calls.filter(([url]) => url === RETRY_URL);

beforeEach(() => {
  notFound.mockReset();
  replies = [];
  fallback = () => json(QUEUED);
  configReply = () => json({ mock_mode: true, guide_steps: GUIDE_STEPS });
  retryReplies = [];
  fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/config") {
      const config = await configReply();
      if (config instanceof Error) throw config;
      return config;
    }
    if (url === RETRY_URL && init?.method === "POST") {
      const settled = await (retryReplies.shift() ?? (() => new Error("no retry reply queued")))();
      if (settled instanceof Error) throw settled;
      return settled;
    }
    if (url !== URL_) throw new Error(`unexpected ${url}`);
    const settled = await (replies.shift() ?? fallback)();
    if (settled instanceof Error) throw settled;
    return settled;
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

function TopBarProbe() {
  const header = useShellHeader();
  return <p data-testid="top-bar">{header ? `${header.title}|${header.meta ?? ""}` : ""}</p>;
}

function renderThread(retry: number | false = false, cached?: AnalysisView) {
  const client = new QueryClient({ defaultOptions: { queries: { retry, retryDelay: 0 } } });
  if (cached) client.setQueryData(queryKeys.analysis(ID), cached);
  return render(
    <QueryClientProvider client={client}>
      <ShellHeaderProvider>
        <TopBarProbe />
        <SwingThread analysisId={ID} />
      </ShellHeaderProvider>
    </QueryClientProvider>,
  );
}

/**
 * Let `ms` of poll time pass (only setInterval is faked: it drives `refetchInterval`), then give the
 * fetch, the retry and TanStack's setTimeout-scheduled notifications real time to settle.
 */
async function tick(ms = 1000) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
}

const announcer = () => screen.getByRole("status");

describe("SwingThread", () => {
  it("holds dashed placeholders, never a spinner, before the first response", () => {
    fallback = () => new Promise<Response>(() => {});
    const { container } = renderThread();
    expect(container.querySelectorAll("[data-slot='placeholder']").length).toBeGreaterThanOrEqual(3);
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(container.querySelector("main")).toBeNull();
  });

  it("renders a queued thread: request line, clip echo, 0 of 5, typing; no fps; nothing announced", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    const { container } = renderThread();
    await tick(0);
    expect(screen.getByText("Ready when you are. Send me one swing, filmed down the line, from behind.")).toBeTruthy();
    expect(screen.getByText("7-iron_dtl.mov")).toBeTruthy();
    expect(screen.getByText("3.8 s")).toBeTruthy();
    expect(screen.getByText("You · 18:02")).toBeTruthy();
    expect(screen.getByText("0 of 5")).toBeTruthy();
    expect(screen.getByText("Coach is watching your swing…")).toBeTruthy();
    expect(container.textContent).not.toMatch(/fps/);
    const list = screen.getByRole("list", { name: "Analysis steps" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(5);
    expect(container.querySelectorAll("[data-circle='pending']")).toHaveLength(5);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Fri 4 Dec 2026");
    expect(screen.getByTestId("top-bar").textContent).toBe("Fri 4 Dec 2026|Analysing…");
    expect(announcer().textContent).toBe("");
    expect(screen.getAllByRole("status")).toHaveLength(1);
  });

  it("polls about once a second; the Pose-done poll adds the fps line once and announces it", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    replies = [() => json(QUEUED)];
    fallback = () => json(POSE_DONE);
    const { container } = renderThread();
    await tick(0);
    expect(calls()).toBe(1);
    await tick();
    expect(calls()).toBe(2);
    const line = "Got it — a clean down-the-line clip at 120 fps. Watching now.";
    expect(screen.getAllByText(line)).toHaveLength(1);
    expect(screen.getByText("1 of 5")).toBeTruthy();
    expect(screen.getByText("Read 300 frames at 120 fps")).toBeTruthy();
    expect(container.querySelector("[data-circle='done']")).not.toBeNull();
    expect(container.querySelector("[data-circle='running']")).not.toBeNull();
    expect(announcer().textContent).toBe(`Pose done. 1 of 5. Swing events started. ${line}`);
    await tick();
    expect(calls()).toBe(3);
    expect(screen.getAllByText(line)).toHaveLength(1);
    expect(announcer().textContent).toBe(`Pose done. 1 of 5. Swing events started. ${line}`);
  });

  it("adds the slow line once when the server says slow; the typing indicator stays, no button", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    replies = [() => json(POSE_DONE)];
    fallback = () => json({ ...POSE_DONE, slow: true });
    renderThread();
    await tick(0);
    expect(screen.queryByText("This is taking longer than it should. I'm still watching.")).toBeNull();
    await tick();
    const thread = within(document.querySelector<HTMLElement>("[data-slot='swing-thread']")!);
    expect(thread.getAllByText("This is taking longer than it should. I'm still watching.")).toHaveLength(1);
    await tick();
    expect(thread.getAllByText("This is taking longer than it should. I'm still watching.")).toHaveLength(1);
    expect(screen.getByText("Coach is watching your swing…")).toBeTruthy();
    expect(screen.queryByRole("button")).toBeNull();
    expect(announcer().textContent).toBe("This is taking longer than it should. I'm still watching.");
  });

  it("shows stopped and skipped steps and stops polling at a terminal status", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    replies = [() => json(POSE_DONE)];
    fallback = () =>
      json(view({ status: "rejection", started_at: STARTED, progress: { steps: steps(["stopped"], ["skipped"]), partial_evidence: [], fps: null, fps_warning: null } }));
    const { container } = renderThread();
    await tick(0);
    await tick();
    expect(calls()).toBe(2);
    expect(container.querySelector("[data-circle='stopped']")).not.toBeNull();
    expect(container.querySelectorAll("[data-circle='pending']")).toHaveLength(4);
    expect(screen.queryByText("Coach is watching your swing…")).toBeNull();
    expect(screen.getByTestId("top-bar").textContent).toBe("Fri 4 Dec 2026|");
    await tick(5000);
    expect(calls()).toBe(2);
  });

  it("does not poll a thread that is already finished", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(view({ status: "failed", started_at: STARTED }));
    renderThread();
    await tick(0);
    await tick(5000);
    expect(calls()).toBe(1);
    expect(announcer().textContent).toBe("");
  });

  it("renders the not-found view for a 404", async () => {
    fallback = () => envelope("not_found", 404);
    renderThread();
    await vi.waitFor(() => expect(notFound).toHaveBeenCalled());
  });

  it("shows the load-failure line when the first load fails, and Try again refetches", async () => {
    replies = [() => envelope("internal_error", 500)];
    renderThread();
    expect(await screen.findByText("Couldn't load this. Try again.")).toBeTruthy();
    expect(document.querySelectorAll("[data-slot='placeholder']")).toHaveLength(0);
    await act(async () => screen.getByRole("button", { name: "Try again" }).click());
    expect(await screen.findByText("0 of 5")).toBeTruthy();
  });

  it("keeps the last state on two failed polls, shows the network line, and clears it on success", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    replies = [
      () => json(POSE_DONE),
      () => new TypeError("Failed to fetch"),
      () => new TypeError("Failed to fetch"),
    ];
    fallback = () => json(POSE_DONE);
    renderThread(1);
    await tick(0);
    expect(screen.getByText("1 of 5")).toBeTruthy();
    await tick(); // failed poll, then its one retry fails too
    await tick(0);
    const network = "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.";
    expect(screen.getByText(network)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    expect(screen.getByText("1 of 5")).toBeTruthy();
    expect(screen.getByText("Coach is watching your swing…")).toBeTruthy();
    await tick(); // polling continues, and succeeds
    expect(screen.queryByText(network)).toBeNull();
    expect(screen.getByText("1 of 5")).toBeTruthy();
  });

  it("does not replay progress made while away when the thread reopens from the cache", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(POSE_DONE);
    renderThread(false, QUEUED);
    await tick(0);
    expect(calls()).toBe(1);
    expect(screen.getByText("1 of 5")).toBeTruthy();
    expect(announcer().textContent).toBe("");
    await tick();
    expect(calls()).toBe(2);
    expect(announcer().textContent).toBe("");
  });

  it("treats a 502 from the proxy (backend down) as the network line, not a load failure", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    replies = [
      () => json(POSE_DONE),
      () => envelope("internal_error", 502),
      () => envelope("internal_error", 502),
    ];
    fallback = () => json(POSE_DONE);
    renderThread(1);
    await tick(0);
    await tick();
    await tick(0);
    expect(screen.getByText("Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.")).toBeTruthy();
    expect(screen.queryByText("Couldn't load this. Try again.")).toBeNull();
    expect(screen.getByText("1 of 5")).toBeTruthy();
  });

  it("shows the load-failure line under the thread on a non-network poll failure, keeping the last state", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    replies = [() => json(POSE_DONE), () => envelope("internal_error", 500), () => envelope("internal_error", 500)];
    fallback = () => json(POSE_DONE);
    renderThread(1);
    await tick(0);
    await tick();
    await tick(0);
    expect(screen.getByText("Couldn't load this. Try again.")).toBeTruthy();
    expect(screen.queryByText("Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.")).toBeNull();
    expect(screen.getByText("1 of 5")).toBeTruthy();
  });

  it("reads a skipped step as skipped, drawn as pending", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () =>
      json(view({ status: "rejection", progress: { steps: steps(["stopped"], ["skipped"], ["skipped"], ["skipped"], ["skipped"]), partial_evidence: [], fps: null, fps_warning: null } }));
    const { container } = renderThread();
    await tick(0);
    expect(container.querySelectorAll("[data-circle='pending']")).toHaveLength(4);
    expect(screen.getAllByText(", skipped")).toHaveLength(4);
    expect(screen.getByText(", stopped")).toBeTruthy();
    expect(screen.queryByText(", not started")).toBeNull();
  });

  it("fills the Evidence panel from partial evidence: pins in place, '3 pins so far', measuring…, and the header chip", async () => {
    fallback = () =>
      json(
        view({
          status: "running",
          started_at: STARTED,
          progress: {
            steps: steps(["done"], ["done"], ["running"]),
            partial_evidence: [
              { id: "E1", kind: "key_frame", event: "address", label: "Address frame" },
              { id: "E2", kind: "key_frame", event: "impact", label: "Impact frame" },
              { id: "E7", kind: "key_frame", event: "top", label: "Top of backswing" },
            ],
            fps: 120,
            fps_warning: null,
          },
        }),
      );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={client}>
        <EvidenceProvider>
          <SwingThread analysisId={ID} />
          <EvidencePanel />
        </EvidenceProvider>
      </QueryClientProvider>,
    );
    const aside = (await screen.findByRole("complementary", { name: "Evidence" })) as HTMLElement;
    expect(await within(aside).findByText("3 pins so far")).toBeTruthy();
    expect(within(aside).getAllByRole("button").map((b) => b.getAttribute("aria-label"))).toEqual([
      "Evidence 1, address frame",
      "Evidence 2, impact frame",
      "Evidence 7, top of backswing",
    ]);
    expect(aside.querySelector("[data-slot='evidence-placeholder']")!.textContent).toBe("Measurementmeasuring…");
    expect(container.querySelector("[data-slot='page-header-action'] [data-slot='evidence-chip']")!.textContent).toBe(
      "Evidence · 3",
    );
  });

  it("cold load: the Evidence panel shows the dashed placeholders, never a spinner (Story 4.5)", () => {
    fallback = () => new Promise<Response>(() => {});
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={client}>
        <EvidenceProvider>
          <SwingThread analysisId={ID} />
          <EvidencePanel />
        </EvidenceProvider>
      </QueryClientProvider>,
    );
    const aside = container.querySelector<HTMLElement>("aside[data-slot='evidence']")!;
    expect(aside).toBeTruthy();
    expect(Array.from(aside.querySelectorAll("[data-slot='evidence-placeholder']")).map((p) => p.textContent)).toEqual([
      "Address frame",
      "Impact frame",
      "Measurement",
    ]);
    expect(within(aside).getByText("0 pins · Nothing measured yet.")).toBeTruthy();
    expect(aside.querySelector("[data-slot='load-failed']")).toBeNull();
    expect(container.querySelector("[role='progressbar'], [data-slot='spinner'], .animate-spin")).toBeNull();
  });

  it("load failure: the Evidence panel shows the shared failure line, and Try again refetches (Story 4.5)", async () => {
    fallback = () => envelope("internal", 500);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={client}>
        <EvidenceProvider>
          <SwingThread analysisId={ID} />
          <EvidencePanel />
        </EvidenceProvider>
      </QueryClientProvider>,
    );
    const aside = container.querySelector<HTMLElement>("aside[data-slot='evidence']")!;
    expect(await within(aside).findByText("Couldn't load this. Try again.")).toBeTruthy();
    expect(aside.querySelector("[data-slot='evidence-placeholder']")).toBeNull();
    expect(calls()).toBe(1);
    fallback = () => json(QUEUED);
    await act(async () => within(aside).getByRole("button", { name: "Try again" }).click());
    await vi.waitFor(() => expect(calls()).toBe(2));
    await vi.waitFor(() => expect(aside.querySelector("[data-slot='load-failed']")).toBeNull());
    expect(aside.querySelectorAll("[data-slot='evidence-placeholder']")).toHaveLength(3);
  });

  function renderWithPanel() {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={client}>
        <EvidenceProvider>
          <SwingThread analysisId={ID} />
          <EvidencePanel />
        </EvidenceProvider>
      </QueryClientProvider>,
    );
  }
  /** No load-failure line, no "Try again" and no placeholders in the Evidence area. */
  function expectNoEvidenceState(container: HTMLElement) {
    const aside = container.querySelector<HTMLElement>("aside[data-slot='evidence']");
    expect(aside?.querySelector("[data-slot='load-failed']") ?? null).toBeNull();
    expect(aside?.querySelector("[data-slot='evidence-placeholder']") ?? null).toBeNull();
    if (aside) expect(within(aside).queryByRole("button", { name: "Try again" })).toBeNull();
    expect(container.querySelector("[data-slot='load-failed']")).toBeNull();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  }

  it("an outdated cold read (409 result_outdated): no failure line and no placeholders in the Evidence panel", async () => {
    fallback = () => envelope("result_outdated", 409);
    const { container } = renderWithPanel();
    expect(await screen.findByText("This result was made by an older version of AIcoach and can't be shown.")).toBeTruthy();
    expectNoEvidenceState(container);
  });

  it("a signed-out cold read (401): no failure line and no placeholders in the Evidence panel", async () => {
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);
    try {
      fallback = () => envelope("not_authenticated", 401);
      const { container } = renderWithPanel();
      await vi.waitFor(() => expect(onUnauthorized).toHaveBeenCalled());
      // The cold-load placeholders leave the panel once the read has failed signed out (the thread
      // keeps its own placeholders while the app redirects).
      await vi.waitFor(() => expect(container.querySelector("aside[data-slot='evidence']")).toBeNull());
      expectNoEvidenceState(container);
    } finally {
      setUnauthorizedHandler(null);
    }
  });

  it("omits the clip echo when the clip is gone", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(view({ status: "failed", clip: null }));
    const { container } = renderThread();
    await tick(0);
    expect(container.querySelector("[data-slot='player-message']")).toBeNull();
    expect(screen.getByText("0 of 5")).toBeTruthy();
  });
});

function result(overrides: Partial<AnalysisResult> = {}): AnalysisResult {
  return {
    clip: null,
    clip_checks: [],
    events: [],
    evidence: [],
    faults: [],
    film_better: [],
    fps_warning: null,
    key_frames: [],
    main_finding: null,
    measurements: [],
    observation: null,
    pose_backend: "mediapipe",
    reasons: [],
    rules_hash: "x",
    schema_version: 1,
    step_timings: [],
    ...overrides,
  };
}

const FINISHED = new Date(2026, 11, 4, 18, 3, 41, 400).toISOString();
const REASONS: ReasonItem[] = [
  { code: "not_dtl", guide_step: "view", label: "Face-on view detected", detail: "I read only down the line, from behind." },
  { code: "body_out_of_frame", guide_step: "framing", label: "Feet out of frame", detail: "I need the whole body to measure hips." },
  { code: "fps_below_30", guide_step: "frame-rate", label: "Filmed at 24 fps", detail: "Impact blurs between frames." },
];

function rejection(reasons: ReasonItem[] = REASONS, overrides: Partial<AnalysisView> = {}): AnalysisView {
  return view({
    status: "rejection",
    started_at: STARTED,
    finished_at: FINISHED,
    // The read model falls back to the clip's fps when Pose stopped; the fps line must not show.
    fps: 24,
    progress: {
      steps: steps(["stopped"], ["skipped"], ["skipped"], ["skipped"], ["skipped"]),
      partial_evidence: [],
      fps: null,
      fps_warning: null,
    },
    result: result({ reasons }),
    ...overrides,
  });
}

const ALL_DONE = steps(["done"], ["done"], ["done"], ["done"], ["done"]);
const EARLY_EXTENSION = {
  key: "early_extension",
  label: "Early extension",
  band: "medium" as const,
  outcome: "verified" as const,
  chain: [],
  deciding_measurement: "hip_toward_ball" as const,
  drill: null,
  mobility: null,
};

function finishedResult(overrides: Partial<AnalysisResult> = {}, viewOverrides: Partial<AnalysisView> = {}): AnalysisView {
  return view({
    status: "result",
    started_at: STARTED,
    finished_at: FINISHED,
    fps: 119.6,
    progress: { steps: ALL_DONE, partial_evidence: [], fps: 120, fps_warning: null },
    result: result({ main_finding: "early_extension", faults: [EARLY_EXTENSION], ...overrides }),
    ...viewOverrides,
  });
}

const thread = () => within(document.querySelector<HTMLElement>("[data-slot='swing-thread']")!);
const REQUEST = "Ready when you are. Send me one swing, filmed down the line, from behind.";

describe("SwingThread outcome (Story 3.8)", () => {
  it("on a live rejection: stops polling, folds the exchange into the pill, lists each reason with its guide step, announces once", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    replies = [() => json(QUEUED)];
    fallback = () => json(rejection());
    const { container } = renderThread();
    await tick(0);
    expect(screen.getByText(REQUEST)).toBeTruthy();
    await tick();
    expect(calls()).toBe(2);

    // Typing gone, polling stopped.
    expect(screen.queryByText("Coach is watching your swing…")).toBeNull();
    await tick(5000);
    expect(calls()).toBe(2);

    // One completion announcement in the polite region.
    expect(announcer().textContent).toBe("Pose stopped. Cannot analyse. Three things got in the way.");
    expect(screen.getAllByRole("status")).toHaveLength(1);

    // The pill replaces the request + echo; Show/Hide expands and folds them in place.
    expect(screen.queryByText(REQUEST)).toBeNull();
    expect(screen.queryByText("7-iron_dtl.mov")).toBeNull();
    expect(screen.getByText("Clip received · 7-iron_dtl.mov · 3.8 s · analysed in 41 s")).toBeTruthy();
    await act(async () => screen.getByRole("button", { name: "Show" }).click());
    expect(screen.getByRole("button", { name: "Hide" }).getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText(REQUEST)).toBeTruthy();
    expect(screen.getByText("7-iron_dtl.mov")).toBeTruthy();
    await act(async () => screen.getByRole("button", { name: "Hide" }).click());
    expect(screen.queryByText(REQUEST)).toBeNull();

    // Step log keeps the stopped and pending rows; no fps line on a stopped Pose.
    expect(container.querySelector("[data-circle='stopped']")).not.toBeNull();
    expect(container.querySelectorAll("[data-circle='pending']")).toHaveLength(4);
    expect(container.textContent).not.toMatch(/clean down-the-line clip/);

    // "Cannot analyse", the count line, one row per reason with the guide link.
    expect(screen.getByRole("heading", { level: 2, name: "Cannot analyse" })).toBeTruthy();
    expect(screen.getByText("I won't guess from this clip. Three things got in the way:")).toBeTruthy();
    const rows = container.querySelectorAll<HTMLElement>("[data-slot='rejection-reason']");
    expect(rows).toHaveLength(3);
    const expected = [
      ["Face-on view detected", "I read only down the line, from behind.", "Filming guide · step 1 ›", "/guide/view"],
      ["Feet out of frame", "I need the whole body to measure hips.", "Filming guide · step 5 ›", "/guide/framing"],
      ["Filmed at 24 fps", "Impact blurs between frames.", "Filming guide · step 4 ›", "/guide/frame-rate"],
    ];
    rows.forEach((row, i) => {
      const [label, detail, linkText, href] = expected[i];
      expect(within(row).getByText(label).className).toContain("type-label-strong");
      expect(within(row).getByText(detail).className).toContain("text-ink-2");
      const link = within(row).getByRole("link");
      expect(link.textContent).toBe(linkText);
      expect(link.getAttribute("href")).toBe(href);
      expect(link.className).toContain("text-clay");
    });

    // Film again + footer; no verdict, band or composer.
    expect(screen.getByRole("link", { name: "Film again" }).getAttribute("href")).toBe("/swing/new");
    expect(
      screen.getByText("No result was made. The clip is in your swing library; delete it there if you don't need it."),
    ).toBeTruthy();
    expect(container.querySelector("[data-slot='verdict-summary']")).toBeNull();
    expect(container.querySelector("[data-slot='confidence-band']")).toBeNull();
    expect(container.querySelector("[data-slot='disabled-composer']")).toBeNull();
    expect(screen.queryByText("No verified fault found")).toBeNull();
  });

  it("says 'One thing got in the way:' for one reason", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(rejection([REASONS[2]]));
    renderThread();
    await tick(0);
    expect(screen.getByText("I won't guess from this clip. One thing got in the way:")).toBeTruthy();
    expect(document.querySelectorAll("[data-slot='rejection-reason']")).toHaveLength(1);
  });

  it("keeps the guide link without a step number while the config is not loaded", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    configReply = () => envelope("internal_error", 500);
    fallback = () => json(rejection([REASONS[2]]));
    renderThread();
    await tick(0);
    const link = within(document.querySelector<HTMLElement>("[data-slot='rejection-reason']")!).getByRole("link");
    expect(link.textContent).toBe("Filming guide ›");
    expect(link.getAttribute("href")).toBe("/guide/frame-rate");
  });

  it("on a live result: the main finding's label with its band, announced once as the verdict line", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    replies = [() => json({ ...POSE_DONE, progress: { ...POSE_DONE.progress, steps: steps(["done"], ["done"], ["done"], ["done"], ["running"]) } })];
    fallback = () => json(finishedResult());
    const { container } = renderThread();
    await tick(0);
    await tick();
    expect(screen.queryByText("Coach is watching your swing…")).toBeNull();
    const verdict = container.querySelector<HTMLElement>("[data-slot='verdict-summary']")!;
    expect(within(verdict).getByText("Early extension").className).toContain("type-fault-name");
    expect(within(verdict).getByText("confidence: medium")).toBeTruthy();
    expect(verdict.querySelector("[data-slot='confidence-band']")!.getAttribute("data-level")).toBe("medium");
    expect(announcer().textContent).toBe("Explanation done. 5 of 5. Early extension, confidence: medium.");
    expect(screen.queryByText("Cannot analyse")).toBeNull();
    expect(container.querySelector("[data-slot='disabled-composer']")).toBeNull();
    expect(screen.getByText("Got it — a clean down-the-line clip at 120 fps. Watching now.")).toBeTruthy();
    await tick(5000);
    expect(calls()).toBe(2);
  });

  it("says 'No verified fault found' and names no fault for no_fault", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(finishedResult({ main_finding: "no_fault", faults: [{ ...EARLY_EXTENSION, outcome: "absent", band: null }] }));
    const { container } = renderThread();
    await tick(0);
    expect(screen.getByText("No verified fault found")).toBeTruthy();
    expect(screen.queryByText("Early extension")).toBeNull();
    expect(container.querySelector("[data-slot='confidence-band']")).toBeNull();
  });

  it("renders no verdict message when the main finding names no fault", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(finishedResult({ main_finding: "sway" }));
    const { container } = renderThread();
    await tick(0);
    expect(container.querySelector("[data-slot='verdict-summary']")).toBeNull();
    expect(screen.queryByText("No verified fault found")).toBeNull();
    expect(screen.getByText("Clip received · 7-iron_dtl.mov · 3.8 s · analysed in 41 s")).toBeTruthy();
  });

  it("shows the fps warning under the fps line during analysis and after the outcome, announced politely once", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    const warning = "Filmed at 60 fps — nothing can be rated 'high'.";
    const running = {
      ...POSE_DONE,
      fps: 59.9,
      fps_warning: warning,
      progress: { ...POSE_DONE.progress, fps: 60, fps_warning: warning },
    };
    replies = [() => json(QUEUED), () => json(running)];
    fallback = () => json(finishedResult({}, { fps: 59.9, fps_warning: warning }));
    renderThread();
    await tick(0);
    await tick();
    const fpsText = "Got it — a clean down-the-line clip at 60 fps. Watching now.";
    const check = () => {
      const line = thread().getByText(warning).closest("[data-slot='inline-message']")!;
      expect(line.getAttribute("data-variant")).toBe("warning");
      expect(line.getAttribute("role")).toBeNull();
      expect(line.querySelector("[data-slot='inline-message-mark']")!.textContent).toBe("!");
      // Directly under the fps coach line.
      const fpsMessage = thread().getByText(fpsText).closest("[data-slot='coach-message']")!;
      expect(fpsMessage.nextElementSibling).toBe(line);
    };
    check();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(announcer().textContent).toBe(`Pose done. 1 of 5. Swing events started. ${fpsText} ${warning}`);
    await tick();
    check();
    expect(thread().getAllByText(warning)).toHaveLength(1);
    expect(announcer().textContent).not.toContain(warning);
  });

  it("shows and announces no fps warning on a rejection whose Pose stopped", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    const warning = "Filmed at 45 fps — nothing can be rated 'high'.";
    replies = [() => json(QUEUED)];
    fallback = () => json(rejection([REASONS[0]], { fps: 45, fps_warning: warning }));
    const { container } = renderThread();
    await tick(0);
    await tick();
    expect(screen.getByText("Cannot analyse")).toBeTruthy();
    expect(screen.queryByText(warning)).toBeNull();
    expect(container.querySelector("[data-slot='inline-message']")).toBeNull();
    expect(announcer().textContent).toBe("Pose stopped. Cannot analyse. One thing got in the way.");
  });

  it("leaves the file name and length out of the pill when the clip is gone; Show reveals only the request", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(rejection(REASONS, { clip: null }));
    const { container } = renderThread();
    await tick(0);
    expect(screen.getByText("Clip received · analysed in 41 s")).toBeTruthy();
    await act(async () => screen.getByRole("button", { name: "Show" }).click());
    expect(screen.getByText(REQUEST)).toBeTruthy();
    expect(container.querySelector("[data-slot='player-message']")).toBeNull();
  });

  it("renders a reopened finished thread directly: one GET, no polling, no announcement", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(finishedResult());
    renderThread();
    await tick(0);
    expect(screen.getByText("Early extension")).toBeTruthy();
    await tick(5000);
    expect(calls()).toBe(1);
    expect(announcer().textContent).toBe("");
  });

  it("does not announce an outcome reached while away when the thread reopens from the cache", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(rejection());
    renderThread(false, POSE_DONE);
    await tick(0);
    expect(screen.getByText("Cannot analyse")).toBeTruthy();
    expect(announcer().textContent).toBe("");
  });

  it("does not fold the exchange for a failed analysis (Story 3.9)", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(view({ status: "failed", started_at: STARTED, finished_at: FINISHED }));
    const { container } = renderThread();
    await tick(0);
    expect(screen.getByText(REQUEST)).toBeTruthy();
    expect(container.querySelector("[data-slot='collapsed-system-line']")).toBeNull();
    expect(screen.queryByText("Cannot analyse")).toBeNull();
  });

  it("shows the outdated line for 409 result_outdated: no load failure, no retry", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => envelope("result_outdated", 409);
    renderThread();
    await tick(0);
    expect(screen.getByText("This result was made by an older version of AIcoach and can't be shown.")).toBeTruthy();
    expect(screen.queryByText("Couldn't load this. Try again.")).toBeNull();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
    await tick(5000);
    expect(calls()).toBe(1);
  });
});

const FAILURE = "Something went wrong on my side, not with your clip. Nothing was analysed.";
/** The worker stopped the running step (Swing events) and wrote `failed`; the clip is kept. */
const FAILED = view({
  status: "failed",
  started_at: STARTED,
  finished_at: FINISHED,
  fps: 119.6,
  progress: { steps: steps(["done"], ["stopped"]), partial_evidence: [], fps: 120, fps_warning: null },
});
const tryAgain = () => screen.queryByRole("button", { name: "Try again" });
const press = async (button: HTMLElement | null) => {
  await act(async () => button!.click());
  await tick(0);
};

describe("SwingThread failed outcome (Story 3.9)", () => {
  it("on a live failure: stops polling, no typing, stopped row, coach message, Try again + New swing, announced once", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    replies = [() => json(POSE_DONE)];
    fallback = () => json(FAILED);
    const { container } = renderThread();
    await tick(0);
    expect(screen.queryByText(FAILURE)).toBeNull();
    await tick();
    expect(calls()).toBe(2);

    expect(screen.queryByText("Coach is watching your swing…")).toBeNull();
    expect(screen.getByTestId("top-bar").textContent).toBe("Fri 4 Dec 2026|");
    expect(container.querySelector("[data-circle='done']")).not.toBeNull();
    expect(container.querySelector("[data-circle='stopped']")).not.toBeNull();
    expect(container.querySelectorAll("[data-circle='pending']")).toHaveLength(3);

    const message = thread().getByText(FAILURE).closest("[data-slot='coach-message']");
    expect(message).not.toBeNull();
    const button = tryAgain()!;
    expect(button.getAttribute("data-variant")).toBe("primary");
    expect(button.className).toContain("bg-clay");
    const newSwing = screen.getByRole("link", { name: "New swing" });
    expect(newSwing.getAttribute("href")).toBe("/swing/new");
    expect(newSwing.className).toContain("bg-ink");

    // The exchange stays unfolded; nothing of a rejection or result shows.
    expect(screen.getByText(REQUEST)).toBeTruthy();
    expect(container.querySelector("[data-slot='collapsed-system-line']")).toBeNull();
    expect(container.querySelector("[data-slot='rejection-reason']")).toBeNull();
    expect(container.querySelector("a[href^='/guide/']")).toBeNull();
    expect(screen.queryByText("Cannot analyse")).toBeNull();
    expect(screen.queryByRole("link", { name: "Film again" })).toBeNull();
    expect(container.querySelector("[data-slot='verdict-summary']")).toBeNull();
    expect(container.querySelector("[data-slot='confidence-band']")).toBeNull();
    expect(container.querySelector("[data-slot='disabled-composer']")).toBeNull();
    expect(screen.queryByText("Before you film")).toBeNull();

    expect(announcer().textContent).toBe(`Swing events stopped. ${FAILURE}`);
    expect(screen.getAllByRole("status")).toHaveLength(1);
    await tick(5000);
    expect(calls()).toBe(2);
    expect(announcer().textContent).toBe(`Swing events stopped. ${FAILURE}`);
  });

  it("renders a reopened failed thread directly: one GET, no polling, no announcement", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    renderThread();
    await tick(0);
    expect(screen.getByText(FAILURE)).toBeTruthy();
    expect(tryAgain()).not.toBeNull();
    await tick(5000);
    expect(calls()).toBe(1);
    expect(announcer().textContent).toBe("");
  });

  it("does not announce a failure reached while away when the thread reopens from the cache", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    renderThread(false, POSE_DONE);
    await tick(0);
    expect(screen.getByText(FAILURE)).toBeTruthy();
    expect(announcer().textContent).toBe("");
  });

  it("offers only New swing when the clip is gone", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json({ ...FAILED, clip: null });
    renderThread();
    await tick(0);
    expect(screen.getByText(FAILURE)).toBeTruthy();
    expect(tryAgain()).toBeNull();
    expect(screen.getByRole("link", { name: "New swing" }).getAttribute("href")).toBe("/swing/new");
  });

  it("Try again re-runs the stored clip: POST with the CSRF header, five pending rows, typing, polling resumes", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => json(QUEUED)];
    const { container } = renderThread();
    await tick(0);
    expect(calls()).toBe(1);
    fallback = () => json(POSE_DONE);

    await press(tryAgain());
    const posts = retryCalls();
    expect(posts).toHaveLength(1);
    const init = posts[0][1] as RequestInit;
    expect(init.method).toBe("POST");
    expect((init.headers as Record<string, string>)["X-Requested-With"]).toBe("aicoach");

    expect(screen.queryByText(FAILURE)).toBeNull();
    expect(tryAgain()).toBeNull();
    expect(screen.getByText("0 of 5")).toBeTruthy();
    expect(container.querySelectorAll("[data-circle='pending']")).toHaveLength(5);
    expect(screen.getByText("Coach is watching your swing…")).toBeTruthy();
    expect(screen.getByTestId("top-bar").textContent).toBe("Fri 4 Dec 2026|Analysing…");
    expect(announcer().textContent).toBe("");

    await tick();
    expect(calls()).toBe(2);
    expect(screen.getByText("1 of 5")).toBeTruthy();
    expect(announcer().textContent).toBe(
      "Pose done. 1 of 5. Swing events started. Got it — a clean down-the-line clip at 120 fps. Watching now.",
    );
  });

  it("marks Try again aria-disabled while the retry is pending, keeps it focusable, and sends no double POST", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => new Promise<Response>(() => {})];
    renderThread();
    await tick(0);
    // Two clicks in the same tick, before any re-render: still one POST.
    await act(async () => {
      tryAgain()!.click();
      tryAgain()!.click();
    });
    await tick(0);
    expect(tryAgain()!.getAttribute("aria-disabled")).toBe("true");
    expect((tryAgain() as HTMLButtonElement).disabled).toBe(false);
    await press(tryAgain());
    expect(retryCalls()).toHaveLength(1);
  });

  it("moves focus to the step log when a retry succeeds", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => json(QUEUED)];
    renderThread();
    await tick(0);
    fallback = () => json(POSE_DONE);
    tryAgain()!.focus();
    await press(tryAgain());
    expect(tryAgain()).toBeNull();
    expect(document.activeElement).toBe(document.querySelector("[data-slot='step-log-focus']"));
  });

  it("moves focus to New swing when a 409 hides Try again", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => envelope("retry_not_allowed", 409)];
    renderThread();
    await tick(0);
    tryAgain()!.focus();
    await press(tryAgain());
    expect(tryAgain()).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole("link", { name: "New swing" }));
  });

  it("announces a second failure of the retried run again, after clearing the first", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    replies = [() => json(POSE_DONE), () => json(FAILED)];
    retryReplies = [() => json(QUEUED)];
    renderThread();
    await tick(0);
    await tick();
    expect(announcer().textContent).toBe(`Swing events stopped. ${FAILURE}`);
    replies = [() => json(POSE_DONE), () => json(FAILED)];
    await press(tryAgain());
    expect(announcer().textContent).toBe("");
    await tick();
    expect(announcer().textContent).toContain("Pose done. 1 of 5.");
    await tick();
    expect(screen.getByText(FAILURE, { selector: "[data-slot='swing-thread'] *" })).toBeTruthy();
    expect(announcer().textContent).toBe(`Swing events stopped. ${FAILURE}`);
  });

  it("shows no line under the actions when the retry answers 401 signed out; the signed-out handler runs", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);
    try {
      fallback = () => json(FAILED);
      retryReplies = [() => envelope("not_authenticated", 401)];
      const { container } = renderThread();
      await tick(0);
      await press(tryAgain());
      expect(onUnauthorized).toHaveBeenCalled();
      expect(container.querySelector("[data-slot='failed-outcome'] [data-slot='inline-message']")).toBeNull();
    } finally {
      setUnauthorizedHandler(null);
    }
  });

  it("treats a 503 from the retry as the network line, not a load failure", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => envelope("database_unavailable", 503)];
    renderThread();
    await tick(0);
    await press(tryAgain());
    expect(screen.getByText("Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.")).toBeTruthy();
    expect(screen.queryByText("Couldn't load this. Try again.")).toBeNull();
    expect(tryAgain()).not.toBeNull();
  });

  it("on a 409 whose refetch shows the clip gone: only New swing, with the can't-run line", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => envelope("retry_not_allowed", 409)];
    const { container } = renderThread();
    await tick(0);
    fallback = () => json({ ...FAILED, clip: null });
    await press(tryAgain());
    await tick(0);
    expect(calls()).toBe(2);
    expect(container.querySelector("[data-slot='player-message']")).toBeNull();
    expect(tryAgain()).toBeNull();
    expect(screen.getByRole("link", { name: "New swing" })).toBeTruthy();
    expect(screen.getByText("I can't run this clip again. Send it as a new swing.")).toBeTruthy();
  });

  it("shows the network line when the retry cannot reach the server; the failed view stays and a second press re-POSTs", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => new TypeError("Failed to fetch"), () => new TypeError("Failed to fetch")];
    const { container } = renderThread();
    await tick(0);
    await press(tryAgain());
    const network = "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.";
    const line = screen.getByText(network).closest("[data-slot='inline-message']")!;
    expect(container.querySelector("[data-slot='failed-actions']")!.nextElementSibling).toBe(line);
    expect(screen.getByText(FAILURE)).toBeTruthy();
    expect(container.querySelector("[data-circle='stopped']")).not.toBeNull();
    expect(screen.queryByText("Coach is watching your swing…")).toBeNull();
    expect((tryAgain() as HTMLButtonElement).disabled).toBe(false);
    expect(calls()).toBe(1);
    await press(tryAgain());
    expect(retryCalls()).toHaveLength(2);
    expect(screen.getAllByText(network)).toHaveLength(1);
  });

  it("on 409 retry_not_allowed: the can't-run line, Try again hidden, the analysis refetched", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => envelope("retry_not_allowed", 409)];
    renderThread();
    await tick(0);
    expect(calls()).toBe(1);
    await press(tryAgain());
    await tick(0);
    expect(screen.getByText("I can't run this clip again. Send it as a new swing.")).toBeTruthy();
    expect(tryAgain()).toBeNull();
    expect(screen.getByRole("link", { name: "New swing" })).toBeTruthy();
    expect(calls()).toBe(2);
  });

  it("follows the server when a 409 refetch shows another tab already retried", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => envelope("retry_not_allowed", 409)];
    renderThread();
    await tick(0);
    fallback = () => json(POSE_DONE);
    await press(tryAgain());
    await tick(0);
    expect(screen.queryByText(FAILURE)).toBeNull();
    expect(screen.queryByText("I can't run this clip again. Send it as a new swing.")).toBeNull();
    expect(screen.getByText("1 of 5")).toBeTruthy();
    expect(screen.getByText("Coach is watching your swing…")).toBeTruthy();
  });

  it("shows the load-failure line on any other retry error; Try again stays", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => envelope("internal_error", 500)];
    renderThread();
    await tick(0);
    await press(tryAgain());
    expect(screen.getByText("Couldn't load this. Try again.")).toBeTruthy();
    expect(tryAgain()).not.toBeNull();
    expect(screen.getByText(FAILURE)).toBeTruthy();
  });

  it("renders the not-found view when the retry answers 404", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    fallback = () => json(FAILED);
    retryReplies = [() => envelope("not_found", 404)];
    renderThread();
    await tick(0);
    await press(tryAgain());
    expect(notFound).toHaveBeenCalled();
  });
});

describe("SwingThread citations (Story 4.6)", () => {
  const E3 = "Evidence 3, hip movement toward the ball, 7% of body height, confidence high";
  const findVerdict = (container: HTMLElement) =>
    vi.waitFor(() => {
      const el = container.querySelector<HTMLElement>("[data-slot='verdict-summary']");
      if (!el) throw new Error("no verdict yet");
      return el;
    });
  function renderResult(fixture: AnalysisView) {
    fallback = () => json({ ...fixture, id: ID });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={client}>
        <EvidenceProvider>
          <SwingThread analysisId={ID} />
          <EvidencePanel />
        </EvidenceProvider>
      </QueryClientProvider>,
    );
  }

  it("a verified fault: the cited value under the band and the explanation with its citations as buttons", async () => {
    const { container } = renderResult(RESULT_FIXTURES.earlyExtension);
    const verdict = await findVerdict(container);
    const value = await vi.waitFor(() => {
      const el = verdict.querySelector<HTMLElement>("[data-slot='cited-value']");
      if (!el) throw new Error("no cited value yet");
      return el;
    });
    expect(value.tagName).toBe("BUTTON");
    expect(value.getAttribute("aria-label")).toBe(E3);
    expect(within(value).getByText("Hip movement toward the ball")).toBeTruthy();
    expect(value.querySelector("[data-slot='pin']")!.textContent).toBe("3");
    expect(value.querySelector("[data-slot='measurement-display']")!.textContent).toBe("7% of body height");
    expect(value.querySelector("[data-slot='confidence-band']")!.getAttribute("data-level")).toBe("high");
    // The value row comes after the verdict band.
    const bands = verdict.querySelectorAll("[data-slot='confidence-band']");
    expect(bands[0].compareDocumentPosition(value) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    const text = verdict.querySelector<HTMLElement>("[data-slot='verdict-explanation']")!;
    expect(text.tagName).toBe("P");
    const citation = within(text).getByRole("button", { name: E3 });
    expect(citation.textContent).toBe("[3]");
    // The unknown ID stays raw text.
    expect(text.textContent).toContain("[E9]");
    expect(within(text).getAllByRole("button")).toHaveLength(1);

    // Activating the citation lights the measurement card in the panel.
    await act(async () => citation.click());
    const aside = screen.getByRole("complementary", { name: "Evidence" });
    const card = aside.querySelector("[data-slot='measurement-card']")!;
    expect(card.getAttribute("data-entry")).toBe("E3");
    expect(card.getAttribute("aria-current")).toBe("true");
    expect(citation.getAttribute("data-lit")).toBe("true");
    expect(value.getAttribute("data-lit")).toBe("true");
  });

  it("no verified fault: no cited value row, the explanation still shown", async () => {
    const { container } = renderResult(RESULT_FIXTURES.noFaultNoObservation);
    const verdict = await findVerdict(container);
    expect(verdict.querySelector("[data-slot='cited-value']")).toBeNull();
    expect(within(verdict).queryAllByRole("button")).toHaveLength(0);
    expect(verdict.querySelector("[data-slot='verdict-explanation']")!.textContent).toBe(
      "No verified fault found in this swing. None of my three rules fired, so I have no drill to give you.",
    );
  });

  it("a possible fault only: no cited value row; no explanation → no paragraph", async () => {
    const { container } = renderResult(RESULT_FIXTURES.possibleFault);
    const verdict = await findVerdict(container);
    expect(verdict.querySelector("[data-slot='cited-value']")).toBeNull();
    expect(verdict.querySelector("[data-slot='verdict-explanation']")).toBeNull();
  });
});
