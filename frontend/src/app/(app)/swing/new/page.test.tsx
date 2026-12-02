import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import NewSwingPage, { instant, metadata } from "./page";

afterEach(cleanup);

describe("/swing/new placeholder", () => {
  it("shows the New swing page header and one dashed Drop zone placeholder, no own <main>", () => {
    const { container } = render(<NewSwingPage />);
    const h1 = screen.getByRole("heading", { level: 1, name: "New swing" });
    expect(h1.closest("[data-slot='page-header']")).not.toBeNull();
    const boxes = container.querySelectorAll("[data-slot='placeholder']");
    expect(boxes).toHaveLength(1);
    expect(boxes[0].textContent).toBe("Drop zone");
    expect(boxes[0].querySelector("rect")?.getAttribute("stroke-dasharray")).toBe("5 4");
    expect(container.querySelector("main")).toBeNull();
    expect(metadata.title).toBe("New swing · AIcoach");
    expect(instant).toBe(false);
  });
});
