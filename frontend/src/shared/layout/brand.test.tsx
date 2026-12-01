import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { CoachMark, Wordmark } from ".";

afterEach(cleanup);

describe("CoachMark", () => {
  it("is 28px by default, hidden from assistive tech and not focusable", () => {
    const { container } = render(<CoachMark />);
    const svg = container.querySelector("svg")!;
    expect(svg.getAttribute("width")).toBe("28");
    expect(svg.getAttribute("height")).toBe("28");
    expect(svg.getAttribute("viewBox")).toBe("0 0 26.4 26.4");
    expect(svg.getAttribute("aria-hidden")).toBe("true");
    expect(svg.getAttribute("focusable")).toBe("false");
    expect(svg.hasAttribute("tabindex")).toBe(false);
  });

  it("paints only with token classes (clay circle, on-clay flag and ground)", () => {
    const { container } = render(<CoachMark size={40} />);
    expect(container.querySelector("svg")!.getAttribute("width")).toBe("40");
    expect(container.querySelector("circle")!.getAttribute("class")).toBe("fill-clay");
    const [flag, ground] = Array.from(container.querySelectorAll("path"));
    expect(flag.getAttribute("class")).toBe("fill-on-clay stroke-on-clay");
    expect(ground.getAttribute("class")).toBe("fill-none stroke-on-clay");
    for (const el of Array.from(container.querySelectorAll("*"))) {
      expect(el.getAttribute("fill")).toBeNull();
      expect(el.getAttribute("stroke")).toBeNull();
    }
  });
});

describe("Wordmark", () => {
  it("has the accessible name AIcoach and a 26px mark", () => {
    const { container } = render(
      <h1>
        <Wordmark />
      </h1>,
    );
    expect(screen.getByRole("heading", { level: 1, name: "AIcoach" })).toBeTruthy();
    const svg = container.querySelector("svg")!;
    expect(svg.getAttribute("width")).toBe("26");
    expect(svg.getAttribute("aria-hidden")).toBe("true");
  });

  it("sets AI in clay italic and coach in ink", () => {
    render(<Wordmark />);
    expect(screen.getByText("AI").className.split(" ")).toEqual(expect.arrayContaining(["text-clay", "italic"]));
    expect(screen.getByText("coach").className).toBe("text-ink");
  });

  it("uses type-wordmark in the rail and type-wordmark-large on sign in, 26px mark at both", () => {
    const { container, rerender } = render(<Wordmark />);
    const root = () => container.firstElementChild as HTMLElement;
    expect(root().className.split(" ")).toContain("type-wordmark");
    expect(root().className.split(" ")).not.toContain("type-wordmark-large");
    rerender(<Wordmark size="signin" />);
    expect(root().className.split(" ")).toContain("type-wordmark-large");
    expect(root().className.split(" ")).not.toContain("type-wordmark");
    expect(container.querySelector("svg")!.getAttribute("width")).toBe("26");
  });
});
