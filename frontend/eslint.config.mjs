import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

import local from "./eslint/local-plugin.mjs";

const SOURCE = ["**/*.{ts,tsx,js,jsx,mjs,cjs,mts}"];

// Boundaries (AR-27): src/app is the only composition root; shared never imports slices or the
// app; a slice imports another slice only through its index (@/modules/<name>).
const sharedImports = {
  patterns: [
    { regex: "^@/(modules|app)(/|$)", message: "src/shared must not import a slice or src/app." },
  ],
};
// Deep imports into another slice (alias, relative or dynamic) are checked by local/no-slice-escape,
// which knows the importing file's own slice.
const moduleImports = {
  patterns: [
    { regex: "^@/app(/|$)", message: "A slice must not import from src/app (the composition root)." },
  ],
};
// The result and upload slices hold the chat slot; only the route layer fills it (Story 6.5).
const slotHolderImports = {
  patterns: [
    ...moduleImports.patterns,
    {
      regex: "^(@/modules/|(\\.\\./)+(modules/)?)chat(/|$)",
      message: "The result and upload slices must not import the chat slice: src/app composes it into the chat slot.",
    },
  ],
};

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    files: SOURCE,
    plugins: { local },
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector:
            "MemberExpression[object.type='MemberExpression'][object.object.name='process'][object.property.name='env'][property.name=/^NEXT_PUBLIC_/]",
          message: "No NEXT_PUBLIC_* variables: runtime config comes from GET /api/config.",
        },
        {
          selector:
            "MemberExpression[object.type='MemberExpression'][object.object.name='process'][object.property.name='env'][property.value=/^NEXT_PUBLIC_/]",
          message: "No NEXT_PUBLIC_* variables: runtime config comes from GET /api/config.",
        },
        {
          selector:
            "VariableDeclarator[init.type='MemberExpression'][init.object.name='process'][init.property.name='env'] > ObjectPattern > Property[key.name=/^NEXT_PUBLIC_/]",
          message: "No NEXT_PUBLIC_* variables: runtime config comes from GET /api/config.",
        },
        {
          selector: "ExpressionStatement[directive='use server']",
          message: 'No server actions ("use server"): call the backend through @/shared/api.',
        },
      ],
      "local/no-slice-escape": "error",
    },
  },
  {
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/shared/api/**"],
    plugins: { local },
    rules: { "local/no-handwritten-api-types": "error" },
  },
  {
    files: ["src/shared/**/*.{ts,tsx,js,jsx}"],
    rules: { "no-restricted-imports": ["error", sharedImports] },
  },
  {
    files: ["src/modules/**/*.{ts,tsx,js,jsx}"],
    rules: { "no-restricted-imports": ["error", moduleImports] },
  },
  {
    files: ["src/modules/{result,upload}/**/*.{ts,tsx,js,jsx}"],
    rules: { "no-restricted-imports": ["error", slotHolderImports] },
  },
  {
    files: ["src/app/**/route.{ts,js,tsx,jsx,mjs,mts}"],
    plugins: { local },
    rules: { "local/no-route-handlers": "error" },
  },
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
  ]),
]);

export default eslintConfig;
