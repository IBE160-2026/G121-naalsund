import { describe, expect, it } from "vitest";

import { normalizeEmail, passwordByteLength, validateEmail, validatePassword } from "./validation";

describe("email rule (mirrors the server)", () => {
  it.each(["rory@example.com", " Rory@Example.COM ", "a@b", "a".repeat(250) + "@b.c"])("accepts %j", (email) => {
    expect(validateEmail(email)).toBe(true);
  });

  it.each(["", "   ", "a@@b", "ab", "@b", "a@", "a@b@c", "a".repeat(251) + "@b.c"])("refuses %j", (email) => {
    expect(validateEmail(email)).toBe(false);
  });

  it("trims and lowercases", () => {
    expect(normalizeEmail(" Rory@Example.COM ")).toBe("rory@example.com");
  });
});

describe("password rule: 8 to 72 UTF-8 bytes", () => {
  it("measures bytes with TextEncoder", () => {
    expect(passwordByteLength("é".repeat(36))).toBe(72);
    expect(passwordByteLength("hunter22")).toBe(8);
  });

  it.each([
    ["a".repeat(7), false],
    ["a".repeat(8), true],
    ["é".repeat(36), true],
    ["é".repeat(36) + "a", false],
    ["a".repeat(73), false],
    ["\ud800".repeat(8), false],
    ["😀😀", true],
  ])("%j -> %s", (password, valid) => {
    expect(validatePassword(password)).toBe(valid);
  });
});
