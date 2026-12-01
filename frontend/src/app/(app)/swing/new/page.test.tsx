import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import NewSwingPage, { metadata } from "./page";

afterEach(cleanup);

describe("/swing/new placeholder", () => {
  it("shows the New swing title and one dashed Drop zone placeholder", () => {
    const { container } = render(<NewSwingPage />);
    expect(screen.getByRole("heading", { level: 1, name: "New swing" })).toBeTruthy();
    const boxes = container.querySelectorAll("[data-slot='placeholder']");
    expect(boxes).toHaveLength(1);
    expect(boxes[0].textContent).toBe("Drop zone");
    expect(boxes[0].querySelector("rect")?.getAttribute("stroke-dasharray")).toBe("5 4");
    expect(metadata.title).toBe("New swing · AIcoach");
  });
});
