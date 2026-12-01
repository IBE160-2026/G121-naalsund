import { describe, expect, it } from "vitest";

import { AFTER_AUTH, safeNext, signinHref } from "./next";

describe("safeNext", () => {
  it.each([
    ["/account?x=1", "/account?x=1"],
    ["/swing/new", "/swing/new"],
    ["/", "/"],
    ["//evil.com", AFTER_AUTH],
    ["/\\evil", AFTER_AUTH],
    ["https://evil.com", AFTER_AUTH],
    ["/\t/evil.com", AFTER_AUTH],
    ["/\n/evil.com", AFTER_AUTH],
    ["/\r/evil.com", AFTER_AUTH],
    ["/\u0000/evil.com", AFTER_AUTH],
    ["/swing/new\u007F", AFTER_AUTH],
    ["evil", AFTER_AUTH],
    ["", AFTER_AUTH],
    [null, AFTER_AUTH],
    [undefined, AFTER_AUTH],
    [["/account"], AFTER_AUTH],
  ])("%j -> %s", (next, expected) => {
    expect(safeNext(next)).toBe(expected);
  });

  it("defaults to /swing/new", () => {
    expect(AFTER_AUTH).toBe("/swing/new");
  });
});

describe("signinHref (the 401 redirect builder)", () => {
  it.each([
    ["/account?x=1", "/signin?next=%2Faccount%3Fx%3D1"],
    ["/swing/new", "/signin?next=%2Fswing%2Fnew"],
    ["/swing/new?x=1", "/signin?next=%2Fswing%2Fnew%3Fx%3D1"],
    ["/a b&c#d", "/signin?next=%2Fa%20b%26c%23d"],
  ])("%s -> %s", (path, href) => {
    expect(signinHref(path)).toBe(href);
  });

  it("round-trips through URLSearchParams and safeNext", () => {
    const href = signinHref("/account?x=1&y=2");
    expect(safeNext(new URL(href, "http://h").searchParams.get("next"))).toBe("/account?x=1&y=2");
  });
});
