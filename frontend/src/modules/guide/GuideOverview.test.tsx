// `/guide` overview and the step page (UX-DR37, UX-DR43, AR-28).
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { GuideOverview, GuideStepPage, GUIDE_STEPS } from ".";

afterEach(cleanup);

const classesOf = (el: Element) => el.getAttribute("class")?.split(/\s+/) ?? [];
const primaries = (root: HTMLElement) => Array.from(root.querySelectorAll("a, button")).filter((el) => classesOf(el).includes("bg-clay"));

describe("GuideOverview", () => {
  it("shows the title, meta, six numbered row links in order, the right-handed line and the CTA", () => {
    const { container } = render(<GuideOverview />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Film a readable swing");
    expect(screen.getByText("6 steps · about a minute to read")).toBeTruthy();
    const list = screen.getByRole("list");
    expect(list.tagName).toBe("OL");
    const rows = within(list).getAllByRole("link");
    expect(rows.map((a) => [a.getAttribute("href"), a.id])).toEqual(GUIDE_STEPS.map((s) => [`/guide/${s}`, s]));
    expect(rows.map((a) => a.textContent)).toEqual([
      "1Down the line only",
      "2Phone at hand height, level",
      "32.4–3.7 m away, stable",
      "4120 fps recommended",
      "5Whole body + club in frame",
      "6One swing per clip, in good light",
    ]);
    for (const row of rows) {
      expect(classesOf(row)).toContain("min-h-11");
      const circle = row.querySelector("[data-slot='step-number']") as HTMLElement;
      expect(classesOf(circle)).toEqual(expect.arrayContaining(["bg-paper-2", "rounded-full"]));
      expect(row.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
    }
    const meta = screen.getByText("AIcoach reads right-handed swings for now.");
    expect(classesOf(meta)).toEqual(expect.arrayContaining(["type-mono-meta", "text-ink-2"]));
    const cta = screen.getByRole("link", { name: "I'm ready to film" });
    expect(cta.getAttribute("href")).toBe("/swing/new");
    expect(classesOf(cta)).toEqual(expect.arrayContaining(["bg-clay", "w-full"]));
    expect(primaries(container)).toEqual([cta]);
  });
});

describe("GuideStepPage", () => {
  const actions = () => {
    const back = screen.getByRole("link", { name: "Back" });
    const next = screen.getByRole("link", { name: /Next step|I'm ready to film/ });
    return { back: back.getAttribute("href"), next: next.getAttribute("href"), nextLabel: next.textContent };
  };

  it("renders step 3: label, headline, diagram, reason, dots, Back/Next, id = slug, one primary", () => {
    const { container } = render(<GuideStepPage slug="distance" />);
    const root = container.firstElementChild as HTMLElement;
    expect(root.id).toBe("distance");
    const label = screen.getByText("Step 3 of 6", { selector: "p" });
    expect(classesOf(label)).toEqual(expect.arrayContaining(["type-label-strong", "text-clay"]));
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("2.4–3.7 m away, stable");
    const diagram = screen.getByRole("img", { name: /Top-down placement/ });
    expect(diagram.tagName.toLowerCase()).toBe("svg");
    expect(diagram.getAttribute("viewBox")).toBeTruthy();
    expect(diagram.getAttribute("width")).toBeNull();
    expect(classesOf(diagram)).toEqual(expect.arrayContaining(["h-auto", "w-full"]));
    expect(diagram.textContent).toContain("2.4–3.7 m · 8–12 ft");
    expect(diagram.textContent).toContain("target");
    const teal = Array.from(diagram.querySelectorAll("[class*='evidence-teal']"));
    expect(teal.map((el) => el.textContent)).toEqual(["2.4–3.7 m · 8–12 ft"]);
    expect(screen.getByText(/Closer cuts off the club/).className).toContain("text-ink-2");
    const dots = container.querySelector("[data-slot='step-dots']") as HTMLElement;
    expect(dots.getAttribute("aria-hidden")).toBe("true");
    expect(dots.getAttribute("role")).toBeNull();
    expect(dots.getAttribute("aria-label")).toBeNull();
    const spans = Array.from(dots.querySelectorAll("span"));
    expect(spans).toHaveLength(6);
    expect(spans.map((s) => classesOf(s).includes("bg-clay"))).toEqual([false, false, true, false, false, false]);
    for (const s of spans) {
      expect(classesOf(s)).toEqual(expect.arrayContaining(["size-2", "rounded-full"]));
      expect(s.getAttribute("aria-hidden")).toBe("true");
    }
    expect(actions()).toEqual({ back: "/guide/position", next: "/guide/frame-rate", nextLabel: "Next step" });
    expect(primaries(container)).toHaveLength(1);
  });

  it("step 1 goes back to the overview", () => {
    render(<GuideStepPage slug="view" />);
    expect(actions()).toEqual({ back: "/guide", next: "/guide/position", nextLabel: "Next step" });
  });

  it("step 4 sits between distance and framing", () => {
    render(<GuideStepPage slug="frame-rate" />);
    expect(screen.getByText("Step 4 of 6", { selector: "p" })).toBeTruthy();
    expect(actions()).toEqual({ back: "/guide/distance", next: "/guide/framing", nextLabel: "Next step" });
  });

  it("step 6's primary reads I'm ready to film and goes to New swing", () => {
    const { container } = render(<GuideStepPage slug="one-swing-light" />);
    expect(actions()).toEqual({ back: "/guide/framing", next: "/swing/new", nextLabel: "I'm ready to film" });
    expect(primaries(container)).toHaveLength(1);
    expect((container.firstElementChild as HTMLElement).id).toBe("one-swing-light");
  });
});
