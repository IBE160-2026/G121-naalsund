// Story 6.5: the coach chat in the result thread, composed like the route layer does it (the
// upload slice's thread with the chat in its slot), against a mocked fetch (mock data only).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AnalysisView, ChatMessage } from "@/shared/api";
import { EvidenceProvider } from "@/shared/evidence";
import { SwingThread } from "@/modules/upload";
import { RESULT_FIXTURES } from "@/test/fixtures/results";

import { CHAT_COMPOSER_ID, CoachChat, useChatEnabled } from ".";

const ID = "3f2b8c1e-5d4a-4c7b-9e8f-0a1b2c3d4e5f";
const ANALYSIS_URL = `/api/analyses/${ID}`;
const CHAT_URL = `${ANALYSIS_URL}/chat`;

const RESULT: AnalysisView = { ...structuredClone(RESULT_FIXTURES.earlyExtension), id: ID };
const NO_FAULT: AnalysisView = { ...structuredClone(RESULT_FIXTURES.noFaultNoObservation), id: ID };
const NOT_READY = (status: "queued" | "running" | "failed"): AnalysisView => ({
  ...structuredClone(RESULT_FIXTURES.earlyExtension),
  id: ID,
  status,
  result: null,
  finished_at: status === "failed" ? RESULT.finished_at : null,
});
const REJECTION: AnalysisView = {
  ...structuredClone(RESULT_FIXTURES.earlyExtension),
  id: ID,
  status: "rejection",
  result: { ...structuredClone(RESULT_FIXTURES.earlyExtension.result!), reasons: [] },
};

/** The Story 6.2 mock answer's shape (`rules.yaml` coach.mock_answers), as the API returns it. */
const MOCK_ANSWER =
  "Film the same swing again after a few sessions of the Chair drill and compare the measurement at [E3]. If the number moves back inside the limit, the drill is working.";

let seq = 0;
function message(role: "player" | "coach", text: string, at: string): ChatMessage {
  seq += 1;
  return {
    id: `00000000-0000-4000-8000-${String(seq).padStart(12, "0")}`,
    role,
    text,
    created_at: at,
    kind: role === "coach" ? "answer" : null,
    refusal_class: null,
    source: role === "coach" ? "mock" : null,
    based_on: [],
  };
}

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number, message = code) => json({ error: { code, message } }, status);

type Reply = () => Response | Error | Promise<Response | Error>;
let config: Record<string, unknown>;
let analysisReplies: Reply[];
let analysisFallback: Reply;
let historyReply: Reply;
let postReplies: Reply[];
let fetchMock: ReturnType<typeof vi.fn>;

const settle = async (reply: Reply) => {
  const out = await reply();
  if (out instanceof Error) throw out;
  return out;
};

const chatGets = () => fetchMock.mock.calls.filter(([url, init]) => url === CHAT_URL && (init?.method ?? "GET") === "GET");
const chatPosts = () => fetchMock.mock.calls.filter(([url, init]) => url === CHAT_URL && init?.method === "POST");
const postedQuestion = (i: number) => JSON.parse(chatPosts()[i][1].body as string).question;

beforeEach(() => {
  seq = 0;
  config = { mock_mode: true, chat_enabled: true, guide_steps: [] };
  analysisReplies = [];
  analysisFallback = () => json(RESULT);
  historyReply = () => json({ messages: [] });
  postReplies = [];
  fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/config") return json(config);
    if (url === ANALYSIS_URL) return settle(analysisReplies.shift() ?? analysisFallback);
    if (url === CHAT_URL && init?.method === "POST") {
      return settle(postReplies.shift() ?? (() => new Error("no POST reply queued")));
    }
    if (url === CHAT_URL) return settle(historyReply);
    throw new Error(`unexpected ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      matches: !query.includes("prefers-reduced-motion") && !query.includes("1344"),
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    })),
  );
  if (typeof Element.prototype.scrollIntoView !== "function") Element.prototype.scrollIntoView = () => {};
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** The route layer's composition (`SwingWithChat`), rebuilt here: a slice test cannot import src/app. */
function Composed() {
  const enabled = useChatEnabled();
  return (
    <SwingThread
      analysisId={ID}
      renderChat={(status) => <CoachChat analysisId={ID} status={status} />}
      askCoachTarget={enabled ? CHAT_COMPOSER_ID : undefined}
    />
  );
}

let lastClient: QueryClient;

function renderChat() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  lastClient = client;
  return render(
    <QueryClientProvider client={client}>
      <EvidenceProvider>
        <Composed />
      </EvidenceProvider>
    </QueryClientProvider>,
  );
}

const chat = () => document.querySelector<HTMLElement>("[data-slot='coach-chat']");
const composer = () => screen.getByRole("textbox", { name: "Ask about this result…" }) as HTMLTextAreaElement;
const sendButton = () => screen.getByRole("button", { name: "Send" }) as HTMLButtonElement;
const groundingNote = () => document.querySelector<HTMLElement>("[data-slot='grounding-note']");
const chatAnnouncer = () => within(chat()!).getByRole("status");
const askChip = () => document.querySelector<HTMLElement>("[data-slot='jump-chip-ask']");

async function findComposer() {
  return (await screen.findByRole("textbox", { name: "Ask about this result…" })) as HTMLTextAreaElement;
}

/** A deferred reply: the POST stays open until `resolve` is called. */
function deferred() {
  let resolve!: (r: Response | Error) => void;
  const promise = new Promise<Response | Error>((r) => {
    resolve = r;
  });
  return { reply: () => promise, resolve };
}

async function flush() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
}

describe("CoachChat on a result", () => {
  it("shows the live composer and the grounding note at the end of the result, and the chip last", async () => {
    const { container } = renderChat();
    const area = await findComposer();
    const view = container.querySelector<HTMLElement>("[data-slot='result-view']")!;
    expect(view.lastElementChild).toBe(chat());
    expect(chat()!.getAttribute("aria-label")).toBe("Chat with the coach");
    expect(area.id).toBe(CHAT_COMPOSER_ID);
    expect(area.getAttribute("placeholder")).toBe("Ask about this result…");
    const pill = container.querySelector<HTMLElement>("[data-slot='composer']")!;
    expect(pill.className).toContain("bg-card");
    expect(pill.className).toContain("border-ink");
    expect(pill.className).toContain("rounded-full");
    expect(pill.className).toContain("min-h-[56px]");
    expect(sendButton().className).toContain("bg-clay");
    expect(sendButton().className).toContain("size-9");
    // The grounding note: lock icon, long text from 768px, short text below; no close control.
    const note = groundingNote()!;
    expect(note.querySelector("svg[aria-hidden='true']")).not.toBeNull();
    const [long, short] = Array.from(note.querySelectorAll("span"));
    expect(long.textContent).toBe("Answers are based only on this analysis — no new faults, numbers or drills.");
    expect(long.className).toContain("max-md:hidden");
    expect(short.textContent).toBe("Answers are based only on this analysis.");
    expect(short.className).toContain("md:hidden");
    expect(note.querySelector("button")).toBeNull();
    // The chip comes last in the jump bar.
    const chips = Array.from(container.querySelectorAll("[data-slot='jump-chips'] button")).map((b) => b.textContent);
    expect(chips.at(-1)).toBe("Ask the coach");
    // No spinner anywhere.
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("Enter sends: player message, cleared and disabled composer, typing dots without text; then the coach answer with [n] citations, announced", async () => {
    const user = userEvent.setup();
    const pending = deferred();
    postReplies = [pending.reply];
    renderChat();
    const area = await findComposer();
    await user.type(area, "How do I know the drill is working?{Enter}");

    expect(postedQuestion(0)).toBe("How do I know the drill is working?");
    expect(chatPosts()[0][1].headers["X-Requested-With"]).toBe("aicoach");
    const player = within(chat()!).getByText("How do I know the drill is working?");
    const playerRoot = player.closest("[data-slot='player-message']")!;
    expect(playerRoot.className).toContain("items-end");
    expect(within(playerRoot as HTMLElement).getByText(/^You · \d\d:\d\d$/)).toBeTruthy();
    expect(area.value).toBe("");
    expect(area.readOnly).toBe(true);
    expect(area.getAttribute("aria-disabled")).toBe("true");
    expect(sendButton().disabled).toBe(true);
    const typing = chat()!.querySelector<HTMLElement>("[data-slot='typing-indicator']")!;
    expect(typing.querySelector("[data-slot='typing-dots']")).not.toBeNull();
    expect(typing.textContent).toBe("");
    expect(chatAnnouncer().textContent).toBe("");

    const at = new Date(2026, 11, 7, 9, 5).toISOString();
    await act(async () =>
      pending.resolve(
        json(
          {
            question: message("player", "How do I know the drill is working?", at),
            answer: message("coach", MOCK_ANSWER, new Date(2026, 11, 7, 9, 6).toISOString()),
          },
          201,
        ),
      ),
    );
    await flush();
    const coach = chat()!.querySelector<HTMLElement>("[data-slot='coach-message']")!;
    // The italic clay name is the `type-coach-name` token (shared CoachMessage).
    expect(within(coach).getByText("Coach").className).toContain("type-coach-name");
    expect(within(coach).getByText("09:06")).toBeTruthy();
    expect(coach.querySelector("[data-slot='coach-message-body']")!.className).toContain("type-coach-body");
    const citation = within(coach).getByRole("button", { name: /^Evidence 3, hip movement toward the ball/ });
    expect(citation.textContent).toBe("[3]");
    expect(chat()!.textContent).not.toContain("[E3]");
    expect(chat()!.querySelector("[data-slot='typing-indicator']")).toBeNull();
    // The stored question replaces the optimistic one: exactly one player message.
    expect(chat()!.querySelectorAll("[data-slot='player-message']")).toHaveLength(1);
    expect(chatAnnouncer().getAttribute("aria-live")).toBe("polite");
    expect(chatAnnouncer().textContent).toBe(MOCK_ANSWER.replace("[E3]", "[3]"));
    expect(composer().readOnly).toBe(false);
  });

  it("Shift+Enter adds a line and sends nothing", async () => {
    const user = userEvent.setup();
    renderChat();
    const area = await findComposer();
    await user.type(area, "First{Shift>}{Enter}{/Shift}Second");
    expect(area.value).toBe("First\nSecond");
    expect(chatPosts()).toHaveLength(0);
  });

  it.each(["", "   "])("empty or whitespace (%j) is not sendable: the button is disabled and Enter sends nothing", async (text) => {
    const user = userEvent.setup();
    renderChat();
    const area = await findComposer();
    if (text) await user.type(area, text);
    expect(sendButton().disabled).toBe(true);
    await user.type(area, "{Enter}");
    expect(chatPosts()).toHaveLength(0);
  });

  it("the send button sends too", async () => {
    const user = userEvent.setup();
    postReplies = [() => new Promise(() => {})];
    renderChat();
    const area = await findComposer();
    await user.type(area, "Why?");
    expect(sendButton().disabled).toBe(false);
    await user.click(sendButton());
    expect(postedQuestion(0)).toBe("Why?");
    // The disabled button does not take the focus with it.
    expect(document.activeElement).toBe(composer());
  });

  it.each([
    ["isComposing", { key: "Enter", isComposing: true }],
    ["keyCode 229", { key: "Enter", keyCode: 229 }],
  ] as const)("Enter while an IME composes (%s) sends nothing and keeps the text", async (_, init) => {
    const user = userEvent.setup();
    renderChat();
    const area = await findComposer();
    await user.type(area, "Kan jeg");
    fireEvent.keyDown(area, init);
    expect(chatPosts()).toHaveLength(0);
    expect(area.value).toBe("Kan jeg");
  });

  it("a second identical answer is announced again", async () => {
    const user = userEvent.setup();
    const exchange = (q: string) =>
      json(
        { question: message("player", q, new Date().toISOString()), answer: message("coach", MOCK_ANSWER, new Date().toISOString()) },
        201,
      );
    const second = deferred();
    postReplies = [() => exchange("One?"), second.reply];
    renderChat();
    const area = await findComposer();
    await user.type(area, "One?{Enter}");
    await flush();
    expect(chatAnnouncer().textContent).toBe(MOCK_ANSWER.replace("[E3]", "[3]"));
    await user.type(composer(), "Two?{Enter}");
    // Cleared while the second answer is awaited, so the same text is a change again.
    expect(chatAnnouncer().textContent).toBe("");
    await act(async () => second.resolve(exchange("Two?")));
    await flush();
    expect(chatAnnouncer().textContent).toBe(MOCK_ANSWER.replace("[E3]", "[3]"));
  });

  it("sending after the history failed to load still shows the stored exchange", async () => {
    const user = userEvent.setup();
    historyReply = () => envelope("internal_error", 500);
    const q = message("player", "Still there?", new Date().toISOString());
    const a = message("coach", MOCK_ANSWER, new Date().toISOString());
    postReplies = [() => json({ question: q, answer: a }, 201)];
    renderChat();
    const area = await findComposer();
    await within(chat()!).findByText("Couldn't load this. Try again.");
    historyReply = () => json({ messages: [q, a] });
    await user.type(area, "Still there?{Enter}");
    await flush();
    expect(chat()!.querySelectorAll("[data-slot='player-message']")).toHaveLength(1);
    expect(chat()!.querySelectorAll("[data-slot='coach-message']")).toHaveLength(1);
  });

  it("an exchange a refetch already brought in is not shown twice", async () => {
    const user = userEvent.setup();
    const q = message("player", "Once?", new Date().toISOString());
    const a = message("coach", MOCK_ANSWER, new Date().toISOString());
    const post = deferred();
    postReplies = [post.reply];
    renderChat();
    const area = await findComposer();
    await flush();
    await user.type(area, "Once?{Enter}");
    // A history refetch finishes first and already holds the stored pair.
    historyReply = () => json({ messages: [q, a] });
    await act(async () => {
      await lastClient.refetchQueries({ queryKey: ["chat", ID] });
    });
    await flush();
    expect(chat()!.querySelectorAll("[data-slot='coach-message']")).toHaveLength(1);
    await act(async () => post.resolve(json({ question: q, answer: a }, 201)));
    await flush();
    expect(chat()!.querySelectorAll("[data-slot='coach-message']")).toHaveLength(1);
    expect(chat()!.querySelectorAll("[data-slot='player-message']")).toHaveLength(1);
  });
});

describe("history on reopen", () => {
  it("loads behind dashed placeholders, then shows the messages oldest first above the composer", async () => {
    const history = deferred();
    historyReply = history.reply;
    renderChat();
    await findComposer();
    const holders = chat()!.querySelector("[data-slot='chat-placeholders']")!;
    expect(holders.querySelectorAll("[data-slot='placeholder']").length).toBeGreaterThan(0);
    expect(screen.queryByRole("progressbar")).toBeNull();
    const first = new Date(2026, 11, 7, 9, 0).toISOString();
    const second = new Date(2026, 11, 7, 9, 1).toISOString();
    await act(async () =>
      history.resolve(
        json({
          messages: [
            message("player", "First question", first),
            message("coach", "First answer [E3].", first),
            message("player", "Second question", second),
            message("coach", "Second answer.", second),
          ],
        }),
      ),
    );
    await flush();
    expect(chat()!.querySelector("[data-slot='chat-placeholders']")).toBeNull();
    const texts = Array.from(
      chat()!.querySelectorAll("[data-slot='player-message'] .type-player-message, [data-slot='coach-message-body']"),
    ).map((el) => el.textContent);
    expect(texts).toEqual(["First question", "First answer [3].", "Second question", "Second answer."]);
    const lastMessage = chat()!.querySelectorAll("[data-slot='coach-message']")[1];
    expect(lastMessage.compareDocumentPosition(composer()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // Nothing is announced for history already on screen.
    expect(chatAnnouncer().textContent).toBe("");
    expect(chatGets()).toHaveLength(1);
  });

  it("a failed load shows the shared 'Couldn't load this. Try again.' inline, and retries", async () => {
    const user = userEvent.setup();
    historyReply = () => envelope("internal_error", 500);
    renderChat();
    await findComposer();
    const failed = await within(chat()!).findByText("Couldn't load this. Try again.");
    expect(failed.closest("[data-slot='load-failed']")).not.toBeNull();
    historyReply = () => json({ messages: [message("player", "Back again", new Date().toISOString())] });
    await user.click(within(chat()!).getByRole("button", { name: "Try again" }));
    expect(await within(chat()!).findByText("Back again")).toBeTruthy();
    expect(chatGets()).toHaveLength(2);
  });
});

describe("before the result and on a rejection", () => {
  it.each(["queued", "running", "failed"] as const)(
    "%s: the disabled line and the grounding note end the thread; no chat request",
    async (status) => {
      analysisFallback = () => json(NOT_READY(status));
      renderChat();
      const line = await screen.findByText("You can ask the coach once the result is ready.");
      expect(line.getAttribute("aria-disabled")).toBe("true");
      expect(groundingNote()).not.toBeNull();
      const thread = document.querySelector<HTMLElement>("[data-slot='swing-thread']")!;
      expect(thread.lastElementChild).toBe(chat());
      expect(screen.queryByRole("textbox")).toBeNull();
      expect(chatGets()).toHaveLength(0);
    },
  );

  it("enables without reload when a poll reaches the result", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    analysisReplies = [() => json(NOT_READY("running"))];
    analysisFallback = () => json(RESULT);
    renderChat();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
      await new Promise((resolve) => setTimeout(resolve, 30));
    });
    expect(screen.getByText("You can ask the coach once the result is ready.")).toBeTruthy();
    expect(chatGets()).toHaveLength(0);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
      await new Promise((resolve) => setTimeout(resolve, 30));
    });
    expect(screen.queryByText("You can ask the coach once the result is ready.")).toBeNull();
    expect(composer()).toBeTruthy();
    expect(groundingNote()).not.toBeNull();
    expect(chatGets()).toHaveLength(1);
  });

  it("rejection: no composer, grounding note, chip or link, and no chat request", async () => {
    analysisFallback = () => json(REJECTION);
    renderChat();
    await screen.findByRole("link", { name: "Film again" });
    await flush();
    expect(chat()).toBeNull();
    expect(groundingNote()).toBeNull();
    expect(document.body.textContent).not.toMatch(/Ask the coach/);
    expect(chatGets()).toHaveLength(0);
  });
});

describe("send errors", () => {
  it("503 llm_unavailable: the player message goes, the composer is disabled with the line until reload, the note stays", async () => {
    const user = userEvent.setup();
    postReplies = [() => envelope("llm_unavailable", 503, "The coach can't answer right now.")];
    const { container } = renderChat();
    const area = await findComposer();
    await user.type(area, "Why?{Enter}");
    const line = await screen.findByText("The coach can't answer questions right now. Your result is complete.");
    expect(line.getAttribute("data-slot")).toBe("disabled-composer");
    expect(line.getAttribute("aria-disabled")).toBe("true");
    expect(chat()!.querySelector("[data-slot='player-message']")).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(groundingNote()).not.toBeNull();
    expect(container.querySelector("[data-slot='verdict']")).not.toBeNull();
    // Never a modal, toast or banner.
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    // The "Ask the coach" chip still lands on the line (focusable as a jump target).
    await user.click(askChip()!);
    expect(document.activeElement).toBe(line);
  });

  it.each([
    ["fetch rejects", () => new TypeError("Failed to fetch")],
    ["502 from Caddy", () => new Response("<html>Bad gateway</html>", { status: 502 })],
    ["504", () => new Response("", { status: 504 })],
    ["non-envelope 503", () => new Response("upstream down", { status: 503 })],
  ] as const)("network lost (%s): message removed, question kept, the inline line + Try again resends", async (_, reply) => {
    const user = userEvent.setup();
    postReplies = [reply, () => new Promise(() => {})];
    renderChat();
    const area = await findComposer();
    await user.type(area, "Is my posture fine?{Enter}");
    const line = await within(chat()!).findByText("Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.");
    expect(line.closest("[data-slot='inline-message']")).not.toBeNull();
    expect(chat()!.querySelector("[data-slot='player-message']")).toBeNull();
    expect(composer().value).toBe("Is my posture fine?");
    expect(screen.queryByRole("dialog")).toBeNull();
    await user.click(within(chat()!).getByRole("button", { name: "Try again" }));
    expect(chatPosts()).toHaveLength(2);
    expect(postedQuestion(1)).toBe("Is my posture fine?");
    expect(within(chat()!).queryByText(/Can't reach AIcoach/)).toBeNull();
  });

  it("network lost: the line clears when the input changes", async () => {
    const user = userEvent.setup();
    postReplies = [() => new TypeError("Failed to fetch")];
    renderChat();
    const area = await findComposer();
    await user.type(area, "Hello{Enter}");
    await within(chat()!).findByText(/Can't reach AIcoach/);
    await user.type(composer(), "!");
    expect(within(chat()!).queryByText(/Can't reach AIcoach/)).toBeNull();
    expect(composer().value).toBe("Hello!");
  });

  it.each([
    ["409 chat_not_available", "chat_not_available", 409, "Chat is not available for this analysis."],
    ["422 question_invalid", "question_invalid", 422, "Ask a question of 1 to 500 characters."],
    ["500", "internal_error", 500, "Something went wrong on our side."],
  ] as const)("%s: message removed, question kept, the server's message inline; clears on input change", async (_, code, status, text) => {
    const user = userEvent.setup();
    postReplies = [() => envelope(code, status, text)];
    renderChat();
    const area = await findComposer();
    await user.type(area, "Question{Enter}");
    expect(await within(chat()!).findByText(text)).toBeTruthy();
    expect(chat()!.querySelector("[data-slot='player-message']")).toBeNull();
    expect(composer().value).toBe("Question");
    expect(within(chat()!).queryByRole("button", { name: "Try again" })).toBeNull();
    await user.type(composer(), "?");
    expect(within(chat()!).queryByText(text)).toBeNull();
  });
});

describe("cut", () => {
  const noChat = () => {
    expect(chat()).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(groundingNote()).toBeNull();
    expect(askChip()).toBeNull();
    expect(document.body.textContent).not.toMatch(/Ask the coach/);
  };

  it.each([
    ["false", { mock_mode: true, chat_enabled: false, guide_steps: [] }],
    ["missing", { mock_mode: true, guide_steps: [] }],
  ])("chat_enabled %s: nothing chat-related, no GET …/chat, the result unchanged", async (_, value) => {
    config = value;
    analysisFallback = () => json(NO_FAULT);
    renderChat();
    await screen.findByText("No verified fault found");
    await flush();
    noChat();
    expect(chatGets()).toHaveLength(0);
  });

  it("config not loaded: nothing chat-related and no GET …/chat", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (url === "/api/config") return new Promise(() => {});
      if (url === ANALYSIS_URL) return json(RESULT);
      throw new Error(`unexpected ${url}`);
    });
    renderChat();
    await screen.findByText("Early extension", { selector: "[data-slot='verdict'] *" });
    await flush();
    noChat();
    expect(chatGets()).toHaveLength(0);
  });

  it("mid-session feature_disabled on GET: everything chat-related hides, no message", async () => {
    historyReply = () => envelope("feature_disabled", 404);
    analysisFallback = () => json(NO_FAULT);
    renderChat();
    await screen.findByText("No verified fault found");
    await flush();
    await flush();
    noChat();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(chatGets()).toHaveLength(1);
  });

  it("mid-session feature_disabled on POST: everything chat-related hides, no message, no more GET", async () => {
    const user = userEvent.setup();
    postReplies = [() => envelope("feature_disabled", 404)];
    analysisFallback = () => json(NO_FAULT);
    renderChat();
    const area = await findComposer();
    expect(screen.getByRole("button", { name: "Ask the coach about this" })).toBeTruthy();
    await user.type(area, "Why?{Enter}");
    await flush();
    noChat();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(chatGets()).toHaveLength(1);
  });
});

describe("Ask the coach", () => {
  it("the chip focuses the composer", async () => {
    const user = userEvent.setup();
    renderChat();
    await findComposer();
    await user.click(askChip()!);
    expect(document.activeElement).toBe(composer());
  });

  it("the no-fault link focuses the composer", async () => {
    const user = userEvent.setup();
    analysisFallback = () => json(NO_FAULT);
    renderChat();
    await findComposer();
    const link = screen.getByRole("button", { name: "Ask the coach about this" });
    expect(link.getAttribute("data-variant")).toBe("secondary");
    await user.click(link);
    expect(document.activeElement).toBe(composer());
  });
});
