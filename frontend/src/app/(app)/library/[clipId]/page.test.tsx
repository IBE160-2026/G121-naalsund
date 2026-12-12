import { afterEach, describe, expect, it, vi } from "vitest";

import { ClipDetail } from "@/modules/library";

import ClipRoute, { instant, metadata } from "./page";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));

afterEach(() => {
  vi.unstubAllGlobals();
});

const route = (clipId: string) => ClipRoute({ params: Promise.resolve({ clipId }) });

describe("/library/[clipId]", () => {
  it("renders the clip detail for a UUID, lowercased", async () => {
    const element = await route("3F2B8C1E-5D4A-4C7B-9E8F-0A1B2C3D4E5F");
    expect(element.type).toBe(ClipDetail);
    expect(element.props).toEqual({ clipId: "3f2b8c1e-5d4a-4c7b-9e8f-0a1b2c3d4e5f" });
    expect(metadata.title).toBe("Swing clip · AIcoach");
    expect(instant).toBe(false);
  });

  it.each(["abc", "new", "00000000-0000-0000-0000-00000000000", "../me"])(
    "is not found for a malformed ID (%s), before any fetch",
    async (id) => {
      const fetchMock = vi.fn();
      vi.stubGlobal("fetch", fetchMock);
      await expect(route(id)).rejects.toThrow("NEXT_NOT_FOUND");
      expect(fetchMock).not.toHaveBeenCalled();
    },
  );
});
