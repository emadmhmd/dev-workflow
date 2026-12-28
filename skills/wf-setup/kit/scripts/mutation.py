#!/usr/bin/env python3
"""mutation.py — language-aware mutants for `evidence.py mutation-run`.

Imported by evidence.py; not a command of its own. A mutant is one small change to one line that
still parses, so a test run that "catches" it has really noticed different behaviour.

Strings, comments, template literals and regex literals are masked first, so only code is changed.
Standard library only.
"""
from __future__ import annotations

import ast
import re

JS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"}
PY = {".py"}
CS = {".cs"}
EXTENSIONS = JS | PY | CS

# Comparisons need spaces around < and > so generics, JSX tags and arrows are left alone.
_COMPARE = [
    (r"(?<=\S )>=(?= \S)", "<"), (r"(?<=\S )<=(?= \S)", ">"),
    (r"(?<=\S )>(?= \S)", "<="), (r"(?<=\S )<(?= \S)", ">="),
]
_JS_OPS = _COMPARE + [
    (r"(?<![=!<>])===(?!=)", "!=="), (r"!==", "==="),
    (r"(?<![=!<>])==(?!=)", "!="), (r"!=(?!=)", "=="),
    (r"&&(?!=)", "||"), (r"\|\|(?!=)", "&&"),
    (r"(?<![\w.$])true(?![\w$]|\s*:)", "false"), (r"(?<![\w.$])false(?![\w$]|\s*:)", "true"),
]
_CS_OPS = _COMPARE + [
    (r"(?<![=!<>])==(?!=)", "!="), (r"!=(?!=)", "=="),
    (r"&&(?!=)", "||"), (r"\|\|(?!=)", "&&"),
    (r"(?<![\w.])true(?!\w)", "false"), (r"(?<![\w.])false(?!\w)", "true"),
]
_PY_OPS = _COMPARE + [
    (r"(?<![=!<>])==(?!=)", "!="), (r"!=", "=="),
    (r"(?<=\s)\+(?=\s)", "-"), (r"(?<=\s)-(?=\s)", "+"),
    (r"\band\b", "or"), (r"\bor\b", "and"),
    (r"\bnot\s+(?!in\b)", ""), (r"\bTrue\b", "False"), (r"\bFalse\b", "True"),
]
_IF = re.compile(r"\bif\s*\(")


def mask(text: str, ext: str) -> str:
    """Same length as `text`, with strings and comments replaced by \\x01 (newlines kept).
    Not by spaces: `<a b="c">` must not look like a comparison."""
    out = list(text)
    i, n = 0, len(text)
    last = ""  # last significant character, to tell a JS regex from a division
    word = ""

    def blank(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = "\x01"

    while i < n:
        c = text[i]
        two = text[i:i + 2]
        if ext in PY:
            if c == "#":
                j = text.find("\n", i)
                j = n if j < 0 else j
                blank(i, j); i = j; continue
            if text[i:i + 3] in ('"""', "'''"):
                j = text.find(text[i:i + 3], i + 3)
                j = n if j < 0 else j + 3
                blank(i, j); i = j; continue
        else:
            if two == "//":
                j = text.find("\n", i)
                j = n if j < 0 else j
                blank(i, j); i = j; continue
            if two == "/*":
                j = text.find("*/", i + 2)
                j = n if j < 0 else j + 2
                blank(i, j); i = j; continue
            if c == "`" and ext in JS:
                j = i + 1
                while j < n and text[j] != "`":
                    j += 2 if text[j] == "\\" else 1
                blank(i, j + 1); i = j + 1; last = "x"; continue
            if c == "/" and ext in JS and (last in "(,=:[!&|?{};+" or word in ("return", "case", "typeof")):
                j, cls = i + 1, False
                while j < n and text[j] != "\n" and (cls or text[j] != "/"):
                    if text[j] == "\\":
                        j += 1
                    elif text[j] == "[":
                        cls = True
                    elif text[j] == "]":
                        cls = False
                    j += 1
                if j < n and text[j] == "/":
                    blank(i, j + 1); i = j + 1; last = "x"; continue
        if c in "\"'":
            j = i + 1
            while j < n and text[j] not in (c, "\n"):
                j += 2 if text[j] == "\\" else 1
            blank(i, j + 1); i = j + 1; last, word = "x", ""; continue
        if c.isalnum() or c in "_$":
            j = i
            while j < n and (text[j].isalnum() or text[j] in "_$"):
                j += 1
            word, last = text[i:j], "x"
            i = j; continue
        if not c.isspace():
            last, word = c, ""
        i += 1
    return "".join(out)


def _negated_if(code: str, line: str):
    """`if (x)` -> `if (!(x))` when the condition closes on the same line."""
    for m in _IF.finditer(code):
        depth = 0
        for k in range(m.end() - 1, len(code)):
            depth += {"(": 1, ")": -1}.get(code[k], 0)
            if depth == 0:
                if code[m.end():k].strip():
                    yield line[:m.end()] + "!(" + line[m.end():k] + ")" + line[k:]
                break


def split_lines(text: str) -> list[str]:
    """Lines as git counts them (only \\n ends a line), endings kept."""
    parts = text.split("\n")
    return [x + "\n" for x in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def mutants(text: str, ext: str, lines: set[int] | None = None) -> list[tuple[int, str]]:
    """[(line index, mutated line)] for the given line indexes (default: all). Every one parses."""
    ext = ext.lower()
    ops = _JS_OPS if ext in JS else _PY_OPS if ext in PY else _CS_OPS if ext in CS else None
    if ops is None:
        return []
    src = split_lines(text)
    code = split_lines(mask(text, ext))
    out = []
    for i, line in enumerate(src):
        if (lines is not None and i not in lines) or i >= len(code):
            continue
        if re.match(r"\s*(import|export\s+(type|interface|\*|\{)|type|interface|declare|using)\b", code[i]):
            continue
        found = [line[:m.start()] + rep + line[m.end():]
                 for rx, rep in ops for m in re.finditer(rx, code[i])]
        if ext in JS:
            found += list(_negated_if(code[i], line))
        for new in dict.fromkeys(found):
            if new == line:
                continue
            if ext in PY:
                try:
                    ast.parse("".join(src[:i] + [new] + src[i + 1:]))
                except (SyntaxError, ValueError):
                    continue
            out.append((i, new))
    return out
