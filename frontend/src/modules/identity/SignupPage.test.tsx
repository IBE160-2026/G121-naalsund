import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { queryKeys } from "@/shared/api";

import { SignupPage } from "./index";

const push = vi.fn();
const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, replace }) }));

const CONSENT_TEXT =
  "I understand that every swing clip I send is stored in my swing library on the AIcoach server until I delete it.";
const NEW_TEXT = "A changed consent text for the test.";

type Reply = Response | Error | (() => Promise<Response>);

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number) => json({ error: { code, message: `server ${code}` } }, status);
const config = (version = "2026-11-25", text = CONSENT_TEXT) => json({ mock_mode: true, consent: { version, text } });

let configReplies: Reply[];
let signupReplies: Reply[];
let meReplies: Reply[];
let fetchMock: ReturnType<typeof vi.fn>;

async function answer(queue: Reply[], fallback: () => Response): Promise<Response> {
  const next = queue.length > 1 ? queue.shift()! : (queue[0] ?? fallback);
  if (next instanceof Error) throw next;
  if (typeof next === "function") return next();
  return next.clone();
}

beforeEach(() => {
  push.mockReset();
  replace.mockReset();
  meReplies = [envelope("not_authenticated", 401)];
  configReplies = [config()];
  signupReplies = [json({ email: "rory@example.com", analyses_count: 0, clips_count: 0 }, 201)];
  fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/config") return answer(configReplies, () => config());
    if (url === "/api/me" && init?.method === "GET") return answer(meReplies, () => envelope("not_authenticated", 401));
    if (url === "/api/auth/signup" && init?.method === "POST") return answer(signupReplies, () => json({}, 500));
    throw new Error(`unexpected ${init?.method} ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const utils = render(
    <QueryClientProvider client={client}>
      <SignupPage />
    </QueryClientProvider>,
  );
  return { ...utils, client, user: userEvent.setup() };
}

const emailInput = () => screen.getByLabelText("Email") as HTMLInputElement;
const passwordInput = () => screen.getByLabelText("Password") as HTMLInputElement;
const submit = () => screen.getByRole("button", { name: "Create account" }) as HTMLButtonElement;
const consentBox = () => screen.getByRole("checkbox", { name: CONSENT_TEXT }) as HTMLInputElement;
const signupCalls = () => fetchMock.mock.calls.filter(([url]) => url === "/api/auth/signup");

async function fillAndTick(user: ReturnType<typeof userEvent.setup>, email = "rory@example.com", password = "hunter22") {
  await user.type(emailInput(), email);
  await user.type(passwordInput(), password);
  await user.click(await screen.findByRole("checkbox", { name: CONSENT_TEXT }));
}

describe("sign-up page", () => {
  it("shows the AC copy and the consent text from /api/config", async () => {
    renderPage();
    expect(screen.getByRole("heading", { level: 1, name: "Create your account" })).toBeTruthy();
    for (const text of [
      "Email, password and one consent.",
      "AIcoach stores your swing clips, results, key frames and coach chats.",
      "You can delete your account and every swing from the Account page at any time.",
      "AIcoach reads right-handed swings for now.",
    ]) {
      expect(screen.getByText(text)).toBeTruthy();
    }
    expect(screen.getByText("AIcoach reads right-handed swings for now.").className).toContain("type-meta");
    expect(screen.getByRole("link", { name: "Sign in" }).getAttribute("href")).toBe("/signin");
    expect(emailInput().type).toBe("email");
    expect(passwordInput().type).toBe("password");
    const box = await screen.findByRole("checkbox", { name: CONSENT_TEXT });
    expect((box as HTMLInputElement).checked).toBe(false);
  });

  it("shows a dashed placeholder in the label slot while the config loads, and the button stays disabled", async () => {
    let release: (r: Response) => void = () => {};
    configReplies = [() => new Promise<Response>((resolve) => (release = resolve))];
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
    const { container } = renderPage();
    expect(container.querySelector("[data-slot='checkbox'] [data-slot='placeholder']")).not.toBeNull();
    expect((screen.getByRole("checkbox") as HTMLInputElement).disabled).toBe(true);
    expect(submit().disabled).toBe(true);
    release(config());
    expect(await screen.findByRole("checkbox", { name: CONSENT_TEXT })).toBeTruthy();
    expect(container.querySelector("[data-slot='placeholder']")).toBeNull();
    expect(consoleError).not.toHaveBeenCalled(); // e.g. "changing an uncontrolled input to be controlled"
    consoleError.mockRestore();
  });

  it("shows the load-failure line when the config fails, with the button disabled", async () => {
    configReplies = [envelope("internal_error", 500)];
    const { user } = renderPage();
    expect(await screen.findByText(/Couldn't load this\./)).toBeTruthy();
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(submit().disabled).toBe(true);
    configReplies = [config()];
    await user.click(screen.getByRole("button", { name: "Try again." }));
    expect(await screen.findByRole("checkbox", { name: CONSENT_TEXT })).toBeTruthy();
  });

  it("keeps Create account the disabled primary until ticked, described by the meta line", async () => {
    const { user } = renderPage();
    const box = await screen.findByRole("checkbox", { name: CONSENT_TEXT });
    expect(submit().disabled).toBe(true);
    expect(submit().className).toContain("bg-paper-2");
    const hintId = submit().getAttribute("aria-describedby")!;
    expect(document.getElementById(hintId)?.textContent).toBe("Tick the box to create your account.");
    expect(document.getElementById(hintId)?.className).toContain("type-meta");

    await user.click(box);
    expect(submit().disabled).toBe(false);
    expect(submit().className).toContain("bg-clay");
    expect(submit().getAttribute("aria-describedby")).toBeNull();
    expect(screen.queryByText("Tick the box to create your account.")).toBeNull();

    await user.click(box);
    expect(submit().disabled).toBe(true);
    expect(submit().className).toContain("bg-paper-2");
  });

  it("has exactly one clay primary on the page", async () => {
    const { container, user } = renderPage();
    await user.click(await screen.findByRole("checkbox", { name: CONSENT_TEXT }));
    expect(container.querySelectorAll(".bg-clay")).toHaveLength(1);
    expect(container.querySelectorAll("[data-variant='primary']")).toHaveLength(1);
  });

  it("keeps the tab order email -> password -> checkbox -> Create account -> links", async () => {
    const { user } = renderPage();
    await user.click(await screen.findByRole("checkbox", { name: CONSENT_TEXT }));
    (document.activeElement as HTMLElement).blur();
    const order: Element[] = [];
    for (let i = 0; i < 5; i++) {
      await user.tab();
      order.push(document.activeElement!);
    }
    expect(order).toEqual([emailInput(), passwordInput(), consentBox(), submit(), screen.getByRole("link", { name: "Sign in" })]);
  });

  it("shows no error while typing, errors on submit, and clears each on change", async () => {
    const { user } = renderPage();
    await user.type(emailInput(), "not-an-email");
    await user.type(passwordInput(), "short");
    await user.click(await screen.findByRole("checkbox", { name: CONSENT_TEXT }));
    expect(screen.queryByRole("alert")).toBeNull();

    await user.click(submit());
    expect(signupCalls()).toHaveLength(0);
    const emailError = document.getElementById(emailInput().getAttribute("aria-describedby")!)!;
    const passwordError = document.getElementById(passwordInput().getAttribute("aria-describedby")!)!;
    expect(emailError.textContent).toContain("Enter a valid email address.");
    expect(passwordError.textContent).toContain("Use a password of 8 to 72 characters.");
    expect(emailInput().getAttribute("aria-invalid")).toBe("true");
    expect(document.activeElement).toBe(emailInput());

    await user.type(emailInput(), "@x");
    expect(screen.queryByText("Enter a valid email address.")).toBeNull();
    expect(screen.getByText("Use a password of 8 to 72 characters.")).toBeTruthy();
    await user.type(passwordInput(), "123");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("measures the password in UTF-8 bytes (73 bytes is refused, 72 accepted)", async () => {
    const { user } = renderPage();
    await fillAndTick(user, "rory@example.com", "é".repeat(36) + "a");
    await user.click(submit());
    expect(screen.getByText("Use a password of 8 to 72 characters.")).toBeTruthy();
    expect(signupCalls()).toHaveLength(0);
    await user.type(passwordInput(), "{Backspace}");
    await user.click(submit());
    await waitFor(() => expect(push).toHaveBeenCalledWith("/swing/new"));
  });

  it("posts the sign-up with the consent version and goes to /swing/new", async () => {
    const { user, client } = renderPage();
    await fillAndTick(user, " Rory@Example.COM ");
    await user.click(submit());
    await waitFor(() => expect(push).toHaveBeenCalledWith("/swing/new"));
    const [, init] = signupCalls()[0];
    expect(JSON.parse(init.body)).toEqual({
      email: "Rory@Example.COM", // type=email trims the value; the server normalises it
      password: "hunter22",
      consent: true,
      consent_version: "2026-11-25",
    });
    expect(init.headers["X-Requested-With"]).toBe("aicoach");
    expect(submit().disabled).toBe(true);
    // The protected pages start from the signed-in player at once; no redirect races the push.
    expect(client.getQueryData(queryKeys.me)).toEqual({ email: "rory@example.com", analyses_count: 0, clips_count: 0 });
    expect(replace).not.toHaveBeenCalled();
  });

  it("disables the button while the request is in flight", async () => {
    let release: (r: Response) => void = () => {};
    signupReplies = [() => new Promise<Response>((resolve) => (release = resolve))];
    const { user } = renderPage();
    await fillAndTick(user);
    await user.click(submit());
    await waitFor(() => expect(submit().disabled).toBe(true));
    await user.click(submit());
    expect(signupCalls()).toHaveLength(1);
    release(envelope("internal_error", 500));
    await waitFor(() => expect(submit().disabled).toBe(false));
  });

  it("shows 409 under the email with a Sign in instead? link and keeps the values", async () => {
    signupReplies = [envelope("email_taken", 409)];
    const { user } = renderPage();
    await fillAndTick(user);
    await user.click(submit());
    const message = await screen.findByText(/An account with this email already exists\./);
    const alert = message.closest("[role='alert']") as HTMLElement;
    expect(emailInput().getAttribute("aria-describedby")).toBe(alert.id);
    expect(within(alert).getByRole("link", { name: "Sign in instead?" }).getAttribute("href")).toBe("/signin");
    expect(emailInput().value).toBe("rory@example.com");
    expect(passwordInput().value).toBe("hunter22");
    expect(consentBox().checked).toBe(true);
    expect(document.activeElement).toBe(emailInput());
    expect(push).not.toHaveBeenCalled();
  });

  it.each([
    ["email_invalid", "Email", "Enter a valid email address."],
    ["password_invalid", "Password", "Use a password of 8 to 72 characters."],
  ])("maps the server's %s to the field's line", async (code, field, text) => {
    signupReplies = [envelope(code, 422)];
    const { user } = renderPage();
    await fillAndTick(user);
    await user.click(submit());
    await screen.findByText(text);
    const input = screen.getByLabelText(field);
    expect(document.getElementById(input.getAttribute("aria-describedby")!)?.textContent).toContain(text);
  });

  it("maps consent_required to the line under the checkbox", async () => {
    signupReplies = [envelope("consent_required", 422)];
    const { user } = renderPage();
    await fillAndTick(user);
    await user.click(submit());
    await screen.findByRole("alert");
    expect(document.getElementById(consentBox().getAttribute("aria-describedby")!)?.textContent).toContain(
      "Tick the box to create your account.",
    );
  });

  it("on consent_outdated refetches the config, shows the new text, unticks and explains", async () => {
    signupReplies = [envelope("consent_outdated", 422)];
    const { user } = renderPage();
    await fillAndTick(user);
    configReplies = [config("2026-12-24", NEW_TEXT)];
    await user.click(submit());
    const box = (await screen.findByRole("checkbox", { name: NEW_TEXT })) as HTMLInputElement;
    expect(box.checked).toBe(false);
    expect(fetchMock.mock.calls.filter(([url]) => url === "/api/config").length).toBeGreaterThanOrEqual(2);
    expect(document.getElementById(box.getAttribute("aria-describedby")!)?.textContent).toContain(
      "The consent text has changed. Read it and tick the box again.",
    );
    expect(submit().disabled).toBe(true);
    await waitFor(() => expect(document.activeElement).toBe(box));

    signupReplies = [json({ email: "rory@example.com", analyses_count: 0, clips_count: 0 }, 201)];
    await user.click(box);
    expect(screen.queryByText(/The consent text has changed/)).toBeNull();
    await user.click(submit());
    await waitFor(() => expect(push).toHaveBeenCalledWith("/swing/new"));
    expect(JSON.parse(signupCalls()[1][1].body).consent_version).toBe("2026-12-24");
  });

  it("shows the Wi-Fi line under the button when the network fails", async () => {
    signupReplies = [new TypeError("Failed to fetch")];
    const { user } = renderPage();
    await fillAndTick(user);
    await user.click(submit());
    const line = await screen.findByText("Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.");
    expect(submit().compareDocumentPosition(line) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(emailInput().value).toBe("rory@example.com");
  });

  it("shows the generic line under the button for any other server error", async () => {
    signupReplies = [envelope("internal_error", 500)];
    const { user } = renderPage();
    await fillAndTick(user);
    await user.click(submit());
    expect(await screen.findByText("Couldn't create your account. Try again.")).toBeTruthy();
  });

  it("checks /api/me without the sign-in redirect and shows the form while signed out", async () => {
    const { user } = renderPage();
    await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url === "/api/me")).toBe(true));
    await user.type(emailInput(), "a");
    expect(replace).not.toHaveBeenCalled();
    expect(screen.getByRole("heading", { level: 1, name: "Create your account" })).toBeTruthy();
  });

  it("sends a signed-in visitor to /swing/new", async () => {
    meReplies = [json({ email: "rory@example.com", analyses_count: 0, clips_count: 0 })];
    renderPage();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/swing/new"));
    expect(push).not.toHaveBeenCalled();
  });
});
