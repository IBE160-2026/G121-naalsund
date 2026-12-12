// @vitest-environment node
// Story 4.6: the frontend's one citation parser, against the fixture the backend's `CITATION_RE` and
// `count_words` are tested with (`tests/fixtures/citations.json`, Story 4.1).
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { CITATION_PATTERN, citationIds, countWords, splitCitations } from "./citations";

const FRONTEND_DIR = path.resolve(__dirname, "../../..");
const REPO_ROOT = path.resolve(FRONTEND_DIR, "..");
const SRC_DIR = path.join(FRONTEND_DIR, "src");

type Case = { input: string; citations: string[]; words: number };
const CASES: Case[] = JSON.parse(fs.readFileSync(path.join(REPO_ROOT, "tests/fixtures/citations.json"), "utf8"));

describe("citations.ts against the shared fixture", () => {
  it("the fixture is there and not empty", () => {
    expect(CASES.length).toBeGreaterThan(10);
  });

  it.each(CASES.map((c) => [JSON.stringify(c.input), c] as const))("%s", (_, c) => {
    expect(citationIds(c.input)).toEqual(c.citations);
    expect(countWords(c.input)).toBe(c.words);
  });

  it("calls share no regex state (the same text twice gives the same answer)", () => {
    expect(citationIds("See [E3] and [E12].")).toEqual(["E3", "E12"]);
    expect(citationIds("See [E3] and [E12].")).toEqual(["E3", "E12"]);
    expect(citationIds("[E3][E3]")).toEqual(["E3", "E3"]);
  });

  it("CITATION_PATTERN has the same source as the backend's CITATION_RE", () => {
    const grounding = fs.readFileSync(path.join(REPO_ROOT, "backend/app/modules/coach/grounding.py"), "utf8");
    const match = /CITATION_RE[^=]*=\s*re\.compile\(r"([^"]+)"\)/.exec(grounding);
    expect(match).not.toBeNull();
    expect(CITATION_PATTERN).toBe(match![1]);
    expect(CITATION_PATTERN).toBe(String.raw`\[(E[1-9][0-9]*)\]`);
  });
});

describe("splitCitations", () => {
  it.each(CASES.map((c) => [JSON.stringify(c.input), c] as const))("round-trips %s", (_, c) => {
    const segments = splitCitations(c.input);
    expect(segments.map((s) => (s.type === "text" ? s.text : s.raw)).join("")).toBe(c.input);
    expect(segments.filter((s) => s.type === "citation").map((s) => (s.type === "citation" ? s.id : ""))).toEqual(
      c.citations,
    );
  });

  it("cuts text and citations, with n from the ID", () => {
    expect(splitCitations("I measured 7% [E3].")).toEqual([
      { type: "text", text: "I measured 7% " },
      { type: "citation", id: "E3", n: 3, raw: "[E3]" },
      { type: "text", text: "." },
    ]);
    expect(splitCitations("[E12]")).toEqual([{ type: "citation", id: "E12", n: 12, raw: "[E12]" }]);
    expect(splitCitations("[e3] [E0] [3]")).toEqual([{ type: "text", text: "[e3] [E0] [3]" }]);
    expect(splitCitations("")).toEqual([]);
  });
});

describe("one citation parser", () => {
  it("no file in src outside citations.ts and the tests parses citations", () => {
    const files: string[] = [];
    const walk = (dir: string) => {
      for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
        const full = path.join(dir, entry.name);
        if (entry.isDirectory()) walk(full);
        else if (/\.(?:ts|tsx|js|jsx|mjs)$/.test(entry.name)) files.push(full);
      }
    };
    walk(SRC_DIR);
    const owners = files
      .filter((f) => !/\.test\.tsx?$/.test(f))
      .filter((f) => {
        const text = fs.readFileSync(f, "utf8");
        return text.includes(String.raw`\[(E`) || text.includes(String.raw`\[E`);
      })
      .map((f) => path.relative(SRC_DIR, f).split(path.sep).join("/"));
    expect(owners).toEqual(["shared/evidence/citations.ts"]);
  });
});
