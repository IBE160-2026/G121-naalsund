// Public surface of the API layer. Generated types come from `schema.d.ts` (`npm run gen:api`).
export { ApiError, apiGet, apiSend } from "./client";
export type { ClientErrorCode, ErrorCode } from "./client";
export { queryKeys } from "./queryKeys";
export { useConfig } from "./useConfig";
export type { components, paths } from "./schema";

import type { components } from "./schema";

export type ConfigOut = components["schemas"]["ConfigOut"];
export type ConsentOut = components["schemas"]["ConsentOut"];
export type MeOut = components["schemas"]["MeOut"];
export type SignupIn = components["schemas"]["SignupIn"];
