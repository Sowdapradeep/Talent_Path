"""Testing: a Tester signs in, switches between role views ("View as") and reports issues with a screenshot.

Each tester gets a test college with one test account per role it can view as, plus a few sample people with
some learning progress. Test accounts and real people never see each other: a test manager sees only the
tester's sample associates, and real admins and managers do not see test accounts at all.
Administrator is not a "View as" role: admin screens act on real accounts and send real emails."""
from __future__ import annotations

import base64
import secrets

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, Invalid
from app.db.models import College, ManagerCollegeGrant, SupportAttachment, TesterPersona, User

VIEW_ROLES = ("student", "associate", "mentor", "manager")
ROLE_NAMES = {"student": "Student", "associate": "Associate", "mentor": "Mentor", "manager": "Manager"}
EMAIL_DOMAIN = "test.talentpath.invalid"
MAX_SCREENSHOT = 4 * 1024 * 1024
IMAGE_TYPES = {"image/png": b"\x89PNG", "image/jpeg": b"\xff\xd8\xff", "image/webp": b"RIFF"}

# sample people in each test college; the evidence makes the mentor and manager dashboards show something
SAMPLES = [
    ("student", "Sample student Anu", {"python.basics": [1, 1, 1], "python.lists": [1, 0], "python.dicts": [0, 0]}),
    ("student", "Sample student Bharath", {"python.basics": [1, 0], "python.recursion": [0, 0, 0]}),
    ("student", "Sample student Charu", {}),
    ("associate", "Sample associate Deepa", {"python.basics": [1, 1], "sql.select": [1, 1]}),
    ("associate", "Sample associate Elan", {"javascript.basics": [1, 0]}),
]


def tester_of(db: Session, user: User) -> User | None:
    """The tester behind this account: the account itself for a tester, the owner for a test account."""
    if user.role == "tester":
        return user
    row = db.get(TesterPersona, user.id)
    return db.get(User, row.tester_id) if row else None


def is_test_account(db: Session, user: User) -> bool:
    """Return True if this account is one of a tester's test personas."""
    return db.get(TesterPersona, user.id) is not None


def scope(db: Session, viewer: User, column) -> ColumnElement[bool]:
    """A filter on user ids: a test account sees only its tester's test accounts; everyone else sees none."""
    row = db.get(TesterPersona, viewer.id)
    if row is not None:
        return column.in_(select(TesterPersona.user_id).where(TesterPersona.tester_id == row.tester_id))
    return column.not_in(select(TesterPersona.user_id))


def same_world(db: Session, viewer: User, target: User) -> bool:
    """Return True if both users are real accounts or both belong to the same tester, so test data never mixes with real
    data.
    """
    a, b = db.get(TesterPersona, viewer.id), db.get(TesterPersona, target.id)
    if a is None and b is None:
        return True
    return a is not None and b is not None and a.tester_id == b.tester_id


def _college(db: Session, tester: User) -> College:
    name = f"Test college {tester.id} (testing only)"
    c = db.scalar(select(College).where(College.name == name))
    if c is None:
        c = College(name=name, city="Test", is_synthetic=True)
        db.add(c)
        db.flush()
    return c


def ensure(db: Session, tester: User) -> dict[str, User]:
    """Create the tester's test college, test accounts and sample people if they are missing."""
    if tester.role != "tester":
        raise Forbidden("Only testers have test accounts", code="capability_denied")
    rows = list(db.scalars(select(TesterPersona).where(TesterPersona.tester_id == tester.id)))
    personas = {r.role: db.get(User, r.user_id) for r in rows if r.kind == "persona"}
    if all(r in personas for r in VIEW_ROLES):
        return personas
    from app.api.security import hash_password
    from app.core import mastery, xapi
    college = _college(db, tester)
    unusable = hash_password(secrets.token_urlsafe(32))  # nobody signs in to a test account with a password

    def add(role: str, name: str, email: str, kind: str) -> User:
        kw = {}
        if role in ("student", "mentor"):
            kw = {"college_id": college.id, "department": "CSE"}
        if role == "student":
            kw["year_of_study"] = 3
        if role == "associate":
            kw = {"employee_id": f"TEST-{tester.id}-{secrets.token_hex(2)}", "skill_cluster": "Testing",
                  "experience_years": 2.0, "bench_days": 10, "current_location": "Chennai", "permanent_location": "Chennai"}
        u = User(email=email, name=name, role=role, password_hash=unusable, is_synthetic=True, **kw)
        db.add(u)
        db.flush()
        db.add(TesterPersona(user_id=u.id, tester_id=tester.id, role=role, kind=kind))
        db.flush()
        return u

    for role in VIEW_ROLES:
        if role not in personas:
            personas[role] = add(role, f"Test {ROLE_NAMES[role].lower()} · {tester.name}",
                                 f"tester{tester.id}.{role}@{EMAIL_DOMAIN}", "persona")
            if role == "manager":
                db.add(ManagerCollegeGrant(manager_id=personas[role].id, college_id=college.id))
    if not any(r.kind == "sample" for r in rows):
        for i, (role, name, evidence) in enumerate(SAMPLES, start=1):
            u = add(role, name, f"tester{tester.id}.sample{i}@{EMAIL_DOMAIN}", "sample")
            for concept, scores in evidence.items():
                for s in scores:
                    xapi.record(db, user_id=u.id, verb="answered", source="quiz", concept_id=concept, score=s,
                                detail={"test_data": True})
                mastery.recompute(db, u.id, concept)
    db.flush()
    return personas


def view_as(db: Session, user: User, role: str) -> User:
    """Switch a tester to one of their test personas (student, associate, mentor or manager)."""
    tester = tester_of(db, user)
    if tester is None:
        raise Forbidden("Only testers can switch views", code="capability_denied")
    if role not in VIEW_ROLES:
        raise Invalid("Choose a view: student, associate, mentor or manager")
    return ensure(db, tester)[role]


def decode_screenshot(data_url: str) -> tuple[str, bytes]:
    """'data:image/jpeg;base64,...' -> (content type, bytes), checked to really be that image type."""
    head, _, payload = data_url.partition(",")
    content_type = head.removeprefix("data:").removesuffix(";base64")
    if not head.startswith("data:") or not head.endswith(";base64") or content_type not in IMAGE_TYPES:
        raise Invalid("The screenshot must be a PNG, JPEG or WebP image")
    if len(payload) > MAX_SCREENSHOT * 4 // 3 + 4:
        raise Invalid("The screenshot is too large (at most 4 MB)")
    try:
        raw = base64.b64decode(payload, validate=True)
    except ValueError as exc:
        raise Invalid("The screenshot could not be read") from exc
    if not raw.startswith(IMAGE_TYPES[content_type]) or len(raw) > MAX_SCREENSHOT:
        raise Invalid("The screenshot could not be read")
    return content_type, raw


def report(db: Session, user: User, title: str, description: str, page: str, device: str,
           screenshot: str | None) -> "SupportQuery":  # noqa: F821
    """File a tester's issue report as a help-desk query, with the page, device and an optional screenshot."""
    from app.core import queries
    tester = tester_of(db, user)
    if tester is None:
        raise Forbidden("Only testers report issues here; use Help & queries", code="capability_denied")
    view = ROLE_NAMES.get(user.role, "Tester")
    body = (f"{description.strip()}\n\n---\nPage: {page[:300]}\nViewing as: {view}\n"
            f"Device: {device[:300]}")
    image = decode_screenshot(screenshot) if screenshot else None
    q = queries.create(db, tester, title, body, "bug")
    if image:
        db.add(SupportAttachment(query_id=q.id, content_type=image[0], data=image[1]))
        db.flush()
    return q
