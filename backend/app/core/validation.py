"""Input rules shared by every form the server accepts.

Each rule tidies the value (trims and collapses spaces) and refuses input that cannot be right, with a message a
user can act on. The website checks the same rules as you type (frontend/src/lib/validate.ts); the server checks
them again because anyone can call the API directly. Names already saved are not changed: a rule applies the next
time the value is saved.
"""
from __future__ import annotations

import unicodedata
from typing import Annotated

from pydantic import AfterValidator, Field

NAME_PUNCT = set(" .'-\u2019")  # space, dot, apostrophe, hyphen, typographic apostrophe
COLLEGE_PUNCT = set(" .,&'()-\u2019/")
FORBIDDEN_TEXT = set("<>")
BCRYPT_MAX_BYTES = 72


def tidy(value: str) -> str:
    """Trim and collapse runs of spaces, tabs and newlines into one space."""
    return " ".join((value or "").split())


def _is_letter(ch: str) -> bool:
    # L* = letters in any script; M* = the vowel signs and accents Tamil, Hindi and others are written with
    return unicodedata.category(ch)[0] in "LM"


def _letters(value: str) -> int:
    return sum(1 for ch in value if unicodedata.category(ch)[0] == "L")


def _has_control(value: str) -> bool:
    return any(unicodedata.category(ch) == "Cc" and ch not in "\n\t\r" for ch in value)


def person_name(value: str) -> str:
    v = tidy(value)
    if _letters(v) < 2:
        raise ValueError("Enter your name (at least 2 letters)")
    if any(not (_is_letter(ch) or ch in NAME_PUNCT) for ch in v):
        raise ValueError("Use letters only in a name. Numbers and symbols aren't allowed (. ' and - are fine).")
    return v


def college_name(value: str) -> str:
    v = tidy(value)
    if _letters(v) < 2:
        raise ValueError("Enter the college name (at least 2 letters)")
    if any(not (_is_letter(ch) or ch.isdigit() or ch in COLLEGE_PUNCT) for ch in v):
        raise ValueError("A college name may use letters, numbers, spaces and . , & ' ( ) - / only")
    return v


def place_text(value: str) -> str:
    """Short descriptive text (city, location, department, project, career goal): empty, or real words."""
    v = tidy(value)
    if not v:
        return v
    if _letters(v) < 1:
        raise ValueError("Use words here, not only numbers or symbols")
    if FORBIDDEN_TEXT & set(v) or _has_control(v):
        raise ValueError("The characters < and > aren't allowed here")
    return v


def employee_id(value: str) -> str:
    v = (value or "").strip()
    if not v:
        return v
    if not (2 <= len(v) <= 20) or any(not (ch.isascii() and (ch.isalnum() or ch == "-")) for ch in v):
        raise ValueError("An employee ID uses 2–20 letters, numbers or hyphens")
    return v


def required_text(value: str) -> str:
    """Free text that must say something: spaces alone are refused. Line breaks are kept."""
    v = (value or "").strip()
    if not v:
        raise ValueError("This can't be empty")
    if _has_control(v):
        raise ValueError("This contains characters that aren't allowed")
    return v


def single_line(value: str) -> str:
    v = tidy(value)
    if not v:
        raise ValueError("This can't be empty")
    return v


def wish_text(value: str) -> str:
    v = tidy(value)
    if _letters(v) < 2:
        raise ValueError("Describe it in words (at least 2 letters)")
    if FORBIDDEN_TEXT & set(v):
        raise ValueError("The characters < and > aren't allowed here")
    return v


def new_password(value: str) -> str:
    if len(value.encode("utf-8")) > BCRYPT_MAX_BYTES:
        raise ValueError("The password is too long (at most 72 bytes, about 72 English letters or 24 Tamil letters)")
    if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
        raise ValueError("Use at least one letter and one number in the password")
    return value


def password_not_email(password: str, email: str | None) -> None:
    if email and password.strip().lower() == email.strip().lower():
        raise ValueError("Don't use your email address as your password")


PersonName = Annotated[str, Field(min_length=2, max_length=200), AfterValidator(person_name)]
CollegeName = Annotated[str, Field(min_length=2, max_length=200), AfterValidator(college_name)]
EmployeeId = Annotated[str, Field(max_length=50), AfterValidator(employee_id)]
NewPassword = Annotated[str, Field(min_length=8, max_length=128), AfterValidator(new_password)]
Interest = Annotated[str, Field(max_length=80), AfterValidator(tidy)]


def _at_least(min_length: int):
    def check(v: str) -> str:
        if len(v) < min_length:
            raise ValueError(f"This is too short (at least {min_length} characters)")
        return v
    return check


def text(max_length: int, min_length: int = 1):
    """Required free text of at most max_length characters, never blank; the minimum counts after trimming."""
    return Annotated[str, Field(max_length=max_length), AfterValidator(required_text),
                     AfterValidator(_at_least(min_length))]


def line(max_length: int, min_length: int = 1):
    """A required single line: spaces trimmed and collapsed, then the minimum length checked."""
    return Annotated[str, Field(max_length=max_length), AfterValidator(single_line),
                     AfterValidator(_at_least(min_length))]


def place(max_length: int = 200):
    """Optional descriptive text (empty, or real words) of at most max_length characters."""
    return Annotated[str, Field(max_length=max_length), AfterValidator(place_text)]


Place = place(200)
