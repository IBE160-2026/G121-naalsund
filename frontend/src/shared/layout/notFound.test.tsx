import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/shared/api";

import { NotFoundView, notFoundOnApi404 } from ".";

const notFound = vi.fn();
vi.mock("next/navigation", () => ({ notFound: () => notFound() }));

beforeEach(() => notFound.mockReset());
afterEach(cleanup);

describe("NotFoundView", () => {
  it("says the one not-found line and links to the player's swings", () => {
    render(<NotFoundView />);
    expect(screen.getByRole("heading", { level: 1, name: "This analysis doesn't exist or isn't yours." })).toBeTruthy();
    const link = screen.getByRole("link", { name: "Go to your swings" });
    expect(link.getAttribute("href")).toBe("/library");
    expect(link.className.split(" ")).toContain("min-h-11");
  });

  it("shows nothing but the line and the link", () => {
    const { container } = render(<NotFoundView />);
    expect(container.textContent).toBe("This analysis doesn't exist or isn't yours.Go to your swings");
  });
});

describe("notFoundOnApi404", () => {
  it("calls notFound() for 404 not_found", () => {
    notFoundOnApi404(new ApiError(404, "not_found", "Not found."));
    expect(notFound).toHaveBeenCalledTimes(1);
  });

  it.each([
    new ApiError(404, "unknown_error", "x"),
    new ApiError(401, "not_authenticated", "x"),
    new ApiError(500, "internal_error", "x"),
    new TypeError("Failed to fetch"),
    undefined,
    { status: 404, code: "not_found" },
  ])("leaves %s to the caller", (error) => {
    notFoundOnApi404(error);
    expect(notFound).not.toHaveBeenCalled();
  });
});
