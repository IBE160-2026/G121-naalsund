// `/guide/{slug}`: static params for the six slugs, a step for a known slug, notFound for any other.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import GuideStepRoute, { generateMetadata, generateStaticParams } from "./page";

const notFound = vi.fn(() => {
  throw new Error("NEXT_NOT_FOUND");
});
vi.mock("next/navigation", () => ({ notFound: () => notFound() }));

afterEach(() => {
  cleanup();
  notFound.mockClear();
});

const params = (slug: string) => ({ params: Promise.resolve({ slug }) });

describe("/guide/[slug]", () => {
  it("prerenders the six slugs in order", () => {
    expect(generateStaticParams()).toEqual(
      ["view", "position", "distance", "frame-rate", "framing", "one-swing-light"].map((slug) => ({ slug })),
    );
  });

  it("renders the step for a known slug, with its title", async () => {
    render(await GuideStepRoute(params("frame-rate")));
    expect(screen.getByText("Step 4 of 6", { selector: "p" })).toBeTruthy();
    expect(document.getElementById("frame-rate")).not.toBeNull();
    expect(notFound).not.toHaveBeenCalled();
    expect(await generateMetadata(params("frame-rate"))).toEqual({ title: "Step 4 · Filming guide · AIcoach" });
  });

  it.each(["sway", "View", "frame_rate"])("calls notFound for %s, never an empty step", async (slug) => {
    await expect(GuideStepRoute(params(slug))).rejects.toThrow("NEXT_NOT_FOUND");
    expect(notFound).toHaveBeenCalledTimes(1);
  });
});
