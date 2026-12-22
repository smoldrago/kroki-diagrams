#!/usr/bin/env python3
import argparse
import ast
import io
import re
import shutil
import subprocess
import sys
import tempfile
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUOTED = re.compile(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'")
MARKERS = {".css": r"/\*", ".html": r"<!--|<(script|style)\b[^>]*>(?!\{\{\w+\}\}</)"}
UNLINTED = {".sh", ".bash", ".zsh", ".cjs", ".jsx", ".ts", ".tsx", ".htm", ".pyi", ".scss", ".less"}


def repo_files(root, staged):
    scope = [] if staged else ["-co", "--exclude-standard"]
    command = ["git", "ls-files", "-z", *scope, "--", ".", ":!harness-docs", ":!docs/changes"]
    listed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0")
    return [root / name for name in listed if name and (root / name).is_file()]


def language(path):
    if path.suffix or not path.is_file():
        return path.suffix
    with path.open("rb") as handle:
        first = handle.readline()
    return (".py" if b"python" in first else ".sh") if first.startswith(b"#!") else ""


def comments(path, kind):
    if kind in UNLINTED:
        return ["1: no linter is configured for this language (see architecture.md)"]
    text = re.sub(r"\A#!.*", "", path.read_text(encoding="utf-8-sig"))
    if kind != ".py":
        lines = enumerate(QUOTED.sub('""', line) if kind == ".css" else line for line in text.splitlines())
        return [f"{number + 1}: comment or inline code" for number, line in lines if re.search(MARKERS[kind], line)]
    tokens = tokenize.generate_tokens(io.StringIO(text).readline)
    found = [f"{token.start[0]}: comment" for token in tokens if token.type == tokenize.COMMENT]
    for node in ast.walk(ast.parse(text)):
        value = getattr(node, "value", None) if isinstance(node, ast.Expr) else None
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            found.append(f"{node.lineno}: docstring or string statement")
    return found


def comment_errors(files):
    errors = []
    for path, kind in files.items():
        try:
            errors += [f"{path}:{found}" for found in comments(path, kind)]
        except (SyntaxError, tokenize.TokenError, ValueError, OSError) as error:
            errors.append(f"{path}: cannot check: {error}")
    return errors


def run(command, kinds, files, root):
    paths = [str(path) for path, kind in files.items() if kind in kinds]
    return not paths or subprocess.run(command + paths, cwd=root, stdout=sys.stderr).returncode == 0


def check(root, paths, staged):
    listed = [path.resolve() for path in paths] if paths else repo_files(root, staged)
    files = {path: language(path) for path in listed}
    ok = run(["ruff", "check", "--quiet", "--ignore-noqa", "--config", str(root / "ruff.toml")], [".py"], files, root)
    ok = run(["eslint", "--no-inline-config", "--no-warn-ignored"], [".js", ".mjs"], files, root) and ok
    errors = [f"{path}: not a file" for path in files if not path.is_file()]
    errors += comment_errors({path: kind for path, kind in files.items() if kind in {".py", *MARKERS, *UNLINTED}})
    if errors:
        print("no-comments check failed (CLAUDE.md rule 3):\n  " + "\n  ".join(errors), file=sys.stderr)
    if errors or not ok:
        print("lint failed", file=sys.stderr)
        return 2
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Run the complexity linters (ruff, eslint) and the no-comments check. "
        "Without arguments every tracked and untracked source file of the repository is checked. "
        "When it runs as the git pre-commit hook it checks the staged content instead."
    )
    parser.add_argument("paths", nargs="*", type=Path, help="files to check instead of the whole repository")
    paths = parser.parse_args().paths
    if Path(sys.argv[0]).name != "pre-commit":
        return check(ROOT, paths, False)
    staged = Path(tempfile.mkdtemp(prefix="lint-staged-"))
    try:
        subprocess.run(["git", "checkout-index", "-a", f"--prefix={staged}/"], cwd=ROOT, check=True)
        return check(staged, [], True)
    finally:
        shutil.rmtree(staged, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
