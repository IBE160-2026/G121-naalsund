import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiGet, apiRequest, apiSend, isSignedOutError, setUnauthorizedHandler } from "./client";

function stubFetch(response: Response) {
  const fetchMock = vi.fn<typeof fetch>(async () => response);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api client", () => {
  it("GETs a same-origin /api path with credentials and no CSRF header", async () => {
    const fetchMock = stubFetch(json({ mock_mode: true }));
    const config = await apiGet("/api/config");
    expect(config.mock_mode).toBe(true);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/config");
    expect(init?.method).toBe("GET");
    expect(init?.credentials).toBe("same-origin");
    expect((init?.headers as Record<string, string>)["X-Requested-With"]).toBeUndefined();
  });

  it.each(["POST", "DELETE", "PUT", "PATCH"] as const)("sends X-Requested-With: aicoach on %s", async (method) => {
    const fetchMock = stubFetch(new Response(null, { status: 204 }));
    await expect(apiRequest(method, "/api/thing", { body: method === "POST" ? { a: 1 } : undefined })).resolves.toBe(
      undefined,
    );
    const init = fetchMock.mock.calls[0][1];
    expect((init?.headers as Record<string, string>)["X-Requested-With"]).toBe("aicoach");
    expect(init?.credentials).toBe("same-origin");
    if (method === "POST") expect(init?.body).toBe('{"a":1}');
  });

  it("does not send the CSRF header on HEAD", async () => {
    const fetchMock = stubFetch(new Response(null, { status: 200 }));
    await apiRequest("HEAD", "/api/config");
    expect((fetchMock.mock.calls[0][1]?.headers as Record<string, string>)["X-Requested-With"]).toBeUndefined();
  });

  it("turns the error envelope into a typed ApiError", async () => {
    stubFetch(json({ error: { code: "csrf_header_missing", message: "Header missing." } }, 403));
    const error = await apiRequest("POST", "/api/health").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 403, code: "csrf_header_missing", message: "Header missing." });
  });

  it("turns a non-JSON error body into unknown_error", async () => {
    stubFetch(new Response("<html>Bad gateway</html>", { status: 502, headers: { "Content-Type": "text/html" } }));
    const error = await apiGet("/api/health").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 502, code: "unknown_error" });
  });

  it("turns JSON that is not the envelope into unknown_error", async () => {
    stubFetch(json({ detail: "nope" }, 500));
    await expect(apiGet("/api/health")).rejects.toMatchObject({ status: 500, code: "unknown_error" });
  });

  it("turns a non-JSON 2xx body into unknown_error", async () => {
    stubFetch(new Response("<html>ok</html>", { status: 200, headers: { "Content-Type": "text/html" } }));
    const error = await apiGet("/api/config").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 200, code: "unknown_error" });
  });

  it.each([".", ".."])("refuses the path parameter %s", async (value) => {
    const fetchMock = stubFetch(json({}));
    await expect(apiRequest("GET", "/api/swings/{id}", { params: { id: value } })).rejects.toThrow(
      "Invalid path parameter",
    );
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it.each(["/api/../x", "/api/./config", "/api/%2e%2e/x", "/api/a/.%2E/b", "/api/a\\..\\b"])("refuses dot segments in %s", async (p) => {
    const fetchMock = stubFetch(json({}));
    await expect(apiRequest("GET", p)).rejects.toThrow("Not an API path");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("allows dots inside a segment", async () => {
    const fetchMock = stubFetch(json({}));
    await apiRequest("GET", "/api/files/{name}", { params: { name: "clip.v2...mp4" } });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/files/clip.v2...mp4");
  });

  it("appends query values after the filled path", async () => {
    const fetchMock = stubFetch(new Response(null, { status: 204 }));
    await apiSend("delete", "/api/clips/{clip_id}", { params: { clip_id: "c 1" }, query: { keep_analysis: true } });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/clips/c%201?keep_analysis=true");
    expect(init?.method).toBe("DELETE");
    expect((init?.headers as Record<string, string>)["X-Requested-With"]).toBe("aicoach");
    await apiRequest("GET", "/api/x", { query: { a: "b&c", n: 2, flag: false, skip: undefined } });
    expect(fetchMock.mock.calls[1][0]).toBe("/api/x?a=b%26c&n=2&flag=false");
    await apiRequest("GET", "/api/x", { query: { skip: undefined } });
    expect(fetchMock.mock.calls[2][0]).toBe("/api/x");
  });

  it("fills path parameters and refuses non-api or cross-origin paths", async () => {
    const fetchMock = stubFetch(json({ ok: true }));
    await apiRequest("GET", "/api/swings/{swing_id}", { params: { swing_id: "a b" } });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/swings/a%20b");
    await expect(apiRequest("GET", "https://evil.example/api/x")).rejects.toThrow("Not an API path");
    await expect(apiRequest("GET", "/other")).rejects.toThrow("Not an API path");
  });
});

describe("401 handling (AR-28)", () => {
  afterEach(() => setUnauthorizedHandler(null));

  it.each(["not_authenticated", "session_invalid"])("runs the registered handler on 401 %s and still throws", async (code) => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    stubFetch(json({ error: { code, message: "x" } }, 401));
    const error = await apiGet("/api/me").catch((e: unknown) => e);
    expect(handler).toHaveBeenCalledTimes(1);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 401, code });
    expect(isSignedOutError(error)).toBe(true);
  });

  it("never runs it for a failed sign-in (401 invalid_credentials)", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    stubFetch(json({ error: { code: "invalid_credentials", message: "x" } }, 401));
    const error = await apiSend("post", "/api/auth/signin", { body: { email: "a@b", password: "x" } }).catch(
      (e: unknown) => e,
    );
    expect(error).toMatchObject({ status: 401, code: "invalid_credentials" });
    expect(isSignedOutError(error)).toBe(false);
    expect(handler).not.toHaveBeenCalled();
  });

  it("does not run it when the request passed authRedirect: false", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    stubFetch(json({ error: { code: "not_authenticated", message: "x" } }, 401));
    await expect(apiGet("/api/me", { authRedirect: false })).rejects.toMatchObject({ status: 401 });
    expect(handler).not.toHaveBeenCalled();
  });

  it("does not run it for other failures", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    stubFetch(json({ error: { code: "not_found", message: "x" } }, 404));
    await expect(apiGet("/api/me")).rejects.toMatchObject({ status: 404 });
    stubFetch(json({ error: { code: "not_authenticated", message: "x" } }, 403));
    await expect(apiGet("/api/me")).rejects.toMatchObject({ status: 403 });
    stubFetch(new Response("<html>401</html>", { status: 401 }));
    await expect(apiGet("/api/me")).rejects.toMatchObject({ status: 401, code: "unknown_error" });
    expect(handler).not.toHaveBeenCalled();
  });

  it("is safe without a registered handler", async () => {
    stubFetch(json({ error: { code: "session_invalid", message: "x" } }, 401));
    await expect(apiGet("/api/me")).rejects.toMatchObject({ code: "session_invalid" });
  });
});
