// Story 6.5: the route layer composes the chat slice into the thread's chat slot.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { EvidenceProvider } from "@/shared/evidence";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import { SwingWithChat } from "./SwingWithChat";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));

const ID = "3f2b8c1e-5d4a-4c7b-9e8f-0a1b2c3d4e5f";
let chatEnabled: boolean;
let fetchMock: ReturnType<typeof vi.fn>;

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });

beforeEach(() => {
  chatEnabled = true;
  fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/config") return json({ mock_mode: true, chat_enabled: chatEnabled, guide_steps: [] });
    if (url === `/api/analyses/${ID}`) return json({ ...RESULT_FIXTURES.earlyExtension, id: ID });
    if (url === `/api/analyses/${ID}/chat`) return json({ messages: [], suggested_prompts: [] });
    throw new Error(`unexpected ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderRoute() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <EvidenceProvider>
        <SwingWithChat analysisId={ID} />
      </EvidenceProvider>
    </QueryClientProvider>,
  );
}

describe("SwingWithChat", () => {
  it("puts the coach chat last in the result and adds the 'Ask the coach' chip aimed at the composer", async () => {
    const { container } = renderRoute();
    const composer = await screen.findByRole("textbox", { name: "Ask about this result…" });
    const view = container.querySelector("[data-slot='result-view']")!;
    expect(view.lastElementChild).toBe(container.querySelector("[data-slot='coach-chat']"));
    const chip = container.querySelector("[data-slot='jump-chip-ask']")!;
    expect(chip.getAttribute("data-target")).toBe(composer.id);
  });

  it("chat cut: no chat, no chip, no GET …/chat", async () => {
    chatEnabled = false;
    const { container } = renderRoute();
    await screen.findByText("Early extension", { selector: "[data-slot='verdict'] *" });
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(container.querySelector("[data-slot='coach-chat']")).toBeNull();
    expect(container.querySelector("[data-slot='jump-chip-ask']")).toBeNull();
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/chat"))).toBe(false);
  });
});
