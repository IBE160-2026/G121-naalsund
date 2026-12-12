import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type CompareOut, type MeasurementItem, setUnauthorizedHandler } from "@/shared/api";

import { ComparePage } from ".";

const notFound = vi.fn();
let search = "a=a-new&b=a-old";
vi.mock("next/navigation", () => ({
  notFound: () => notFound(),
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  usePathname: () => "/history/compare",
  useSearchParams: () => new URLSearchParams(search),
}));

const YEAR = new Date().getFullYear();

function item(overrides: Partial<MeasurementItem>): MeasurementItem {
  return {
    key: "hip_toward_ball",
    label: "Hip toward the ball",
    value: 0.071,
    unit: "body_height_ratio",
    display: "7.1% of body height",
    band: "high",
    thresholds: { potential: { value: 0.03, display: "3% of body height" }, fault: { value: 0.05, display: "5% of body height" } },
    ruler: null,
    ...overrides,
  } as MeasurementItem;
}

const BODY: CompareOut = {
  older: { analysis_id: "a-old", created_at: `${YEAR}-11-09T12:00:00Z`, main_finding_label: "Early extension", clip_deleted: false },
  newer: { analysis_id: "a-new", created_at: `${YEAR}-11-12T12:00:00Z`, main_finding_label: "No verified fault found", clip_deleted: true },
  measurements: [
    {
      key: "hip_toward_ball",
      older: item({}),
      newer: item({ display: "2.04% of body height", band: "low", value: 0.0204 }),
      bands_differ: true,
    },
    {
      key: "posture_angle_change",
      older: item({ key: "posture_angle_change", label: "Posture angle change", display: "11°", unit: "deg", band: "medium" }),
      newer: item({ key: "posture_angle_change", label: "Posture angle change", display: "4°", unit: "deg", band: "high" }),
      bands_differ: true,
    },
  ],
} as CompareOut;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number, message = `server ${code}`) => json({ error: { code, message } }, status);

type Reply = Response | Promise<Response>;
let configReply: () => Reply;
let compareReply: () => Reply;
let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  notFound.mockClear();
  search = "a=a-new&b=a-old";
  setUnauthorizedHandler(vi.fn());
  configReply = () => json({ mock_mode: true, chat_enabled: true, history_enabled: true });
  compareReply = () => json(BODY);
  fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/config") return configReply();
    if (url.startsWith("/api/analyses/compare")) return compareReply();
    throw new Error(`unexpected ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  setUnauthorizedHandler(null);
});

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ComparePage />
    </QueryClientProvider>,
  );
}

const compareUrls = () => fetchMock.mock.calls.map(([url]) => url as string).filter((u) => u.startsWith("/api/analyses/compare"));

describe("ComparePage", () => {
  it("asks the server with the URL's a and b; the title is 'Compare analyses'", async () => {
    renderPage();
    await screen.findByText("Hip toward the ball");
    expect(compareUrls()[0]).toBe("/api/analyses/compare?a=a-new&b=a-old");
    expect(screen.getByRole("heading", { level: 1, name: "Compare analyses" })).toBeTruthy();
  });

  it("older on the left: both side headers link to /swing/[id] with 'date · finding', 'clip deleted' meta when so", async () => {
    const { container } = renderPage();
    await screen.findByText("Hip toward the ball");
    const sides = Array.from(container.querySelectorAll<HTMLElement>("[data-slot='compare-side']"));
    expect(sides).toHaveLength(2);
    const [left, right] = sides.map((s) => within(s).getByRole("link"));
    expect(left.textContent).toBe("9 Nov · Early extension");
    expect(left.getAttribute("href")).toBe("/swing/a-old");
    expect(right.textContent).toBe("12 Nov · No verified fault found");
    expect(right.getAttribute("href")).toBe("/swing/a-new");
    expect(within(sides[0]).queryByText("clip deleted")).toBeNull();
    expect(within(sides[1]).getByText("clip deleted")).toBeTruthy();
    expect(container.querySelector("[data-slot='compare-sides']")!.className).toContain("grid-cols-2");
  });

  it("each measurement: label once, both display strings verbatim in teal mono, each with its band as word + bars (SM-12)", async () => {
    const { container } = renderPage();
    await screen.findByText("Hip toward the ball");
    const entries = Array.from(container.querySelectorAll<HTMLElement>("[data-slot='compare-measurement']"));
    expect(entries).toHaveLength(2);
    expect(screen.getAllByText("Hip toward the ball")).toHaveLength(1);

    const displays = (el: HTMLElement) =>
      Array.from(el.querySelectorAll("[data-slot='measurement-display']")).map((d) => d.textContent);
    expect(displays(entries[0])).toEqual(["7.1% of body height", "2.04% of body height"]);
    expect(displays(entries[1])).toEqual(["11°", "4°"]);
    for (const d of Array.from(container.querySelectorAll("[data-slot='measurement-display']"))) {
      expect(d.className).toContain("text-evidence-teal");
    }
    const bands = (el: HTMLElement) => Array.from(el.querySelectorAll("[data-slot='confidence-band']"));
    expect(bands(entries[0]).map((b) => b.textContent)).toEqual(["confidence: high", "confidence: low"]);
    expect(bands(entries[0]).map((b) => b.querySelectorAll("[data-lit='true']").length)).toEqual([3, 1]);
    expect(bands(entries[1]).map((b) => b.textContent)).toEqual(["confidence: medium", "confidence: high"]);
    // Two side-by-side columns that may shrink (no horizontal scroll at 375px).
    const grid = entries[0].querySelector("[data-slot='compare-cell']")!.parentElement!;
    expect(grid.className).toContain("grid-cols-2");
    for (const col of Array.from(grid.children)) expect(col.className).toContain("min-w-0");
    // Each value cell first names its side (the column header text) for a screen reader.
    const cellNames = Array.from(grid.querySelectorAll(".sr-only")).map((s) => s.textContent);
    expect(cellNames).toHaveLength(2);
    const headers = Array.from(container.querySelectorAll("[data-slot='compare-side'] a")).map((a) => a.textContent);
    expect(cellNames).toEqual(headers);
    // No delta, percentage change, arrow or "better" claim.
    expect(container.textContent).not.toMatch(/better|worse|improv|→|↑|↓|Δ/i);
  });

  it("a bands_differ row: one static warning line with the response's band words, older first, referenced by the value group (Story 7.3)", async () => {
    const { container } = renderPage();
    await screen.findByText("Hip toward the ball");
    const entries = Array.from(container.querySelectorAll<HTMLElement>("[data-slot='compare-measurement']"));
    const expected = [
      "Different confidence (high vs low) — this difference may be noise, not a change.",
      "Different confidence (medium vs high) — this difference may be noise, not a change.",
    ];
    entries.forEach((entry, i) => {
      const warnings = entry.querySelectorAll<HTMLElement>("[data-slot='inline-message']");
      expect(warnings).toHaveLength(1);
      const warning = warnings[0];
      expect(warning.textContent).toBe(`!${expected[i]}`);
      expect(warning.getAttribute("data-variant")).toBe("warning");
      expect(warning.getAttribute("role")).toBeNull();
      const mark = warning.querySelector("[data-slot='inline-message-mark']")!;
      expect(mark.textContent).toBe("!");
      expect(mark.className).toContain("text-confidence-medium");
      expect(warning.className).toContain("text-ink");
      expect(warning.id).toBeTruthy();

      const group = within(entry).getByRole("group");
      expect(group.getAttribute("aria-describedby")).toBe(warning.id);
      const label = document.getElementById(group.getAttribute("aria-labelledby")!)!;
      expect(label.textContent).toBe(i === 0 ? "Hip toward the ball" : "Posture angle change");
      // The bands still show on both sides as word + bars.
      expect(group.querySelectorAll("[data-slot='confidence-band']")).toHaveLength(2);
    });
    expect(new Set(entries.map((e) => e.querySelector("[data-slot='inline-message']")!.id)).size).toBe(2);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(container.textContent).not.toMatch(/better|worse|improv/i);
  });

  it("a bands_differ: false row has no warning and no aria-describedby, even with different bands (the flag is used as given)", async () => {
    compareReply = () =>
      json({
        ...BODY,
        measurements: [
          { key: "hip_toward_ball", older: item({}), newer: item({ display: "6%", band: "high" }), bands_differ: false },
          {
            key: "posture_angle_change",
            older: item({ key: "posture_angle_change", label: "Posture angle change", display: "11°", band: "medium" }),
            newer: item({ key: "posture_angle_change", label: "Posture angle change", display: "4°", band: "high" }),
            bands_differ: false,
          },
        ],
      });
    const { container } = renderPage();
    await screen.findByText("Hip toward the ball");
    expect(container.querySelector("[data-slot='inline-message']")).toBeNull();
    expect(container.textContent).not.toContain("Different confidence");
    const groups = screen.getAllByRole("group");
    expect(groups).toHaveLength(2);
    for (const group of groups) {
      expect(group.hasAttribute("aria-describedby")).toBe(false);
    }
    const bands = (g: HTMLElement) => Array.from(g.querySelectorAll("[data-slot='confidence-band']")).map((b) => b.textContent);
    expect(bands(groups[0])).toEqual(["confidence: high", "confidence: high"]);
    expect(bands(groups[1])).toEqual(["confidence: medium", "confidence: high"]);
  });

  it("mixed rows: the warning and aria-describedby sit only on the bands_differ: true row", async () => {
    compareReply = () =>
      json({
        ...BODY,
        measurements: [
          { key: "hip_toward_ball", older: item({}), newer: item({ display: "6%", band: "high" }), bands_differ: false },
          {
            key: "posture_angle_change",
            older: item({ key: "posture_angle_change", label: "Posture angle change", display: "11°", band: "medium" }),
            newer: item({ key: "posture_angle_change", label: "Posture angle change", display: "4°", band: "high" }),
            bands_differ: true,
          },
        ],
      });
    const { container } = renderPage();
    await screen.findByText("Hip toward the ball");
    const entries = Array.from(container.querySelectorAll<HTMLElement>("[data-slot='compare-measurement']"));
    expect(entries[0].querySelector("[data-slot='inline-message']")).toBeNull();
    expect(within(entries[0]).getByRole("group").hasAttribute("aria-describedby")).toBe(false);
    const warning = entries[1].querySelector<HTMLElement>("[data-slot='inline-message']")!;
    expect(warning.textContent).toBe("!Different confidence (medium vs high) — this difference may be noise, not a change.");
    expect(within(entries[1]).getByRole("group").getAttribute("aria-describedby")).toBe(warning.id);
  });

  it("no common measurement: the empty line and no columns", async () => {
    compareReply = () => json({ ...BODY, measurements: [] });
    const { container } = renderPage();
    expect(await screen.findByText("These two analyses have no measurement in common.")).toBeTruthy();
    expect(container.querySelector("[data-slot='compare-measurement']")).toBeNull();
    expect(container.querySelector("[data-slot='inline-message']")).toBeNull();
  });

  it.each([
    ["flag off in config", () => json({ mock_mode: true, history_enabled: false }), () => json(BODY)],
    ["feature_disabled from the API", () => json({ mock_mode: true, history_enabled: true }), () => envelope("feature_disabled", 404)],
    ["not_found from the API", () => json({ mock_mode: true, history_enabled: true }), () => envelope("not_found", 404)],
  ])("%s: the not-found view", async (_, config, compare) => {
    configReply = config;
    compareReply = compare;
    renderPage();
    await vi.waitFor(() => expect(notFound).toHaveBeenCalled());
  });

  it.each([
    ["compare_not_available", 409, "You can compare two analyses once both have a result.", "You can compare two analyses once both have a result."],
    ["result_outdated", 409, "This result was made by an older version of AIcoach and can't be shown.", "This result was made by an older version of AIcoach and can't be shown."],
    ["compare_same_analysis", 422, "Choose two different analyses to compare.", "Choose two different analyses to compare."],
    ["validation_error", 422, "The request is not valid.", "Choose two analyses to compare."],
  ])("%s (%i): one inline line and 'Back to your analyses'", async (code, status, message, shown) => {
    compareReply = () => envelope(code, status, message);
    renderPage();
    expect(await screen.findByText(shown)).toBeTruthy();
    const back = screen.getByRole("link", { name: "Back to your analyses" });
    expect(back.getAttribute("href")).toBe("/history");
    expect(notFound).not.toHaveBeenCalled();
  });

  it("a missing b still asks the server (which answers validation_error)", async () => {
    search = "a=a-new";
    compareReply = () => envelope("validation_error", 422);
    renderPage();
    expect(await screen.findByText("Choose two analyses to compare.")).toBeTruthy();
    expect(compareUrls()[0]).toBe("/api/analyses/compare?a=a-new");
  });

  it("a load failure shows the shared line and Try again refetches", async () => {
    let calls = 0;
    compareReply = () => (++calls === 1 ? envelope("internal_error", 500) : json(BODY));
    const user = userEvent.setup();
    renderPage();
    expect(await screen.findByText("Couldn't load this. Try again.")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Hip toward the ball")).toBeTruthy();
    expect(calls).toBe(2);
  });
});
