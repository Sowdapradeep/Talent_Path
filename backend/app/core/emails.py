"""Email texts. They describe TalentPath and the next step, and never name a person (not the inviter,
not an administrator, not the recipient): only the role and what TalentPath does for it."""
from __future__ import annotations

from app.config import settings

SIGNATURE = ("\n\n--\nTalentPath\nAI-powered learning, practice and skill verification for Virtusa\n"
             "{url}\n\nThis is an automated message from TalentPath. Please do not reply to this email; "
             "use Help & queries inside TalentPath instead.")

ROLE_INTRO = {
    "student": ("a Student",
                ["Follow a personalised roadmap built from a short diagnostic of what you already know.",
                 "Learn each topic step by step in the Studio with E.D.I.T.H., an AI tutor that explains why and how.",
                 "Write and run code in the browser, take topic checks and checkpoints, and see your strong and weak areas.",
                 "Prove your skill with an independent assessment and a viva on your own code."]),
    "associate": ("an Associate",
                  ["Choose a target role or technology and get a roadmap that fits your current skills.",
                   "Learn and practise in the Studio with E.D.I.T.H., the AI tutor, and real code runs.",
                   "Verify your skills through an assessment and viva, so your profile shows proven competency."]),
    "mentor": ("a Mentor",
               ["Invite the students of your college to TalentPath.",
                "Follow their progress, see where they are stuck and step in when the agents raise an alert.",
                "Help students who are falling behind, and review their verified skills."]),
    "manager": ("a Manager",
                ["Invite mentors for the colleges assigned to you.",
                 "See verified skills across your colleges and teams, and find people who fit a project.",
                 "Track progress and readiness without relying on self-reported skills."]),
    "admin": ("an Administrator",
              ["Add colleges and invite managers, mentors and associates.",
               "Manage access: resend invites, create password reset links and remove access when needed.",
               "Answer queries from TalentPath users in the Help desk."]),
    "tester": ("a Tester",
               ["Switch between the Student, Associate, Mentor and Manager views, each with its own test data.",
                "Use every screen the way real users will, on a computer and on a phone.",
                "Report a problem in two clicks: a screenshot is taken for you, you mark the problem on it and describe it.",
                "Follow each report's answer and status in Help & queries."]),
}

ABOUT = ("TalentPath is Virtusa's learning platform. It finds what you already know, "
         "builds a learning path for your goal, teaches each topic with E.D.I.T.H., an AI tutor, and verifies skills through "
         "hands-on coding, assessments and a viva, so that every skill on a profile is backed by evidence.")


def _sign() -> str:
    return SIGNATURE.format(url=settings.public_url)


def invite(role: str, college: str | None, link: str) -> tuple[str, str]:
    """Write the invite email (subject, text) for a role: what the role can do, how to join and the link's validity. It
    names no person.
    """
    title, points = ROLE_INTRO.get(role, ("a member", []))
    where = f" for {college}" if college else ""
    lines = "\n".join(f"  - {p}" for p in points)
    text = (f"Hello,\n\nYou have been invited to join TalentPath as {title}{where}.\n\n{ABOUT}\n\n"
            f"As {title} you will be able to:\n{lines}\n\n"
            f"HOW TO JOIN\n  1. Open the link below.\n  2. Enter your name and choose a password (at least 8 characters).\n"
            f"  3. Read and accept the privacy notice.\n  4. You are signed in and can start straight away.\n\n"
            f"Your personal invite link (valid for {settings.invite_days} days, usable once):\n{link}\n\n"
            "Keep this link private: anyone who opens it first can create the account. If the link has expired, "
            "ask for a new invite. If you were not expecting this invitation, you can ignore this email; "
            "no account is created unless the link is used." + _sign())
    return f"Your invitation to join TalentPath as {title}", text


def password_reset(link: str) -> tuple[str, str]:
    """Write the password-reset email (subject, text) with the one-time link and its validity."""
    text = ("Hello,\n\nWe received a request to reset the password of your TalentPath account.\n\n"
            f"Open this link to choose a new password (valid for {settings.reset_minutes} minutes, usable once):\n{link}\n\n"
            "After you set the new password you can sign in again with your email address. Your learning progress, "
            "roadmap and verified skills are not affected.\n\n"
            "If you did not ask for a reset, ignore this email: your current password keeps working and nothing changes." + _sign())
    return "Reset your TalentPath password", text


ROLE_WORD = {"student": "A student", "associate": "An associate", "mentor": "A mentor", "manager": "A manager",
             "admin": "An administrator", "tester": "A tester"}


def message(role: str, subject: str, body: str, link: str) -> tuple[str, str]:
    """A reminder or announcement. Names the sender's role only, never the person."""
    who = ROLE_WORD.get(role, "Someone").replace("A ", "your ", 1).replace("An ", "your ", 1) \
        if role in ("mentor", "manager") else "the TalentPath administrators"
    text = (f"Hello,\n\nYou have a new message on TalentPath from {who}.\n\n"
            f"Subject: {subject}\n\n{body}\n\nRead it, and your other messages, in TalentPath (Messages):\n{link}" + _sign())
    return f"TalentPath: {subject}", text


def query_new(role: str, category: str, subject: str, body: str, link: str) -> tuple[str, str]:
    """Write the email telling administrators about a new help-desk query (subject, text)."""
    text = (f"Hello,\n\n{ROLE_WORD.get(role, 'A user')} has raised a new query in the TalentPath Help desk.\n\n"
            f"Category: {category}\nSubject: {subject}\n\nMessage:\n{body}\n\n"
            f"Reply in TalentPath (Help desk > Queries). The person is emailed when you reply:\n{link}" + _sign())
    return f"New TalentPath query: {subject}", text


def query_reply_to_user(subject: str, body: str, link: str) -> tuple[str, str]:
    """Write the email telling a user that support replied to their query (subject, text)."""
    text = (f"Hello,\n\nThe TalentPath support team has replied to your query \"{subject}\".\n\n"
            f"Reply:\n{body}\n\nTo answer or mark the query resolved, open it in TalentPath (Help & queries):\n{link}" + _sign())
    return f"Reply to your TalentPath query: {subject}", text


def query_reply_to_admins(role: str, subject: str, body: str, link: str) -> tuple[str, str]:
    """Write the email telling administrators that a user added a message to a query (subject, text)."""
    text = (f"Hello,\n\n{ROLE_WORD.get(role, 'A user')} has added a message to the query \"{subject}\".\n\n"
            f"Message:\n{body}\n\nOpen the query in TalentPath (Help desk > Queries):\n{link}" + _sign())
    return f"New reply on TalentPath query: {subject}", text
