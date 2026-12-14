"""Tutor replies stay short and structured, whatever produced them (a model or the offline tutor)."""
from app.ai import reply_format as rf


def test_compose_labels_each_part_and_offers_more_detail():
    out = rf.compose([("Explanation", "a dict maps keys to values."), ("Example", "d = {}\nd['a'] = 1"),
                      ("How it works", "1. `d = {}` makes an empty dict.\n2. `d['a'] = 1` adds a key."),
                      ("Practice", "Add a second key."), ("Learn tab", None)], "python")
    assert out.startswith("**Explanation:** A dict maps keys to values.")
    assert "**Example**\n\n```python\nd = {}" in out and "**How it works**\n\n1. `d = {}`" in out
    assert "**Practice:** Add a second key." in out and "Learn tab" not in out and out.endswith(rf.MORE_HINT)


def test_tidy_cuts_long_prose_shortens_code_and_drops_repeats():
    long_code = "```python\n" + "\n".join(f"x{i} = {i}" for i in range(30)) + "\n```"
    para = "word " * 60
    text = "\n\n".join(["**Answer:** short.", long_code, para, para, "more " * 90, "next " * 90, "**Practice:** one thing."])
    out = rf.tidy(text)
    assert out.count(para.strip()) == 1                     # repeated paragraph removed
    assert "x11 = 11" in out and "x12 = 12" not in out and "(shortened)" in out
    assert rf._prose_words(out) <= rf.MAX_WORDS + 30          # the closing Try line may still fit
    assert out.endswith("**Practice:** one thing.")
    assert rf._prose_words(rf.tidy(text, detailed=True)) > rf._prose_words(out)


def test_more_is_recognised():
    assert rf.wants_more("more") and rf.wants_more("Explain in detail please") and not rf.wants_more("what is a map")
