"""Structural checks for the Blood declarations and block syntax used in this repository."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SKIPPED = {".git", "private"}
STRING = re.compile(r'r(#*)".*?"\1|"(?:\\.|[^"\\])*"')
FUNCTION = re.compile(r"^(?:pub\s+)?fn\s+\w+\s*\(|^test\s+")
BLOCK = re.compile(r"\b(for|while|loop|if|match|try|catch|else)\b|[{}]")
LOOPS = {"for", "while", "loop"}


def parameter_count(signature):
    depth = 0
    count = 0
    for token in re.findall(r"[():<>]", signature):
        if token == ":" and depth == 1:
            count += 1
        if token in "(<":
            depth += 1
        if token in ")>":
            depth -= 1
            if not depth:
                break
    return count


def check_blocks(body, start):
    stack = []
    pending = ""
    for number, line in enumerate(body, start):
        for match in BLOCK.finditer(line):
            token = match[0]
            if token == "}":
                if stack:
                    stack.pop()
            elif token == "{":
                if pending in LOOPS and LOOPS.intersection(stack):
                    yield number, "nested loop"
                if pending and sum(bool(kind) for kind in stack) >= 2:
                    yield number, "control flow exceeds two levels"
                stack.append(pending)
                pending = ""
            else:
                pending = token


def check_function(lines, start, end):
    if end - start + 1 > 50:
        yield start, "function exceeds 50 lines"
    body = lines[start - 1:end]
    if not body[0].startswith("test ") and parameter_count(" ".join(body)) > 3:
        yield start, "more than three parameters"
    yield from check_blocks(body, start)


def check(source):
    lines = [STRING.sub('""', line) for line in source.splitlines()]
    if len(lines) > 400:
        yield 401, "file exceeds 400 lines"
    start = None
    for number, line in enumerate(lines, 1):
        if "//" in line or "/*" in line:
            yield number, "use names or external documentation instead of comments"
        if re.search(r"\b(?:let|for)\s+[a-zA-Z]\b", line):
            yield number, "single-letter binding"
        if FUNCTION.match(line):
            start = number
        if start and (line == "}" or (start == number and line.endswith("}"))):
            yield from check_function(lines, start, number)
            start = None
    if start:
        yield start, "expected a closing brace at column one"


def blood_sources(root):
    for path in sorted(root.rglob("*.blood")):
        if not SKIPPED.intersection(path.relative_to(root).parts):
            yield path


if __name__ == "__main__":
    errors = [
        f"{path.relative_to(ROOT)}:{number}: {message}"
        for path in blood_sources(ROOT)
        for number, message in check(path.read_text(encoding="utf-8"))
    ]
    if errors:
        sys.exit("\n".join(errors))
    print("Blood structural checks passed.")
