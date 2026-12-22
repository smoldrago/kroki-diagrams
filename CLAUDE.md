# Development rules

Read `SPEC.md` first. It defines the product. This file defines how you build it. These rules are mandatory. Do not change this file.

Work autonomously until every requirement in `SPEC.md` is done. Do not stop to ask the operator for decisions; make them, and record the important ones in `architecture.md`.

## Units of work

- A **PR** is a local branch named `pr/NNN-short-slug` (NNN = 001, 002, ...). Only the operator pushes to the public remote. Split the work into PRs of a reviewable size.
- A PR is merged into `main` with `git merge --no-ff`, after the full PR workflow below is complete.
- The **e2e script** is one script in the repository (you choose the name) that runs the real tools against the real Kroki server at `KROKI_URL` and checks the real output files.
- For development, use the local Kroki server: `docker compose up -d`, then `KROKI_URL=http://localhost:8010` for the render tool and the e2e script. Leave it running: the operator's installed skill uses the same server.

## Rules

1. **No unit or integration test files. No mocks, no fakes, no stubs, no recorded responses, no fixtures that simulate Kroki or any other part of the system.** The real system is the only check. The e2e script is the one exception: it runs the real tools end to end. Run it before every commit.
2. **Complexity linting as a hook.** Use deterministic linters that limit cyclomatic complexity, for every language in the repository: `ruff` for Python (at least `C901` with max-complexity 8, `PLR0911`, `PLR0912`, `PLR0915`), `eslint` for JavaScript (at least `complexity` 8 and `max-depth`). Run them with suppressions disabled (`ruff check --ignore-noqa`, `eslint --no-inline-config`). Run them as a Claude Code `PostToolUse` hook on file edits in `.claude/settings.json` of this repository, and as a git pre-commit hook through a versioned hooks directory (`git config core.hooksPath`). A commit with lint errors is not allowed.
3. **No comments in code.** No comments and no docstrings in any source file (for example `.py`, `.js`, `.mjs`, `.css`, `.sh`, `.html`). The only documentation of the code is `architecture.md`. Exceptions: a shebang line; CLI `--help` text; the skill instructions (`SKILL.md` and its reference files), because they are product content. Enforce this rule with a deterministic check in the same hooks as rule 2. When a PR changes the structure of the code, it also updates `architecture.md`.
4. **LOC-reduction pass after every PR.** Before you merge a PR, spawn a subagent with a fresh context. Give it `SPEC.md`, `CLAUDE.md`, and the current code. Its task: produce the same behavior with dramatically fewer lines of code. Accept its version only if all of these are true:
   - the e2e script passes, and the e2e script itself was not changed;
   - the CLI interface is unchanged (commands, flags, output files, exit codes);
   - the hooks from rules 2 and 3 pass;
   - the reduction is at least 15% of the product code lines: Python, JavaScript, CSS and HTML under `plugins/` and `tools/`, measured with `cloc --vcs=git --include-lang=Python,JavaScript,CSS,HTML plugins tools`. The e2e script, skill instructions and documentation do not count, and the attempt must not shorten them.
   If one condition fails, discard the attempt completely.
5. **One review pass for bugs.** After rule 4, spawn a subagent with a fresh context to review the PR diff for bugs only (not style). Fix every confirmed bug, then run the e2e script again.
6. **A diagram explanation for the human.** For every PR, add a short visual explanation of the change in `docs/changes/NNN-short-slug/`: a diagram source, its render, and the gallery page that the render tool updates. Make it with this product's own render tool as soon as it works. Before that, write a Mermaid source and render it through the Kroki server with `curl`. The diagram shows what the PR changed and how the parts connect, for a human who did not read the code.

## PR workflow

```text
implement -> hooks (rules 2, 3) -> e2e script -> commit
  -> LOC-reduction subagent (rule 4) -> keep or discard
  -> review subagent (rule 5) -> fix -> e2e script
  -> change diagram (rule 6) -> merge --no-ff into main
```

## Finish

When all requirements are done, write a final report in your last message: the PR list, the LOC-reduction result of each PR (kept or discarded, and why), the bugs the reviews found, and what you could not verify in this container.
