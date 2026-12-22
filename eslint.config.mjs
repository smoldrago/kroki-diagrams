const noComments = {
  create: (context) => ({
    Program() {
      for (const comment of context.sourceCode.getAllComments().filter(({ type }) => type !== "Shebang")) {
        context.report({ loc: comment.loc, message: "Comments are not allowed (CLAUDE.md rule 3)." });
      }
    },
  }),
};

const browser = [
  "window", "document", "navigator", "localStorage", "matchMedia", "requestAnimationFrame",
  "setTimeout", "clearTimeout", "XMLSerializer", "DOMPoint", "ResizeObserver", "console",
];

const globals = (names) => Object.fromEntries(names.map((name) => [name, "readonly"]));

export default [
  { ignores: ["harness-docs/", "docs/changes/", "node_modules/"] },
  {
    languageOptions: { ecmaVersion: 2022 },
    plugins: { local: { rules: { "no-comments": noComments } } },
    rules: {
      complexity: ["error", 8],
      "max-depth": ["error", 3],
      "max-params": ["error", 5],
      "no-undef": "error",
      "no-unused-vars": "error",
      "no-redeclare": "error",
      "no-var": "error",
      "prefer-const": "error",
      eqeqeq: "error",
      "local/no-comments": "error",
    },
  },
  {
    files: ["**/*.js"],
    languageOptions: { sourceType: "script", globals: globals([...browser, "kd"]) },
  },
  {
    files: ["**/base.js"],
    languageOptions: { globals: { kd: "off" } },
    rules: { "no-unused-vars": ["error", { vars: "local" }] },
  },
  {
    files: ["**/*.mjs"],
    languageOptions: { globals: globals(["process", "console", "WebSocket", "setTimeout"]) },
  },
];
