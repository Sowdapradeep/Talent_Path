"""LeetCode-style format for coding questions in assessment mode.

Assessment mode means the diagnostic, topic checks and section checkpoints, and the independent assessment. There,
every coding question must have: Title, Difficulty, Problem Description, Input Format, Output Format, Examples
(each with an Explanation), Constraints, Edge Cases and a Follow-up. A question that fails is not served in
assessment mode. Practice in the Learning Studio and the tutor chat are not held to this format.
"""
from __future__ import annotations

import logging
import re

log = logging.getLogger(__name__)

DIFFICULTY = {1: "Easy", 2: "Medium", 3: "Hard"}

# phrases that explain nothing on their own
VAGUE = ("as shown", "self explanatory", "self-explanatory", "obvious", "see above", "see the example",
         "explained above", "same as above", "trivial", "it works", "output is correct",
         "refer to", "n/a", "tbd", "todo")
MIN_EXPLANATION_CHARS = 40
MIN_EXPLANATION_WORDS = 8
MIN_OUTPUT_FORMAT_CHARS = 10


def _tokens(text: str) -> set[str]:
    return {t.lower() for t in re.findall(r"[A-Za-z0-9]+", text or "") if len(t) >= 1}


def explanation_problem(explanation: str, example: dict) -> str | None:
    """Why an example's explanation is too vague, or None when it explains the example."""
    text = (explanation or "").strip()
    if not text:
        return "has no explanation"
    if len(text) < MIN_EXPLANATION_CHARS or len(text.split()) < MIN_EXPLANATION_WORDS:
        return "explanation is too short to explain how the output is reached"
    low = text.lower()
    for phrase in VAGUE:
        if re.search(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", low):
            return f"explanation is vague ('{phrase}')"
    values = _tokens(example.get("input", "")) | _tokens(example.get("output", ""))
    if values and not (values & _tokens(text)):
        return "explanation doesn't refer to any value from the example's input or output"
    return None


def examples(problem: dict) -> list[dict]:
    """Return the visible test cases of a problem as worked examples (input, output, explanation)."""
    return [{"input": t["input"], "output": t["output"], "explanation": t.get("explanation", "")}
            for t in problem.get("tests", []) if not t.get("hidden")]


def spec(problem: dict) -> dict:
    """The question in LeetCode-style sections, as shown in assessment mode."""
    return {"title": problem.get("title", ""),
            "difficulty": DIFFICULTY.get(problem.get("difficulty"), ""),
            "description": problem.get("statement", ""),
            "input_format": problem.get("input_format", ""),
            "output_format": problem.get("output_format", ""),
            "examples": examples(problem),
            "constraints": list(problem.get("constraints", [])),
            "edge_cases": list(problem.get("edge_cases", [])),
            "follow_up": problem.get("follow_up", "")}


def failures(problem: dict) -> list[str]:
    """Every reason the question fails the assessment format; empty when it passes."""
    s = spec(problem)
    out = []
    for key, label in (("title", "Title"), ("description", "Problem Description"), ("input_format", "Input Format")):
        if not str(s[key]).strip():
            out.append(f"{label} is missing")
    if not s["difficulty"]:
        out.append("Difficulty is missing (must be Easy, Medium or Hard)")
    if len(str(s["output_format"]).strip()) < MIN_OUTPUT_FORMAT_CHARS:
        out.append("Output Format is missing")
    if not s["examples"]:
        out.append("Examples are missing")
    for i, ex in enumerate(s["examples"], 1):
        if (why := explanation_problem(ex["explanation"], ex)):
            out.append(f"Example {i} {why}")
    if not [c for c in s["constraints"] if str(c).strip()]:
        out.append("Constraints are missing")
    if not [c for c in s["edge_cases"] if str(c).strip()]:
        out.append("Edge Cases are missing")
    if not str(s["follow_up"]).strip():
        out.append("Follow-up is missing")
    return out


def passes(problem: dict) -> bool:
    """True when the question may be used in assessment mode. A failing one is logged and left out."""
    why = failures(problem)
    if why:
        log.warning("coding question %s left out of assessment mode: %s", problem.get("id"), "; ".join(why))
    return not why
