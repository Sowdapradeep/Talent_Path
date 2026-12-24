"""Tutor reply shape: the chat teaches, structured and to the point, never a wall of text.

Every reply uses the same labelled parts:
- a question about an idea or a word:   Explanation, Example, How it works, Practice, Learn tab
- a failing run ("why does it fail?"):  What happened, Why it happens, How to fix it (taught on a similar example), Practice
- "more" / "explain in detail":         the idea explained another way, in more depth

`compose` builds a reply from those parts; `tidy` is applied to every reply (model or offline) and enforces
the limits: prose under MAX_WORDS, code under MAX_CODE_LINES, no repeated paragraphs."""
from __future__ import annotations

import re

MAX_WORDS = 170          # prose words in a normal reply (code is not counted)
MAX_WORDS_DETAILED = 300  # when the learner asked for more detail
MAX_CODE_LINES = 12
MORE_HINT = "Want it explained another way? Reply **more**."

_FENCE = re.compile(r"```[\w+-]*\n[\s\S]*?```")
_MORE = re.compile(r"^\s*(more|tell me more|explain more|more detail|in detail|elaborate|go deeper|explain in detail)\b", re.I)


def wants_more(message: str) -> bool:
    """Return True if the learner asks for more detail ('more', 'tell me more', 'in detail' and similar), so the tutor
    may answer at greater length.
    """
    return bool(_MORE.search(message)) or "in detail" in message.lower() or "more detail" in message.lower()


def trim_code(code: str, max_lines: int = MAX_CODE_LINES) -> str:
    """Shorten code to at most max_lines lines, ending with a 'shortened' comment in the code's own comment style."""
    lines = code.strip("\n").splitlines()
    if len(lines) <= max_lines:
        return "\n".join(lines)
    return "\n".join([*lines[:max_lines], "// ... (shortened)" if any(";" in ln for ln in lines) else "# ... (shortened)"])


def compose(parts: list[tuple[str, str | None]], language: str | None = None, more_hint: bool = True) -> str:
    """parts: (label, body). A body starting with ``` is code; a label 'Steps' with a list body stays a list."""
    out: list[str] = []
    for label, body in parts:
        if not body:
            continue
        body = body.strip()
        if label != "Example" and body[0].islower():
            body = body[0].upper() + body[1:]
        if label == "Example":
            code = body.strip("`")
            fence = language or ""
            out.append("**Example**")
            out.append(f"```{fence}\n{trim_code(code)}\n```")
        elif "\n" in body or label in ("Steps", "How it works"):  # lists keep their own lines under the label
            out.append(f"**{label}**")
            out.append(body)
        else:
            out.append(f"**{label}:** {body}")
    if more_hint:
        out.append(MORE_HINT)
    return "\n\n".join(out)


def _prose_words(text: str) -> int:
    return len(_FENCE.sub(" ", text).split())


def tidy(text: str, detailed: bool = False) -> str:
    """Enforce the limits on any reply: drop repeated paragraphs, shorten long code, cut trailing prose."""
    text = text.strip()
    # shorten every code block
    text = _FENCE.sub(lambda m: _shorten_fence(m.group(0)), text)
    blocks, seen = [], set()
    for b in _split_blocks(text):
        key = re.sub(r"\s+", " ", b.lower()).strip()
        if key and key not in seen:
            seen.add(key)
            blocks.append(b)
    limit = MAX_WORDS_DETAILED if detailed else MAX_WORDS
    kept: list[str] = []
    for b in blocks:
        if _prose_words("\n\n".join([*kept, b])) > limit and kept and not b.startswith("```"):
            # keep a closing question or "Try" line if there is room for it; otherwise stop here
            if b.startswith(("**Practice", "**Learn tab", MORE_HINT)) and _prose_words(b) <= 30:
                kept.append(b)
            continue
        kept.append(b)
    # an Example label must not be left without its code
    if kept and kept[-1] == "**Example**":
        kept.pop()
    return "\n\n".join(kept)


def _shorten_fence(block: str) -> str:
    m = re.match(r"```([\w+-]*)\n([\s\S]*?)```", block)
    if not m:
        return block
    return f"```{m.group(1)}\n{trim_code(m.group(2))}\n```"


def _split_blocks(text: str) -> list[str]:
    """Paragraphs, keeping each fenced code block whole."""
    out: list[str] = []
    pos = 0
    for m in _FENCE.finditer(text):
        out += [p.strip() for p in text[pos:m.start()].split("\n\n") if p.strip()]
        out.append(m.group(0).strip())
        pos = m.end()
    out += [p.strip() for p in text[pos:].split("\n\n") if p.strip()]
    return out
