# Development rules

Read `SPEC.md` first. It defines the product. This file defines how you build it. These rules are mandatory. Do not change this file.

Work autonomously until every requirement in `SPEC.md` is done. Do not stop to ask the operator for decisions; make them, and record the important ones in `architecture.md`.

## Units of work

- A **PR** is a local branch named `pr/NNN-short-slug` (NNN = 001, 002, ...). Only the operator pushes to the public remote. Split the work into PRs of a reviewable size.
- A PR is merged into `main` with `git merge --no-ff`, after the full PR workflow below is complete.
- The **e2e script** is one script in the repository (you choose the name) that runs the real tools against the real Kroki server at `KROKI_URL` and checks the real output files.
- For development, use the local Kroki server: `docker compose up -d`, then `KROKI_URL=http://localhost:8010` for the render tool and the e2e script. Leave it running: the operator's installed skill uses the same server. Run only one e2e script at a time against this server, also across worktrees: with three at once, Kroki answered HTTP 504 for Mermaid and most runs failed.

## Rules

1. **No unit or integration test files. No mocks, no fakes, no stubs, no recorded responses, no fixtures that simulate Kroki or any other part of the system.** The real system is the only check. The e2e script is the one exception: it runs the real tools end to end. Every commit needs the lint hook; every merge needs the e2e script, run after the last change. The one exception is a change to `CLAUDE.md` or `architecture.md` alone, which needs only the lint hook (the e2e script checks the README). The skill instructions are product content: the e2e script renders their examples.
2. **Complexity linting as a hook.** Use deterministic linters that limit cyclomatic complexity, for every language in the repository: `ruff` for Python (at least `C901` with max-complexity 8, `PLR0911`, `PLR0912`, `PLR0915`), `eslint` for JavaScript (at least `complexity` 8 and `max-depth`). Run them with suppressions disabled (`ruff check --ignore-noqa`, `eslint --no-inline-config`). Run them as a Claude Code `PostToolUse` hook on file edits in `.claude/settings.json` of this repository, and as a git pre-commit hook through a versioned hooks directory (`git config core.hooksPath`). A commit with lint errors is not allowed.
3. **No comments in code.** No comments and no docstrings in any source file (for example `.py`, `.js`, `.mjs`, `.css`, `.sh`, `.html`). The only documentation of the code is `architecture.md`. Exceptions: a shebang line; CLI `--help` text; the skill instructions (`SKILL.md` and its reference files), because they are product content. Enforce this rule with a deterministic check in the same hooks as rule 2. When a PR changes the structure of the code, it also updates `architecture.md`.
4. **One review pass for bugs.** Before you merge a PR, spawn a subagent with a fresh context to review the PR diff for bugs only (not style). Give the reviewer a time limit of about 10 minutes; a failure that it cannot repeat in that time goes into the report as open. Fix every confirmed bug, then run the e2e script.
5. **A diagram explanation for the human.** For every PR, add a short visual explanation of the change in `docs/changes/NNN-short-slug/`: a diagram source, its render, and the gallery page that the render tool updates. Make it with this product's own render tool as soon as it works. Before that, write a Mermaid source and render it through the Kroki server with `curl`. The diagram shows what the PR changed and how the parts connect, for a human who did not read the code.

## PR workflow

```text
implement -> hooks (rules 2, 3) -> commit
  -> review subagent (rule 4) -> fix -> e2e script
  -> change diagram (rule 5) -> merge --no-ff into main
```

## Finish

When all requirements are done, write a final report in your last message: the PR list, the bugs the reviews found, and what you could not verify in this container.
