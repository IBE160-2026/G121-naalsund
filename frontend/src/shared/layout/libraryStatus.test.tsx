// Story 4.7: the library status in a result or rejection header.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { LibraryStatus } from ".";

afterEach(cleanup);

describe("LibraryStatus", () => {
  it("links the whole line to the clip detail, plain ink-2 label text with a 44px hit area", () => {
    const { container } = render(<LibraryStatus clipId="c1" />);
    const link = screen.getByRole("link", { name: "In your swing library ›" });
    expect(link.getAttribute("href")).toBe("/library/c1");
    expect(link.className).toContain("type-label");
    expect(link.className).toContain("text-ink-2");
    expect(link.className).toContain("min-h-11");
    expect(link.className).not.toMatch(/\bborder\b|rounded-full|\bbg-/);
    expect(container.textContent).not.toMatch(/saved/i);
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("a deleted clip reads 'Clip deleted' as plain text, not a link", () => {
    const { container } = render(<LibraryStatus clipId={null} />);
    expect(screen.getByText("Clip deleted").tagName).toBe("P");
    expect(screen.queryByRole("link")).toBeNull();
    expect(container.textContent).not.toMatch(/saved/i);
  });
});
