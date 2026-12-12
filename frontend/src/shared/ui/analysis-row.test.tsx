import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import type { AnalysisListRow } from "@/shared/api";

import { ANALYSIS_ROW_COPY, AnalysisRow, AnalysisRowPlaceholders, analysisDate } from ".";

const YEAR = new Date().getFullYear();
const THIS_YEAR = `${YEAR}-11-09T12:00:00Z`;

function row(overrides: Partial<AnalysisListRow> = {}): AnalysisListRow {
  return {
    analysis_id: "a-1",
    clip_id: "c-1",
    created_at: THIS_YEAR,
    status: "result",
    main_finding_label: "Early extension",
    band: "high",
    ...overrides,
  };
}

afterEach(cleanup);

const title = (container: HTMLElement) => container.querySelector(".type-row-title")?.textContent;
const meta = (container: HTMLElement) => container.querySelector("[data-slot='analysis-clip']")?.textContent;

describe("analysisDate", () => {
  it("is '9 Nov' this year and '2 Mar 2024' another year", () => {
    expect(analysisDate(THIS_YEAR)).toBe("9 Nov");
    expect(analysisDate("2024-03-02T12:00:00Z")).toBe("2 Mar 2024");
  });
});

describe("AnalysisRow", () => {
  it("a result: 'date · label', the band as word + bars, and 'clip in swing library'", () => {
    const { container } = render(<AnalysisRow row={row()} />);
    expect(title(container)).toBe("9 Nov · Early extension");
    const band = container.querySelector("[data-slot='confidence-band']")!;
    expect(band.getAttribute("data-level")).toBe("high");
    expect(band.textContent).toBe("confidence: high");
    expect(band.querySelectorAll("[data-lit]")).toHaveLength(3);
    expect(meta(container)).toBe(ANALYSIS_ROW_COPY.clipInLibrary);
  });

  it("a deleted clip reads 'clip deleted'", () => {
    const { container } = render(<AnalysisRow row={row({ clip_id: null, band: "medium" })} />);
    expect(meta(container)).toBe("clip deleted");
    expect(container.querySelector("[data-slot='confidence-band']")?.getAttribute("data-level")).toBe("medium");
  });

  it.each([
    ["queued", "9 Nov · Analysing…"],
    ["running", "9 Nov · Analysing…"],
    ["rejection", "9 Nov · Cannot analyse"],
    ["failed", "9 Nov · Not analysed"],
  ] as const)("%s: '%s' and no band, even if a band were sent", (status, expected) => {
    const { container } = render(<AnalysisRow row={row({ status, main_finding_label: null, band: "low" })} />);
    expect(title(container)).toBe(expected);
    expect(container.querySelector("[data-slot='confidence-band']")).toBeNull();
  });

  it("a result without a label or band shows only the date", () => {
    const { container } = render(<AnalysisRow row={row({ main_finding_label: null, band: null })} />);
    expect(title(container)).toBe("9 Nov");
    expect(container.querySelector("[data-slot='confidence-band']")).toBeNull();
  });

  it("with href the whole row is one link (≥ 56px tall, full width) with a chevron and nothing interactive inside", () => {
    const { container } = render(<AnalysisRow row={row()} href="/swing/a-1" />);
    const link = screen.getByRole("link");
    expect(link.getAttribute("href")).toBe("/swing/a-1");
    expect(link.className).toContain("min-h-14");
    expect(link.className).toContain("flex-1");
    expect(link.textContent).toContain("9 Nov · Early extension");
    expect(link.querySelector("svg.lucide-chevron-right")).toBeTruthy();
    expect(link.querySelectorAll("a, button, input")).toHaveLength(0);
    expect(container.querySelectorAll("button")).toHaveLength(0);
  });

  it("a control sits beside the link inside the same card, never inside the link", () => {
    const { container } = render(
      <AnalysisRow row={row()} href="/swing/a-1" control={<input type="checkbox" aria-label="Tick" />} />,
    );
    const link = screen.getByRole("link");
    const tick = screen.getByRole("checkbox", { name: "Tick" });
    expect(link.contains(tick)).toBe(false);
    expect(link.querySelectorAll("a, button, input")).toHaveLength(0);
    const card = container.querySelector<HTMLElement>("[data-slot='analysis-row']")!;
    expect(card.contains(tick)).toBe(true);
    expect(link.nextElementSibling?.contains(tick)).toBe(true);
  });

  it("without href: no link, no chevron, the action at the end and the hint under the row", () => {
    const { container } = render(
      <AnalysisRow row={row()} action={<button type="button">Act</button>} hint={<p>Hint line</p>} />,
    );
    expect(screen.queryByRole("link")).toBeNull();
    expect(container.querySelector("svg.lucide-chevron-right")).toBeNull();
    const card = container.querySelector<HTMLElement>("[data-slot='analysis-row']")!;
    expect(within(card).getByRole("button", { name: "Act" })).toBeTruthy();
    expect(card.lastElementChild?.textContent).toBe("Hint line");
  });
});

describe("AnalysisRowPlaceholders", () => {
  it("dashed rows, aria-busy, never a spinner", () => {
    const { container } = render(<AnalysisRowPlaceholders count={2} />);
    const list = container.querySelector("[data-slot='analyses-loading']")!;
    expect(list.getAttribute("aria-busy")).toBe("true");
    expect(list.querySelectorAll("li")).toHaveLength(2);
    for (const box of Array.from(list.querySelectorAll("[data-slot='placeholder']"))) {
      expect(box.querySelector("rect")?.getAttribute("stroke-dasharray")).toBe("5 4");
    }
    expect(screen.queryByRole("progressbar")).toBeNull();
  });
});
