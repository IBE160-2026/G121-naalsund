import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type AnalysisView, type StepProgress, queryKeys } from "@/shared/api";
import { EvidencePanel, EvidenceProvider } from "@/shared/evidence";
import { ShellHeaderProvider, useShellHeader } from "@/shared/layout";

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
let fetchMock: ReturnType<typeof vi.fn>;
const calls = () => fetchMock.mock.calls.filter(([url]) => url === URL_).length;

beforeEach(() => {
  notFound.mockReset();
  replies = [];
  fallback = () => json(QUEUED);
  fetchMock = vi.fn(async (url: string) => {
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

  it("registers no Evidence before the analysis has loaded", () => {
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
    expect(container.querySelector("aside")).toBeNull();
    expect(container.querySelector("[data-slot='evidence-chip']")).toBeNull();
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
