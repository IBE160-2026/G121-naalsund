import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { queryKeys, setUnauthorizedHandler } from "@/shared/api";

import { SigninPage } from "./index";

const push = vi.fn();
const replace = vi.fn();
let search = "";
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace }),
  useSearchParams: () => new URLSearchParams(search),
}));

const MISMATCH = "That email and password don't match.";
const ME = { email: "rory@example.com", analyses_count: 0, clips_count: 0 };

type Reply = Response | Error | (() => Promise<Response>);

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number) => json({ error: { code, message: `server ${code}` } }, status);

let signinReplies: Reply[];
let meReplies: Reply[];
let fetchMock: ReturnType<typeof vi.fn>;
const onUnauthorized = vi.fn();

async function answer(queue: Reply[]): Promise<Response> {
  const next = queue.length > 1 ? queue.shift()! : queue[0];
  if (next instanceof Error) throw next;
  if (typeof next === "function") return next();
  return next.clone();
}

beforeEach(() => {
  push.mockReset();
  replace.mockReset();
  onUnauthorized.mockReset();
  search = "";
  signinReplies = [json(ME)];
  meReplies = [envelope("not_authenticated", 401)];
  fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/me" && init?.method === "GET") return answer(meReplies);
    if (url === "/api/auth/signin" && init?.method === "POST") return answer(signinReplies);
    throw new Error(`unexpected ${init?.method} ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  setUnauthorizedHandler(onUnauthorized);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  setUnauthorizedHandler(null);
});

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const utils = render(
    <QueryClientProvider client={client}>
      <SigninPage />
    </QueryClientProvider>,
  );
  return { ...utils, client, user: userEvent.setup() };
}

const emailInput = () => screen.getByLabelText("Email") as HTMLInputElement;
const passwordInput = () => screen.getByLabelText("Password") as HTMLInputElement;
const submit = () => screen.getByRole("button", { name: "Sign in" }) as HTMLButtonElement;
const signinCalls = () => fetchMock.mock.calls.filter(([url]) => url === "/api/auth/signin");

async function fill(user: ReturnType<typeof userEvent.setup>, email = "rory@example.com", password = "hunter22") {
  await user.type(emailInput(), email);
  if (password) await user.type(passwordInput(), password);
}

describe("sign-in page", () => {
  it("shows the 34px wordmark, the AC copy, both inputs, the primary and the sign-up link", () => {
    const { container } = renderPage();
    expect(container.querySelector("[data-size='signin']")?.className).toContain("type-wordmark-large");
    expect(screen.getByRole("heading", { level: 1, name: "Welcome back" })).toBeTruthy();
    expect(screen.getByText("Sign in to see your swings.")).toBeTruthy();
    expect(emailInput().type).toBe("email");
    expect(emailInput().autocomplete).toBe("email");
    expect(passwordInput().type).toBe("password");
    expect(passwordInput().autocomplete).toBe("current-password");
    expect(submit().getAttribute("type")).toBe("submit");
    const link = screen.getByRole("link", { name: "Create an account" });
    expect(link.getAttribute("href")).toBe("/signup");
    expect(link.className.split(" ")).toContain("min-h-11");
  });

  it("has exactly one clay primary on the page", () => {
    const { container } = renderPage();
    expect(container.querySelectorAll(".bg-clay")).toHaveLength(1);
    expect(submit().className).toContain("bg-clay");
  });

  it("keeps the tab order email -> password -> Sign in -> Create an account", async () => {
    const { user } = renderPage();
    const order: Element[] = [];
    for (let i = 0; i < 4; i++) {
      await user.tab();
      order.push(document.activeElement!);
    }
    expect(order).toEqual([emailInput(), passwordInput(), submit(), screen.getByRole("link", { name: "Create an account" })]);
  });

  it("shows no error while typing", async () => {
    const { user } = renderPage();
    await fill(user, "not-an-email", "x");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("checks the email shape on submit and clears the line when the email changes", async () => {
    const { user } = renderPage();
    await fill(user, "not-an-email");
    await user.click(submit());
    expect(screen.getByText("Enter a valid email address.")).toBeTruthy();
    expect(emailInput().getAttribute("aria-invalid")).toBe("true");
    expect(document.activeElement).toBe(emailInput());
    expect(signinCalls()).toHaveLength(0);
    await user.type(emailInput(), "x");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it.each([
    ["invalid_credentials", 401],
    ["password_invalid", 422],
  ])("shows the mismatch line under the form for %s and keeps the email", async (code, status) => {
    signinReplies = [envelope(code, status)];
    const { user } = renderPage();
    await fill(user, "rory@example.com", "hunter23");
    await user.click(submit());
    const line = await screen.findByText(MISMATCH);
    expect(line.closest("[role='alert']")).not.toBeNull();
    expect(submit().compareDocumentPosition(line) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(emailInput().value).toBe("rory@example.com");
    expect(push).not.toHaveBeenCalled();
    // A failed sign-in is not a signed-out session: no redirect to sign in.
    expect(onUnauthorized).not.toHaveBeenCalled();
    expect(submit().disabled).toBe(false);
  });

  it("clears the form line when an input changes", async () => {
    signinReplies = [envelope("invalid_credentials", 401)];
    const { user } = renderPage();
    await fill(user);
    await user.click(submit());
    await screen.findByText(MISMATCH);
    await user.type(passwordInput(), "x");
    expect(screen.queryByText(MISMATCH)).toBeNull();
  });

  it("shows the Wi-Fi line when the network fails", async () => {
    signinReplies = [new TypeError("Failed to fetch")];
    const { user } = renderPage();
    await fill(user);
    await user.click(submit());
    expect(await screen.findByText("Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.")).toBeTruthy();
    expect(emailInput().value).toBe("rory@example.com");
  });

  it("shows the generic line for any other server error", async () => {
    signinReplies = [envelope("internal_error", 500)];
    const { user } = renderPage();
    await fill(user);
    await user.click(submit());
    expect(await screen.findByText("Couldn't sign you in. Try again.")).toBeTruthy();
  });

  it("disables the button while the request is in flight", async () => {
    let release: (r: Response) => void = () => {};
    signinReplies = [() => new Promise<Response>((resolve) => (release = resolve))];
    const { user } = renderPage();
    await fill(user);
    await user.click(submit());
    await waitFor(() => expect(submit().disabled).toBe(true));
    await user.click(submit());
    expect(signinCalls()).toHaveLength(1);
    release(envelope("invalid_credentials", 401));
    await waitFor(() => expect(submit().disabled).toBe(false));
  });

  it("posts email and password with the CSRF header", async () => {
    const { user } = renderPage();
    await fill(user, "Rory@Example.COM");
    await user.click(submit());
    await waitFor(() => expect(signinCalls()).toHaveLength(1));
    const [, init] = signinCalls()[0];
    expect(JSON.parse(init.body)).toEqual({ email: "Rory@Example.COM", password: "hunter22" });
    expect(init.headers["X-Requested-With"]).toBe("aicoach");
  });

  it.each([
    ["?next=%2Faccount%3Fx%3D1", "/account?x=1"],
    ["", "/swing/new"],
    ["?next=%2F%2Fevil.com", "/swing/new"],
    ["?next=https%3A%2F%2Fevil.com", "/swing/new"],
  ])("on success with %j goes to %s and stores the player", async (query, target) => {
    search = query;
    const { user, client } = renderPage();
    await fill(user);
    await user.click(submit());
    await waitFor(() => expect(push).toHaveBeenCalledWith(target));
    expect(push).toHaveBeenCalledTimes(1);
    expect(client.getQueryData(queryKeys.me)).toEqual(ME);
    expect(replace).not.toHaveBeenCalled();
    expect(submit().disabled).toBe(true);
  });

  it("checks /api/me without the sign-in redirect and keeps the form while signed out", async () => {
    renderPage();
    await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url === "/api/me")).toBe(true));
    expect(onUnauthorized).not.toHaveBeenCalled();
    expect(replace).not.toHaveBeenCalled();
    expect(submit()).toBeTruthy();
  });

  it("sends a signed-in visitor to /swing/new, showing the form meanwhile", async () => {
    meReplies = [json(ME)];
    renderPage();
    expect(submit()).toBeTruthy();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/swing/new"));
  });
});
