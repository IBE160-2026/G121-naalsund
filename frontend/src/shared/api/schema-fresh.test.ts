// @vitest-environment node
// The committed schema.d.ts must match what `npm run gen:api` makes from openapi.json.
import { readFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

import openapiTS, { astToString, COMMENT_HEADER } from "openapi-typescript";
import { describe, expect, it } from "vitest";

const FRONTEND_DIR = path.resolve(__dirname, "../../..");

describe("generated API types", () => {
  it("schema.d.ts is fresh", async () => {
    const ast = await openapiTS(pathToFileURL(path.join(FRONTEND_DIR, "openapi.json")), { silent: true });
    const generated = `${COMMENT_HEADER}${astToString(ast)}`;
    const committed = readFileSync(path.join(FRONTEND_DIR, "src/shared/api/schema.d.ts"), "utf8");
    expect(committed === generated, "src/shared/api/schema.d.ts is stale: run `npm run gen:api`").toBe(true);
  }, 30_000);
});
