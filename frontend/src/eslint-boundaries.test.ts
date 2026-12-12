// @vitest-environment node
// The ESLint boundary rules fire on virtual files (and a clean snippet passes).
import path from "node:path";

import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";

const FRONTEND_DIR = path.resolve(__dirname, "..");
const eslint = new ESLint({ cwd: FRONTEND_DIR });

async function ruleIds(code: string, file: string): Promise<string[]> {
  const [result] = await eslint.lintText(code, { filePath: path.join(FRONTEND_DIR, file) });
  return result.messages.filter((m) => m.severity === 2).map((m) => m.ruleId ?? "fatal");
}

describe("ESLint boundary rules", () => {
  it("passes a clean snippet", async () => {
    const code = 'import { apiGet } from "@/shared/api";\n\nexport const load = () => apiGet("/api/config");\n';
    expect(await ruleIds(code, "src/modules/landing/load.ts")).toEqual([]);
    expect(await ruleIds('import { identity } from "@/modules/identity";\nexport { identity };\n', "src/modules/account/x.ts")).toEqual([]);
    expect(await ruleIds('import { thing } from "../lib/thing";\nexport { thing };\n', "src/modules/account/ui/x.ts")).toEqual([]);
  }, 30_000);

  it.each([
    ['import { x } from "@/modules/identity";', "src/shared/ui/a.ts"],
    ['import { x } from "@/app/providers";', "src/shared/layout/a.ts"],
    ['import { x } from "@/modules/library";', "src/shared/layout/RailContent.tsx"],
  ])("forbids %s in src/shared", async (code, file) => {
    expect(await ruleIds(`${code}\nexport { x };\n`, file)).toContain("no-restricted-imports");
  });

  it("forbids relative escapes from src/shared into slices or the app", async () => {
    const code = 'import { x } from "../../modules/identity";\nexport { x };\n';
    expect(await ruleIds(code, "src/shared/ui/a.ts")).toContain("local/no-slice-escape");
    const toApp = 'import { x } from "../../app/providers";\nexport { x };\n';
    expect(await ruleIds(toApp, "src/shared/api/a.ts")).toContain("local/no-slice-escape");
  });

  it("forbids deep imports into another slice, alias and relative", async () => {
    const alias = 'import { x } from "@/modules/identity/components/Form";\nexport { x };\n';
    expect(await ruleIds(alias, "src/modules/account/a.ts")).toContain("local/no-slice-escape");
    const dynamic = 'export const load = () => import("@/modules/identity/components/Form");\n';
    expect(await ruleIds(dynamic, "src/modules/account/a.ts")).toContain("local/no-slice-escape");
    const dynamicRelative = 'export const load = () => import("../identity/internal");\n';
    expect(await ruleIds(dynamicRelative, "src/modules/account/a.ts")).toContain("local/no-slice-escape");
    const relative = 'import { x } from "../identity/components/Form";\nexport { x };\n';
    expect(await ruleIds(relative, "src/modules/account/a.ts")).toContain("local/no-slice-escape");
    const index = 'import { x } from "../identity";\nexport { x };\n';
    expect(await ruleIds(index, "src/modules/account/a.ts")).toEqual([]);
  });

  it.each([
    ['import { x } from "@/modules/chat";', "src/modules/result/a.tsx"],
    ['import { x } from "@/modules/chat";', "src/modules/upload/a.tsx"],
    ['import { x } from "../chat";', "src/modules/result/a.tsx"],
    ['import { x } from "../../chat/useChat";', "src/modules/upload/sub/a.tsx"],
    ['import { x } from "../../modules/chat";', "src/modules/result/a.tsx"],
  ])("forbids the chat slice in the slot holders: %s in %s", async (code, file) => {
    expect(await ruleIds(`${code}\nexport { x };\n`, file)).toContain("no-restricted-imports");
  });

  it("keeps the other slot-holder rules and lets the route layer compose chat", async () => {
    const toApp = 'import { x } from "@/app/providers";\nexport { x };\n';
    expect(await ruleIds(toApp, "src/modules/result/a.ts")).toContain("no-restricted-imports");
    const compose = 'import { CoachChat } from "@/modules/chat";\nimport { SwingThread } from "@/modules/upload";\nexport { CoachChat, SwingThread };\n';
    expect(await ruleIds(compose, "src/app/(app)/swing/[analysisId]/a.tsx")).toEqual([]);
    const own = 'import { x } from "@/modules/result";\nexport { x };\n';
    expect(await ruleIds(own, "src/modules/upload/a.ts")).toEqual([]);
  });

  it("allows a slice to import its own internals through the alias", async () => {
    const own = 'import { x } from "@/modules/account/components/Panel";\nexport { x };\n';
    expect(await ruleIds(own, "src/modules/account/page/a.ts")).toEqual([]);
    const ownDynamic = 'export const load = () => import("@/modules/account/components/Panel");\n';
    expect(await ruleIds(ownDynamic, "src/modules/account/a.ts")).toEqual([]);
  });

  it("forbids a dynamic import of a slice from src/shared", async () => {
    const code = 'export const load = () => import("@/modules/identity");\n';
    expect(await ruleIds(code, "src/shared/ui/a.ts")).toContain("local/no-slice-escape");
  });

  it("fails loudly when openapi.json is missing", async () => {
    const { schemaNames } = await import("../eslint/local-plugin.mjs");
    expect(() => schemaNames(path.join(FRONTEND_DIR, "no-such-openapi.json"))).toThrow(
      "run `uv run python -m app.export_openapi`",
    );
  });

  it("forbids NEXT_PUBLIC_* reads", async () => {
    for (const code of [
      "export const a = process.env.NEXT_PUBLIC_API_URL;\n",
      'export const a = process.env["NEXT_PUBLIC_API_URL"];\n',
      "const { NEXT_PUBLIC_API_URL } = process.env;\nexport { NEXT_PUBLIC_API_URL };\n",
    ]) {
      expect(await ruleIds(code, "src/app/x.ts")).toContain("no-restricted-syntax");
    }
  });

  it('forbids "use server"', async () => {
    expect(await ruleIds('"use server";\n\nexport async function act() {}\n', "src/app/actions.ts")).toContain(
      "no-restricted-syntax",
    );
    const inline = 'export async function act() {\n  "use server";\n}\n';
    expect(await ruleIds(inline, "src/modules/identity/a.ts")).toContain("no-restricted-syntax");
  });

  it.each(["src/app/api/thing/route.ts", "src/app/route.js"])("forbids route handler %s", async (file) => {
    expect(await ruleIds("export async function GET() {\n  return new Response();\n}\n", file)).toContain(
      "local/no-route-handlers",
    );
  });

  it("forbids hand-written types named like API schemas outside src/shared/api", async () => {
    const code = "export interface ConfigOut {\n  mock_mode: boolean;\n}\nexport type ErrorResponse = { error: string };\n";
    const ids = await ruleIds(code, "src/modules/landing/types.ts");
    expect(ids.filter((id) => id === "local/no-handwritten-api-types")).toHaveLength(2);
    expect(await ruleIds(code, "src/shared/api/types.ts")).toEqual([]);
  });
});
