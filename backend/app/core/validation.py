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
    """Check a person's name: at least 2 letters, letters only (. ' and - allowed). Returns the tidied name."""
    v = tidy(value)
    if _letters(v) < 2:
        raise ValueError("Enter your name (at least 2 letters)")
    if any(not (_is_letter(ch) or ch in NAME_PUNCT) for ch in v):
        raise ValueError("Use letters only in a name. Numbers and symbols aren't allowed (. ' and - are fine).")
    return v


def name_part(value: str) -> str:
    """A first, middle or last name: letters with . ' - (initials such as "R." are fine); empty when not given."""
    v = tidy(value)
    if not v:
        return v
    if _letters(v) < 1 or any(not (_is_letter(ch) or ch in NAME_PUNCT) for ch in v):
        raise ValueError("Use letters only in a name. Numbers and symbols aren't allowed (. ' and - are fine).")
    return v


def college_name(value: str) -> str:
    """Check a college name: letters, numbers and a few punctuation marks, with no path-like slashes."""
    v = tidy(value)
    if _letters(v) < 2:
        raise ValueError("Enter the college name (at least 2 letters)")
    if any(not (_is_letter(ch) or ch.isdigit() or ch in COLLEGE_PUNCT) for ch in v):
        raise ValueError("A college name may use letters, numbers, spaces and . , & ' ( ) - / only")
    # a slash only between words: nothing that reads like a file path ("../x", "/colleges", "a//b")
    if ".." in v or "//" in v or v.startswith("/") or v.endswith("/"):
        raise ValueError("A college name can't start or end with /, or contain .. or //")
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


LOCATION_PUNCT = set(" .,-'/#()&\u2019")


def location_text(value: str) -> str:
    """A place or address (current, permanent or project location): empty, or words with the numbers and
    punctuation an address uses. Symbols such as @, $, % or emoji are refused, even beside words."""
    v = tidy(value)
    if any(not (_is_letter(ch) or ch.isdigit() or ch in LOCATION_PUNCT) for ch in v):
        raise ValueError("A location may use letters, numbers, spaces and . , - ' / # ( ) & only")
    return place_text(v)


def employee_id(value: str) -> str:
    """Check an employee ID: empty, or 2-20 ASCII letters, numbers or hyphens."""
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
    """Tidy a one-line text and refuse it if empty."""
    v = tidy(value)
    if not v:
        raise ValueError("This can't be empty")
    return v


def wish_text(value: str) -> str:
    """Check free text such as a learning wish: at least 2 letters and no < or >."""
    v = tidy(value)
    if _letters(v) < 2:
        raise ValueError("Describe it in words (at least 2 letters)")
    if FORBIDDEN_TEXT & set(v):
        raise ValueError("The characters < and > aren't allowed here")
    return v


def new_password(value: str) -> str:
    """Check a new password: at most 72 bytes (the bcrypt limit) and at least one letter and one number."""
    if len(value.encode("utf-8")) > BCRYPT_MAX_BYTES:
        raise ValueError("The password is too long (at most 72 bytes, about 72 English letters or 24 Tamil letters)")
    if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
        raise ValueError("Use at least one letter and one number in the password")
    return value


def password_not_email(password: str, email: str | None) -> None:
    """Refuse a password that is the same as the email address."""
    if email and password.strip().lower() == email.strip().lower():
        raise ValueError("Don't use your email address as your password")


PersonName = Annotated[str, Field(min_length=2, max_length=200), AfterValidator(person_name)]
NamePart = Annotated[str, Field(max_length=60), AfterValidator(name_part)]
CollegeName = Annotated[str, Field(min_length=2, max_length=200), AfterValidator(college_name)]
EmployeeId = Annotated[str, Field(max_length=50), AfterValidator(employee_id)]
NewPassword = Annotated[str, Field(min_length=8, max_length=128), AfterValidator(new_password)]


def interest_word(value: str) -> str:
    """One interest: words only (letters and spaces); numbers and symbols are refused."""
    v = tidy(value)
    if v and (_letters(v) < 2 or any(not (_is_letter(ch) or ch == " ") for ch in v)):
        raise ValueError("Use words only in interests: letters and spaces, no numbers or symbols")
    return v


CERT_SEPARATOR = " · "  # written by the server between certificate name and provider


def certificate_text(value: str) -> str:
    """A certificate name or provider: letters, numbers and spaces only."""
    v = tidy(value)
    if v and (_letters(v) < 1 or any(not (_is_letter(ch) or ch.isdigit() or ch == " ") for ch in v)):
        raise ValueError("Use letters, numbers and spaces only in a certificate name or provider")
    return v


def certificate_entry(value: str) -> str:
    """A saved certification: its name, optionally followed by the provider the server added."""
    v = tidy(value)
    for part in v.split(CERT_SEPARATOR.strip()):
        certificate_text(part)
    return v


Interest = Annotated[str, Field(max_length=80), AfterValidator(interest_word)]
Certification = Annotated[str, Field(max_length=160), AfterValidator(certificate_entry)]
CertificateText = Annotated[str, Field(min_length=2, max_length=80), AfterValidator(certificate_text)]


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


def location(max_length: int = 200):
    """Optional place or address of at most max_length characters (see location_text)."""
    return Annotated[str, Field(max_length=max_length), AfterValidator(location_text)]


Place = place(200)
Location = location(200)
