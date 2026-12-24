"""C17 LLM provider interface.

- FakeLLM: deterministic, grounded in curated teaching content; used in development and tests.
- ModelLLM: the same teaching prompts sent to model backends in order: Groq (main),
  then a second Groq key, then xAI Grok (only if configured), then Google Gemini (backup),
  then FakeLLM's curated answer if all of them fail (Section 2.8).

Rules for every provider: never give a complete solution; teach with hints that
increase in specificity; ground answers in the supplied context."""
from __future__ import annotations

import json
import logging
import re
from typing import Protocol

import httpx

from app.ai import reply_format, teaching
from app.config import settings

log = logging.getLogger(__name__)

TUTOR_SYSTEM = (
    "You are E.D.I.T.H., TalentPath's AI tutor. Teach; do not solve. Never output a complete solution to the current exercise. "
    "Use the learner's current concept, exercise, latest code, errors and failed tests from the context. "
    "Prefer a guiding question plus one small, different example. Keep answers short and plain, under 180 words."
)

TUTOR_REPLY_FORMAT = (
    "\nIn this chat you are the learner's teacher: TEACH what they asked, clearly and correctly, so they understand "
    "it and can use it. Do not reply with only hints or guiding questions. (Never write the full solution to the graded "
    "exercise; teach the same technique with a similar example instead.) The Learn tab is their reference; point to "
    "the matching lesson step when there is one.\n"
    "Structure every reply with bold labels, in this order:\n"
    "- **Why we use it:** the problem it solves and what goes wrong without it (1-2 sentences; use the concept's "
    "'why' from the context when it fits the question)\n"
    "- **Explanation:** what it is and why it matters, in plain words (2-4 sentences; define any new term)\n"
    "- **Example** a code block, at most 10 lines, with the output if useful\n"
    "- **How it works** 2-4 numbered points walking through the example line by line\n"
    "- **Practice:** one small, concrete task to do now in the editor\n"
    "- **Learn tab:** the lesson step to re-read (only if one matches)\n"
    "For failing code use: **What happened:** · **Why it happens:** · **How to fix it** (teach the fix on a small "
    "similar example) · **Practice:**.\n"
    "Teach only the current section (given in the context). A question about an earlier topic gets a short refresher, "
    "or a full re-teach if the progress note says it is still weak; a later topic gets \"that comes in section N\" "
    "and a one-line preview; another technology gets a polite redirect to the current topic. Use the progress note "
    "to skip what they have mastered and to revisit what is weak.\n"
    "Under 170 words, not counting code. No introductions, no repeating the question, no closing summary. If the "
    "learner replies 'more', explain it another way in more depth (under 300 words). End with: Want it explained "
    "another way? Reply **more**."
)


def _first_sentences(text: str, n: int) -> str:
    """The first n sentences of a text (the idea in brief, not the whole note)."""
    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return " ".join(parts[:n])


class LLMProvider(Protocol):
    """What the rest of the app needs from an AI provider: tutoring, hints, re-teaching, viva questions, check help,
    lesson steps, check analysis and catalog JSON.
    """
    name: str

    def tutor_reply(self, ctx: dict, message: str) -> str:
        """Answer the learner's message in the tutor chat, using the shared Studio context (topic, task, code, last
        run).
        """
        ...
    def hint(self, ctx: dict, level: int) -> str:
        """Give a hint at level 1 (concept nudge), 2 (point at the failing test or error) or 3 (outline the steps),
        never the solution.
        """
        ...
    def explain(self, ctx: dict, strategy: str) -> str:
        """Re-teach the concept with the given strategy (simpler explanation, worked example or step-by-step trace)."""
        ...
    def rephrase_question(self, question: str, code: str) -> str:
        """Rephrase a viva question so it refers to the candidate's own code, keeping its meaning."""
        ...
    def check_help(self, ctx: dict, message: str) -> str:
        """Help with a topic-check question without giving the answer (asking turns the attempt into practice)."""
        ...
    def lesson_step(self, ctx: dict, step: dict, number: int, total: int) -> str:
        """Write one short step of the tutor's lesson for the topic (step number of total)."""
        ...
    def analyze_check(self, report: dict) -> str:
        """Write a short analysis of a finished check: strengths, weaknesses and one next step."""
        ...
    def reteach(self, ctx: dict) -> str:
        """Write a short re-teach of a topic the learner found hard, from how they did."""
        ...
    def catalog_json(self, system: str, prompt: str) -> str | None:
        """Return the model's JSON for a new technology stack or career role, or None when no model is available."""
        ...


CHECK_HELP_SYSTEM = (
    "You are E.D.I.T.H., TalentPath's AI tutor, answering a learner's doubt during a check. Teach the idea behind the question, "
    "but never reveal, hint at, or eliminate an answer option, and never write code for the task. Use bold labels: "
    "**Why we use it:** (1 sentence) · **Explanation:** (2-3 plain sentences) · **Example** (a small, UNRELATED code "
    "example) · **Now you:** (tell them to apply the idea to the question themselves). Under 140 words, code not counted."
)

RETEACH_SYSTEM = (
    "You are E.D.I.T.H., TalentPath's AI tutor, re-teaching one topic the learner found hard in a check. Start from their own doubts "
    "and mistakes. Use bold labels in this order: **What you asked:** (only if they asked) · **Why we use it:** · "
    "**Explanation:** (plain words, answer their doubt directly) · **Example** (code, at most 10 lines) · "
    "**How it works** (2-4 numbered points) · **Practice:** (one small task). Under 200 words, code not counted."
)


def _fallback_analysis(report: dict) -> str:
    pct = round(report["score"] * 100)
    if report["help_used"]:
        parts = [f"You scored {pct}% on '{report['title']}', but you asked the chatbot {report['help_used']} "
                 f"time(s), so this attempt is practice and does not complete it."]
    else:
        parts = [f"You scored {pct}% on '{report['title']}' on your own "
                 f"({'cleared' if report['passed'] else 'not cleared yet'}; pass mark {round(report['pass_mark'] * 100)}%)."]
    if report["strengths"]:
        parts.append("Strengths: " + "; ".join(s.split(": ", 1)[0] for s in report["strengths"][:3]) + ".")
    if report["weaknesses"]:
        parts.append("Weak: " + "; ".join(w.split(": ", 1)[0] for w in report["weaknesses"][:3]) + ".")
    if report.get("needs_practice"):
        parts.append("Needs practice: " + "; ".join(w.split(": ", 1)[0] for w in report["needs_practice"][:3]) + ".")
    if report.get("doubts"):
        topics = sorted({d["concept"] for d in report["doubts"]})
        parts.append(f"Your questions show the gaps are in {', '.join(topics)}: study the re-teach below for each.")
    if report["passed"]:
        parts.append("Next step: move on to the next item on your roadmap.")
    else:
        parts.append("Next step: work through the re-teach, then retake it without the chatbot.")
    return " ".join(parts)


_WORDS = re.compile(r"[a-z]+")
_STOP = {"what", "is", "a", "an", "the", "of", "in", "by", "to", "do", "does", "how", "i", "me", "mean", "meant",
         "means", "and", "or", "it", "this", "that", "for", "why", "can", "you", "explain", "use", "write", "java", "with"}


def _terms_asked(lower: str) -> list[str]:
    found: list[str] = []
    for term in sorted(teaching.GLOSSARY, key=len, reverse=True):  # "statically typed" before "type"
        if re.search(rf"\b{re.escape(term)}s?\b", lower) and not any(term in f for f in found):
            found.append(term)
    return found


def _lesson_step(lower: str, lesson: dict) -> tuple[dict | None, int]:
    """The lesson step that best matches the question, with its match score."""
    asked = {w for w in _WORDS.findall(lower) if w not in _STOP and len(w) > 2}
    best, best_score = None, 0
    for sec in lesson.get("sections") or []:
        text = f"{sec['heading']} {sec['body']} {' '.join(sec.get('notes') or [])}".lower()
        score = sum(2 if w in sec["heading"].lower() else 1 for w in asked if re.search(rf"\b{w}", text))
        if score > best_score:
            best, best_score = sec, score
    return best, best_score


def _sentences(text: str, n: int) -> str:
    """The first n sentences; a full stop inside `inline code` does not end a sentence."""
    spans: list[str] = []
    masked = re.sub(r"`[^`]*`", lambda m: spans.append(m.group(0)) or f"\x00{len(spans) - 1}\x00", (text or "").strip())
    parts = re.split(r"(?<=[.!?])\s+", masked)
    out = " ".join(parts[:n]).strip()
    return re.sub(r"\x00(\d+)\x00", lambda m: spans[int(m.group(1))], out)


def _not_a_repeat(reply: str, ctx: dict, lesson: dict) -> str:
    """Never send the learner the exact reply they just got: move them on to a lesson step they have not seen."""
    previous = [h["content"] for h in ctx.get("history") or [] if h["author"] == "tutor"]
    if reply not in previous:
        return reply
    for sec in lesson.get("sections") or []:
        if sec["heading"] not in "".join(previous):
            return reply_format.compose([("Next step", f"{sec['heading']}. {sec['body']}"), ("Example", sec.get("code")),
                                         ("How it works", "\n".join(f"{i}. {n}" for i, n in
                                                                    enumerate((sec.get("notes") or [])[:3], 1)) or None),
                                         ("Practice", "Type this example yourself and run it.")],
                                        lesson.get("code_language"), more_hint=False)
    return ("I gave you that explanation already. Tell me which word or line is unclear, or paste the code you "
            "tried, and I will explain that part.")


def catalog_lesson(cid: str) -> dict:
    """Return the curated lesson content of a concept from the catalog (empty when there is none)."""
    from app.core import catalog  # local: catalog is a core module, the AI layer only reads its data
    return catalog.lesson_content(cid) or {}


def catalog_why(cid: str) -> str | None:
    """Return the catalog's 'why we use it' text for a concept."""
    from app.core import catalog
    return catalog.why(cid)


def catalog_starter(cid: str) -> str | None:
    """Return the catalog's starter code for a concept's practice task."""
    from app.core import catalog
    return catalog.starter(cid)


def _guess_language(cid: str) -> str | None:
    return {"python": "python", "javascript": "javascript", "java": "java"}.get(cid.split(".", 1)[0])


def _mentions(lower: str, name: str, cid: str) -> bool:
    words = [name.lower()]
    tail = cid.split(".", 1)[-1].replace("-", " ")
    if len(tail) >= 5:
        words.append(tail)
    return any(len(w) >= 5 and re.search(rf"\b{re.escape(w)}", lower) for w in words)


def _outside_section(lower: str, ctx: dict) -> str | None:
    """The agreed rules for a question about a topic outside the current section (see core/section_pack.py)."""
    sec = ctx.get("section")
    current = (ctx.get("concept") or {}).get("id")
    if not sec:
        return None
    in_section = {t["id"] for t in sec["topics"]}
    for t in ctx.get("roadmap_topics") or []:
        if t["id"] in in_section or t["id"] == current or not _mentions(lower, t["name"], t["id"]):
            continue
        if t["section"] < sec["number"]:
            if t["state"] in ("not_understood", "partial"):  # still weak: bring it back in and teach it properly
                return reply_format.compose([
                    ("Back to an earlier topic", f"**{t['name']}** is from section {t['section']}, and it is still weak for "
                                                 f"you, so let's go over it properly before we continue."),
                    ("Why we use it", t.get("why")),
                    ("Explanation", t.get("key_idea")),
                    ("Example", teaching.EXAMPLES.get(t["id"]) or catalog_starter(t["id"])),
                    ("Practice", f"Open {t['name']} in the Studio and redo its practice, then come back to section {sec['number']}.")],
                    _guess_language(t["id"]))
            return reply_format.compose([
                ("Quick refresher", f"**{t['name']}** (section {t['section']}): {t.get('key_idea', '')}"),
                ("Why we use it", t.get("why")),
                ("Learn tab", f"open {t['name']} in the Studio for the full lesson")], more_hint=False)
        return reply_format.compose([
            ("Coming later", f"**{t['name']}** comes in section {t['section']}. In one line: "
                             f"{_sentences(t.get('why') or t.get('key_idea', ''), 1)}"),
            ("For now", f"Let's finish section {sec['number']} first: it is what {t['name']} builds on.")], more_hint=False)
    current_tech = (ctx.get("concept") or {}).get("technology_name", "")
    for tech in ctx.get("other_technologies") or []:
        if len(tech) >= 3 and re.search(rf"\b{re.escape(tech.lower())}\b", lower) and tech.lower() != current_tech.lower():
            topic = (ctx.get("concept") or {}).get("name", "this topic")
            return reply_format.compose([
                ("Different stack", f"{tech} is not part of this roadmap, so I will not teach it here."),
                ("For now", f"Let's stay with **{topic}** in section {sec['number']}. Ask me anything about it.")], more_hint=False)
    return None


class FakeLLM:
    """The built-in curated tutor: deterministic answers from curated teaching content. Used in development and tests,
    and as the fallback when no AI model answers.
    """
    name = "fake"

    def _concept(self, ctx: dict) -> tuple[str, str, str]:
        c = ctx.get("concept") or {}
        return c.get("id", ""), c.get("name", "this concept"), c.get("notes", "")

    def tutor_reply(self, ctx: dict, message: str) -> str:
        """Offline tutor: the chat TEACHES (the Learn tab is the reference). Every reply explains the idea, shows it in
        code, walks through that code and ends with a small practice task, filled from the glossary, the lesson steps,
        the curated examples and the learner's own run. Never the full answer to the graded exercise."""
        cid, name, notes = self._concept(ctx)
        run = (ctx.get("last_submission") or {}).get("result") or {}
        error_type = run.get("error_type")
        lower = message.lower()
        concept = ctx.get("concept") or {}
        lesson = ctx.get("lesson") or {}
        code_lang = lesson.get("code_language") or concept.get("language")
        where = "in the editor" if concept.get("language") else "in your own setup"

        # 1. failing code: teach what the error means and how that kind of bug is fixed, on a similar example
        failing = next((t for t in run.get("tests", []) if not t["passed"] and not t["hidden"]), None)
        if error_type and any(w in lower for w in ("error", "fail", "wrong", "why", "not work", "help", "bug")):
            return reply_format.compose([
                ("What happened", f"Your last run stopped with **{error_type}**."),
                ("Why it happens", teaching.ERROR_TIPS.get(error_type, "the line named at the end of the traceback did "
                                                                       "something the language does not allow.")),
                ("How to fix it", f"Here is the safe pattern for {name.lower()}, on a different example:"),
                ("Example", teaching.EXAMPLES.get(cid) or concept.get("starter")),
                ("Practice", "Find the line from the traceback in your code, apply the same pattern there, and run the tests again.")],
                code_lang)
        if failing and any(w in lower for w in ("fail", "wrong", "why", "not work", "help", "bug", "output")):
            return reply_format.compose([
                ("What happened", f"For input `{failing['input']!r}` your program printed `{failing['actual']!r}`, "
                                  f"but `{failing['expected']!r}` was expected."),
                ("Why it happens", "Somewhere a value changes differently from what you intended. The output tells you "
                                   "the result is wrong, not where: you find that by tracing."),
                ("How to fix it", "1. Add a print of the main variable inside your loop.\n"
                                  "2. Run with that input and compare each printed value with what you expect.\n"
                                  "3. The first line where they differ is the bug: fix that line."),
                ("Practice", "Do the trace now, then remove the debug prints once the tests pass.")], code_lang)

        outside = _outside_section(lower, ctx)
        if outside:
            return outside

        terms = _terms_asked(lower)
        step, step_score = _lesson_step(lower, lesson)
        step = step if step_score >= 1 else None
        example = (step or {}).get("code") or teaching.EXAMPLES.get(cid) or concept.get("starter")
        if not example and terms and lesson.get("sections"):  # a word from the basics: show it in the first program
            example = lesson["sections"][0].get("code")
            step = step or lesson["sections"][0]

        # what the explanation says: the words asked about, then the lesson step or the concept itself
        explanation = " ".join(teaching.GLOSSARY[t] for t in terms[:2])
        if step and not terms:
            explanation = f"{step['body']} {_sentences(notes, 1)}"
        explanation = explanation or f"{notes} {_sentences(teaching.ANALOGIES.get(cid, ''), 1)}"
        walkthrough = "\n".join(f"{i}. {n}" for i, n in enumerate(((step or {}).get("notes") or [])[:3], 1))
        output = (step or {}).get("output")
        practice = (f"Type the example yourself {where} (do not copy it), run it and check you get `{output.splitlines()[0]}`. "
                    f"Then change one value and predict the new output before running again."
                    if output else f"Type the example yourself {where}, run it, then change one value and predict the output.")
        learn_ref = f"step {step['heading']}" if step and lesson.get("sections") else None
        # why we use it comes first: the word asked about, else the topic (data/why.json)
        term_why = next((teaching.WHY_TERMS.get(t) for t in terms if teaching.WHY_TERMS.get(t)), None)
        why = term_why or concept.get("why")

        if reply_format.wants_more(message):  # explain it another way, in more depth
            return reply_format.compose([
                ("Why we use it", concept.get("why") or why),
                ("Explanation", f"{notes} {teaching.ANALOGIES.get(cid, '')}".strip()),
                ("Example", example),
                ("How it works", walkthrough or None),
                ("Practice", practice),
                ("Learn tab", learn_ref)], code_lang, more_hint=False)

        reply = reply_format.compose([
            ("Why we use it", why),
            ("Explanation", explanation),
            ("Example", example),
            ("How it works", walkthrough or None),
            ("Practice", practice),
            ("Learn tab", learn_ref)], code_lang)
        return _not_a_repeat(reply, ctx, lesson)

    def hint(self, ctx: dict, level: int) -> str:
        """Give a curated hint: level 1 the concept, level 2 the failing test or error from the last run, level 3 the
        steps to take.
        """
        cid, name, notes = self._concept(ctx)
        problem = ctx.get("problem") or {}
        run = (ctx.get("last_submission") or {}).get("result") or {}
        if level <= 1:
            return f"Hint 1 (concept): this exercise is about {name}. {notes.split('. ')[0]}. Which part of the problem needs that?"
        if level == 2:
            failing = next((t for t in run.get("tests", []) if not t["passed"] and not t["hidden"]), None)
            if failing:
                return (f"Hint 2 (your test): input {failing['input']!r} gave {failing['actual']!r}, expected "
                        f"{failing['expected']!r}. Find where those values diverge.")
            if run.get("error_type"):
                return f"Hint 2 (your error): {run['error_type']} means {teaching.ERROR_TIPS.get(run['error_type'], 'look at the traceback line')}"
            return f"Hint 2 (plan): write down, in words, the steps to solve '{problem.get('title', 'the task')}' before coding."
        example = teaching.EXAMPLES.get(cid)
        tail = f"\n\nA similar (not identical) pattern:\n{example}" if example else ""
        return ("Hint 3 (structure): 1) read and parse the input, 2) build the data structure this concept is about, "
                "3) walk through it to produce the output in the required order." + tail)

    def explain(self, ctx: dict, strategy: str) -> str:
        """Re-teach the concept from its curated notes in the chosen strategy, naming the weakness reasons."""
        cid, name, notes = self._concept(ctx)
        weak = ctx.get("weakness") or {}
        why = "; ".join(weak.get("reasons", []))
        intro = f"I noticed you are struggling with {name}" + (f" ({why})" if why else "") + ". Let's try a different way."
        if strategy == "simpler_explanation":
            body = teaching.ANALOGIES.get(cid, f"In simple words: {notes}")
        elif strategy == "worked_example":
            ex = teaching.EXAMPLES.get(cid)
            body = f"Here is a small worked example:\n\n{ex}\n\nRead it line by line and predict the output before running it." if ex else notes
        else:
            tr = teaching.TRACES.get(cid) or teaching.EXAMPLES.get(cid) or notes
            body = f"Let's trace it step by step:\n\n{tr}"
        err = weak.get("error_type")
        if err in teaching.ERROR_TIPS:
            body += f"\n\nAbout the {err} you keep seeing: {teaching.ERROR_TIPS[err]}"
        return f"{intro}\n\n{body}"

    def rephrase_question(self, question: str, code: str) -> str:
        """Return the viva question unchanged (offline there is nothing to rephrase with)."""
        return question

    def viva_questions(self, system: str, prompt: str) -> str | None:
        """Return None: offline, the viva uses its templates, which quote the candidate's own code."""
        return None  # offline: the viva uses its templates, which quote the candidate's own code

    def viva_mark(self, question: str, rubric: list, answer: str) -> float | None:
        """Return None: offline, the key-idea rubric marks the answer."""
        return None  # offline: the key-idea rubric marks the answer

    def catalog_json(self, system: str, prompt: str) -> str | None:
        """Return None: a new stack or role needs the AI model, so nothing is invented from templates."""
        return None  # offline: a new stack or role needs the AI model; nothing is invented from templates

    def lesson_step(self, ctx: dict, step: dict, number: int, total: int) -> str:
        """One short step of the tutor's lesson (the idea, one lesson step, mistakes to avoid, or the task). Each step is
        a few lines and ends by inviting a question or the next step, never the whole lesson in one message."""
        _cid, name, notes = self._concept(ctx)
        c = ctx.get("concept") or {}
        lesson = ctx.get("lesson") or {}
        kind = step.get("kind")
        more = "Press **Next step** when you are ready, or ask me anything about this."
        if kind == "idea":
            who = (ctx.get("learner") or {}).get("name", "there")
            parts = [f"Hi {who}! Let's start **{c.get('technology_name', 'this stack')}**: {name}."]
            if c.get("why"):
                parts.append(f"**Why we use it:** {c['why']}")
            parts.append(f"**The idea:** {_first_sentences(lesson.get('analogy') or lesson.get('intro') or notes, 2)}")
            parts.append(f"We will go through it in {total} short steps. {more}")
        elif kind == "section":
            heading = re.sub(r"^\d+\.\s*", "", step.get("heading", ""))
            parts = [f"**Step {number} of {total}: {heading}**", step.get("body", "")]
            if step.get("code"):
                parts.append(f"```{lesson.get('code_language') or ''}\n{step['code']}\n```")
                if step.get("output"):
                    parts.append(f"It prints: `{step['output'].splitlines()[0]}`")
                parts.append("**Quick check:** type it in the editor yourself and run it. Does it print what you expected?")
            else:
                parts.append("**Quick check:** can you say this step in one sentence of your own?")
            parts.append(more)
        elif kind == "example":
            fence = step.get("language") if step.get("language") in ("javascript", "java") else "python"
            point = (lesson.get("key_points") or [notes])[0]
            parts = [f"**Step {number} of {total}: see it in code**", f"```{fence}\n{step.get('code', '').strip()}\n```",
                     f"**What to notice:** {point}",
                     "**Quick check:** before you run it, what do you think it prints?", more]
        elif kind == "watch_out":
            parts = [f"**Step {number} of {total}: common mistakes**",
                     "\n".join(f"- {w}" for w in step.get("points") or []), more]
        else:
            task = step.get("task") or {}
            if task.get("kind") == "write":
                parts = [f"**Your turn:** {task['statement']}"]
            elif task.get("kind") == "exercise":
                parts = [f"**Your turn:** open the exercise **{task['title']}** under Learn & practise. "
                         f"{task['statement']} Write it in the editor and press Submit to run the tests."]
            elif task.get("kind") == "scratch":
                parts = [f"**Your turn:** the example is already in the editor. Press Run code, then: {task['statement']}"]
            else:
                parts = ["**Your turn:** read the key points under Learn & practise, then take the quick check."]
            parts.append("Ask me whenever you are stuck: I explain and give hints, but you write the code.")
        return "\n\n".join(p for p in parts if p)

    def check_help(self, ctx: dict, message: str) -> str:
        """Teach the idea behind a check question, on an unrelated example; never the answer."""
        c = ctx.get("concept") or {}
        cid = c.get("id", "")
        lesson = catalog_lesson(cid)
        example = teaching.EXAMPLES.get(cid) or ((lesson.get("sections") or [{}])[0].get("code"))
        return reply_format.compose([
            ("Why we use it", c.get("why") or catalog_why(cid)),
            ("Explanation", f"This question is about {c.get('name', 'this topic')}. {c.get('notes', '')}"),
            ("Example", example),
            ("Now you", "Re-read the question and apply this idea to it yourself. I cannot tell you the answer, "
                        "but you can ask me about any word you do not understand.")],
            lesson.get("language") or c.get("language"), more_hint=False)

    def reteach(self, ctx: dict) -> str:
        """Re-teach one weak topic after a check: start from the learner's doubts, then why, idea, example, practice."""
        c = ctx.get("concept") or {}
        cid = c.get("id", "")
        lesson = ctx.get("lesson") or {}
        sec = (lesson.get("sections") or [None])[0]
        example = teaching.EXAMPLES.get(cid) or (sec or {}).get("code") or catalog_starter(cid)
        doubts = ctx.get("doubts") or []
        walk = "\n".join(f"{i}. {n}" for i, n in enumerate(((sec or {}).get("notes") or [])[:3], 1))
        explanation = c.get("notes", "")
        if cid in teaching.ANALOGIES:
            explanation += " " + _sentences(teaching.ANALOGIES[cid], 2)
        practice = ((lesson.get("try") or {}).get("statement")
                    or "Type the example yourself, run it, then change one value and predict the new output.")
        return reply_format.compose([
            ("What you asked", "; ".join(f"\"{d[:140]}\"" for d in doubts[:2]) if doubts else None),
            ("Why we use it", c.get("why")),
            ("Explanation", explanation),
            ("Example", example),
            ("How it works", walk or None),
            ("Practice", practice)], lesson.get("language") or c.get("language") or _guess_language(cid), more_hint=False)

    def analyze_check(self, report: dict) -> str:
        """Write the check analysis from fixed rules (no AI)."""
        return _fallback_analysis(report)


class ModelBackend(Protocol):
    """One AI model service (Groq, Grok or Gemini) that turns a system prompt and a prompt into text."""
    name: str

    def generate(self, system: str, prompt: str, max_tokens: int = 600, temperature: float = 0.4,
                 timeout: float | None = None) -> str:
        """Return the model's text for the system prompt and prompt, within the token, temperature and time limits."""
        ...


class GrokBackend:
    """xAI Grok, through its OpenAI-compatible chat completions API. Optional; used after Groq when XAI_API_KEY is set."""
    name = "grok"

    def __init__(self, api_key: str, model: str, base_url: str = "https://api.x.ai/v1",
                 client: httpx.Client | None = None) -> None:
        self.api_key, self.model, self.base_url = api_key, model, base_url.rstrip("/")
        self.client = client or httpx.Client(timeout=20)

    def _reasoning(self) -> dict:
        """Extra request fields and token headroom for a model that thinks before it answers (none here)."""
        return {}

    def generate(self, system: str, prompt: str, max_tokens: int = 600, temperature: float = 0.4,
                 timeout: float | None = None) -> str:
        """Call the OpenAI-compatible chat completions API (used for xAI Grok and, through GroqBackend, for Groq) and
        return the reply text.
        """
        extra = self._reasoning()
        headroom = extra.pop("headroom", 0)
        r = self.client.post(f"{self.base_url}/chat/completions",
                             headers={"Authorization": f"Bearer {self.api_key}"},
                             json={"model": self.model, "temperature": temperature,
                                   "max_tokens": max_tokens + headroom, **extra,
                                   "messages": [{"role": "system", "content": system},
                                                {"role": "user", "content": prompt}]},
                             **({"timeout": timeout} if timeout else {}))
        r.raise_for_status()
        choice = r.json()["choices"][0]
        text = choice["message"]["content"]
        if not text or not text.strip():
            raise ValueError(f"empty {self.name} response")
        if choice.get("finish_reason") == "length":  # cut off mid-answer: let the next backend answer instead
            raise ValueError(f"{self.name} response cut off at the token limit")
        return text.strip()


class GroqBackend(GrokBackend):
    """Groq (fast hosted open models), through its OpenAI-compatible chat completions API."""
    name = "groq"

    def __init__(self, api_key: str, model: str, base_url: str = "https://api.groq.com/openai/v1",
                 client: httpx.Client | None = None) -> None:
        super().__init__(api_key, model, base_url, client)

    def _reasoning(self) -> dict:
        """gpt-oss models reason before answering, and the reasoning counts against max_tokens: with the plain limit a
        short answer (a viva mark has 60) came back empty. Ask for brief reasoning and leave room for it."""
        if "gpt-oss" in self.model:
            return {"reasoning_effort": "low", "headroom": 1024}
        return {}


class GeminiBackend:
    """Google Gemini (REST). The backup model."""
    name = "gemini"

    def __init__(self, api_key: str, model: str, client: httpx.Client | None = None) -> None:
        self.api_key, self.model = api_key, model
        self.client = client or httpx.Client(timeout=20)

    def generate(self, system: str, prompt: str, max_tokens: int = 600, temperature: float = 0.4,
                 timeout: float | None = None) -> str:
        """Call Google Gemini's generateContent API and return the reply text."""
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}}
        r = self.client.post(url, headers={"x-goog-api-key": self.api_key}, json=body,
                             **({"timeout": timeout} if timeout else {}))
        r.raise_for_status()
        cand = r.json()["candidates"][0]
        text = cand["content"]["parts"][0]["text"]
        if not text or not text.strip():
            raise ValueError("empty Gemini response")
        if cand.get("finishReason") == "MAX_TOKENS":  # cut off mid-answer: the curated fallback is better
            raise ValueError("Gemini response cut off at the token limit")
        return text.strip()


class ModelLLM:
    """Teaching prompts over an ordered list of model backends (Groq, Grok, Gemini; each as the next one's backup).

    Each call tries the backends in order; if every backend fails, the curated FakeLLM
    answer is used, so learning never blocks on a model outage (Section 2.8)."""

    def __init__(self, backends: list[ModelBackend]) -> None:
        if not backends:
            raise ValueError("ModelLLM needs at least one backend")
        self.backends = backends
        self.name = "+".join(b.name for b in backends)
        self.fallback = FakeLLM()
        self.last_backend: str | None = None  # which backend produced the latest answer ("curated" if none)

    def _generate(self, system: str, prompt: str, bulk: bool = False, **kw) -> str:
        """Try the backends in order. Long content generation (bulk) starts with a backend marked bulk_first (the
        second Groq key), so it does not use up the rate limit of the key the tutor answers with."""
        errors = []
        order = self.backends
        if bulk:
            order = sorted(self.backends, key=lambda b: not getattr(b, "bulk_first", False))
        for b in order:
            try:
                text = b.generate(system, prompt, **kw)
                self.last_backend = b.name
                return text
            except Exception as exc:  # try the next backend
                log.warning("%s unavailable: %s", b.name, exc)
                errors.append(f"{b.name}: {exc}")
        raise RuntimeError("; ".join(errors))

    @staticmethod
    def _context_block(ctx: dict) -> str:
        sub = ctx.get("last_submission") or {}
        run = sub.get("result") or {}
        visible_fail = [t for t in run.get("tests", []) if not t["passed"] and not t["hidden"]]
        return (f"Concept: {ctx.get('concept')}\nExercise: {(ctx.get('problem') or {}).get('statement')}\n"
                f"Latest code:\n{sub.get('code', '(none)')}\nRun status: {run.get('status')} error: {run.get('error')}\n"
                f"Failed visible tests: {visible_fail}\nMastery: {ctx.get('mastery')}\n"
                f"Retrieved notes: {[r['text'] for r in ctx.get('retrieved', [])]}\n"
                f"Recent conversation: {ctx.get('history', [])[-6:]}\n"
                f"Current section: {ctx.get('section')}\nProgress note: {ctx.get('progress_note')}\n"
                f"Other roadmap topics by section: {[(t['name'], t['section']) for t in ctx.get('roadmap_topics') or []]}")

    def _safe(self, fn, fallback):
        try:
            return fn()
        except Exception as exc:  # degrade gracefully, never block learning
            log.warning("All models unavailable, using curated fallback: %s", exc)
            self.last_backend = "curated"
            return fallback()

    def tutor_reply(self, ctx: dict, message: str) -> str:
        """Answer in the tutor chat with the AI model, in the tutor's short reply format; on failure the curated tutor
        answers.
        """
        return self._safe(lambda: self._generate(TUTOR_SYSTEM + TUTOR_REPLY_FORMAT,
                                                 f"{self._context_block(ctx)}\n\nLearner: {message}"),
                          lambda: self.fallback.tutor_reply(ctx, message))

    def hint(self, ctx: dict, level: int) -> str:
        """Give a level 1–3 hint with the AI model without writing the solution; on failure the curated hint."""
        p = (f"{self._context_block(ctx)}\n\nGive hint level {level} of 3 (1 = concept nudge, 2 = point at the failing "
             f"test or error, 3 = outline the steps). Do not write the solution.")
        return self._safe(lambda: self._generate(TUTOR_SYSTEM, p), lambda: self.fallback.hint(ctx, level))

    def explain(self, ctx: dict, strategy: str) -> str:
        """Re-teach the concept with the AI model in the chosen strategy, using the weakness evidence; on failure the
        curated explanation.
        """
        p = (f"{self._context_block(ctx)}\nWeakness evidence: {ctx.get('weakness')}\n\nTeach this concept again using "
             f"the strategy '{strategy}' (simpler_explanation = everyday analogy; worked_example = a small different "
             f"example; step_by_step_trace = trace values line by line). Do not solve the exercise.")
        return self._safe(lambda: self._generate(TUTOR_SYSTEM, p), lambda: self.fallback.explain(ctx, strategy))

    def lesson_step(self, ctx: dict, step: dict, number: int, total: int) -> str:
        """Write one short, personal lesson step with the AI model; on failure the curated step."""
        c = ctx.get("concept") or {}
        lesson = ctx.get("lesson") or {}
        name, tech = c.get("name"), c.get("technology_name")
        who = (ctx.get("learner") or {}).get("name", "there")
        kind = step.get("kind")
        focus = {
            "idea": (f"Greet {who} by first name and say \"Let's start {tech}: {name}\". Say why we use it: {c.get('why')}. "
                     f"Then explain only the core idea in plain words with an everyday comparison. No code yet."),
            "section": f"Teach only this step, with its code explained line by line in simple words: {step}",
            "example": f"Show this small example and explain what each line does: {step.get('code')}",
            "watch_out": f"Explain these common mistakes briefly, one line each: {step.get('points')}",
            "task": (f"Tell the learner exactly what to do next in the editor: {lesson.get('task')}. "
                     f"Say you will give hints, not the answer. The editor's buttons are named exactly "
                     f"**Run code** (runs the program, no grading) and **Submit** (runs the graded tests)."),
        }.get(kind, "")
        p = (f"You are teaching step {number} of {total} of a lesson on {name} ({tech}). {focus}\n"
             f"Topic notes: {c.get('notes')}\n"
             "Rules: at most 90 words, one idea only, do not preview later steps."
             + ("" if kind == "task" else " End with one short question that checks understanding, then the line: "
                                           "Press **Next step** when you are ready."))
        return self._safe(lambda: self._generate(TUTOR_SYSTEM, p), lambda: self.fallback.lesson_step(ctx, step, number, total))

    def check_help(self, ctx: dict, message: str) -> str:
        """Help with a topic-check question with the AI model without giving the answer; on failure the curated help."""
        q = ctx.get("question") or {}
        p = (f"Concept: {ctx.get('concept')}\nQuestion the learner is answering: {q.get('prompt')}\n"
             + (f"Learner's code so far:\n{ctx['code']}\n" if ctx.get("code") else "")
             + f"Learner asks: {message}")
        return self._safe(lambda: self._generate(CHECK_HELP_SYSTEM, p), lambda: self.fallback.check_help(ctx, message))

    def analyze_check(self, report: dict) -> str:
        """Write a short, encouraging analysis of a finished check with the AI model (under 120 words); on failure the
        rule-based analysis.
        """
        p = ("Write a short, encouraging analysis (under 120 words) of this assessment: strengths, weaknesses, and one "
             "concrete next step. Any chatbot use makes the attempt practice that completes nothing; use the "
             "learner's questions (doubts) to name what they do not understand yet, and end by telling them to "
             "retake it on their own. Data:\n"
             + str({k: report[k] for k in ("title", "score", "passed", "pass_mark", "help_used", "strengths",
                                            "weaknesses", "by_concept", "doubts")}))
        return self._safe(lambda: self._generate("You are a fair, supportive learning coach.", p),
                          lambda: _fallback_analysis(report))

    def viva_questions(self, system: str, prompt: str) -> str | None:
        """The 15 viva questions as JSON (validated by core/viva_plan.py). One call, room for the whole answer."""
        return self._safe(lambda: self._generate(system, prompt, bulk=True, max_tokens=3000, temperature=0.2), lambda: None)

    def catalog_json(self, system: str, prompt: str) -> str | None:
        """A new technology stack or career role as JSON (validated by core/catalog_ai.py). Long answer, so a
        larger token budget and a longer wait. None if no model answered: nothing is invented offline."""
        return self._safe(lambda: self._generate(system, prompt, bulk=True, max_tokens=8000, temperature=0.3,
                                                       timeout=120),
                          lambda: None)

    def viva_mark(self, question: str, rubric: list, answer: str) -> float | None:
        """Mark a spoken viva answer by meaning against its key ideas. None if no model answered."""
        p = (f"Viva question: {question}\nKey ideas a good answer contains (each a group of equivalent words): {rubric}\n"
             f"Candidate's answer (speech-to-text, may contain transcription slips): {answer}\n"
             "Score 0 to 1: the share of key ideas the answer expresses correctly, in any wording. Ignore grammar, "
             "accent and transcription slips; technical content only. Reply with JSON only: {\"score\": <number>}")
        raw = self._safe(lambda: self._generate("You are a fair, strict technical examiner.", p, max_tokens=60,
                                                temperature=0.0), lambda: None)
        try:
            return float(json.loads(raw[raw.find("{"): raw.rfind("}") + 1])["score"]) if raw else None
        except (ValueError, KeyError, TypeError):
            return None

    def reteach(self, ctx: dict) -> str:
        """Write a short re-teach of a hard topic with the AI model; on failure the curated re-teach."""
        c = ctx.get("concept") or {}
        p = (f"Topic: {c.get('name')} ({c.get('id')}). Notes: {c.get('notes')}\nWhy we use it: {c.get('why')}\n"
             f"How the learner did: {ctx.get('label')} ({'; '.join(ctx.get('reasons') or [])})\n"
             f"Their doubts during the check: {ctx.get('doubts')}\n"
             f"Lesson outline to teach from: {[ (s.get('heading'), s.get('body')) for s in (ctx.get('lesson') or {}).get('sections', [])][:4]}")
        return self._safe(lambda: self._generate(RETEACH_SYSTEM, p), lambda: self.fallback.reteach(ctx))

    def rephrase_question(self, question: str, code: str) -> str:
        """Rephrase a viva question to refer to the candidate's code with the AI model; on failure the question is kept
        as it is.
        """
        p = (f"Rephrase this viva question so it refers to the candidate's actual code. Keep its meaning; one sentence."
             f"\nQuestion: {question}\nCode:\n{code[:3000]}")
        return self._safe(lambda: self._generate("You are a fair technical examiner.", p), lambda: question)


def backends_from_settings() -> list[ModelBackend]:
    """Groq first (then the second Groq key), then Grok, then Gemini; a backend without an API key is left out."""
    out: list[ModelBackend] = []
    if settings.groq_api_key:
        out.append(GroqBackend(settings.groq_api_key, settings.groq_model, settings.groq_base_url))
    if settings.groq_api_key_2:
        second = GroqBackend(settings.groq_api_key_2, settings.groq_model, settings.groq_base_url)
        second.name, second.bulk_first = "groq-2", True
        out.append(second)
    if settings.xai_api_key:
        out.append(GrokBackend(settings.xai_api_key, settings.xai_model, settings.xai_base_url))
    if settings.gemini_api_key:
        out.append(GeminiBackend(settings.gemini_api_key, settings.gemini_model))
    return out


_provider: LLMProvider | None = None


def get_llm() -> LLMProvider:
    """Return the app's AI provider, created once: the model chain from the configured keys (Groq, second Groq key,
    Grok, Gemini), or the built-in curated tutor when no key is set or TALENTPATH_LLM is fake.
    """
    global _provider
    if _provider is None:
        backends = backends_from_settings() if settings.llm_provider != "fake" else []
        if settings.llm_provider != "fake" and not backends:
            log.warning("TALENTPATH_LLM=%s but no GROQ_API_KEY, XAI_API_KEY or GEMINI_API_KEY is set; using the curated tutor",
                        settings.llm_provider)
        _provider = ModelLLM(backends) if backends else FakeLLM()
    return _provider


def set_llm(provider: LLMProvider) -> None:
    """Replace the app's AI provider (used by tests)."""
    global _provider
    _provider = provider
