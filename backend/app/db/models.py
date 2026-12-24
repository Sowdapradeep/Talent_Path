"""SQLAlchemy models (C22 Persistence). Evidence is append-only; mastery and
verification are derived from it."""
from __future__ import annotations

import enum
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    """Return the current UTC time without time-zone information, as stored in the database."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    """Base class of all database tables."""
    pass


class UserRole(str, enum.Enum):
    """The roles a person can have: student, mentor, associate, manager, administrator and tester."""
    student = "student"
    mentor = "mentor"
    associate = "associate"
    manager = "manager"
    admin = "admin"
    tester = "tester"


# ---------- organisation & identity ----------

class College(Base):
    """A partner college. Students and mentors belong to one; managers are granted access to some."""
    __tablename__ = "colleges"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    city: Mapped[str] = mapped_column(String(100), default="")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)


class User(Base):
    """A person's account: email, name, bcrypt password hash, role, college and profile details."""
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20), index=True)
    # student / mentor
    college_id: Mapped[int | None] = mapped_column(ForeignKey("colleges.id"), nullable=True, index=True)
    department: Mapped[str | None] = mapped_column(String(100), nullable=True)
    year_of_study: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # associate
    employee_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    experience_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    skill_cluster: Mapped[str | None] = mapped_column(String(100), nullable=True)
    current_project: Mapped[str | None] = mapped_column(String(200), nullable=True)
    project_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    project_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    bench_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    permanent_location: Mapped[str | None] = mapped_column(String(100), nullable=True)
    current_location: Mapped[str | None] = mapped_column(String(100), nullable=True)
    certifications: Mapped[list] = mapped_column(JSON, default=list)
    # everyone
    interests: Mapped[list] = mapped_column(JSON, default=list)
    career_goal: Mapped[str | None] = mapped_column(String(200), nullable=True)
    daily_learning_hours: Mapped[float] = mapped_column(Float, default=2.0)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ManagerCollegeGrant(Base):
    """A manager's access to one college's analytics and people."""
    __tablename__ = "manager_college_grants"
    manager_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    college_id: Mapped[int] = mapped_column(ForeignKey("colleges.id"), primary_key=True)


class Invite(Base):
    """Access is given, not taken: an admin invites managers, mentors and associates; a mentor
    invites the students of their college. Only the SHA-256 of the link token is stored."""
    __tablename__ = "invites"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(200), index=True)
    role: Mapped[str] = mapped_column(String(20))
    college_id: Mapped[int | None] = mapped_column(ForeignKey("colleges.id"), nullable=True)
    manager_college_ids: Mapped[list] = mapped_column(JSON, default=list)
    invited_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    accepted_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class PasswordReset(Base):
    """A one-time password reset link (only the SHA-256 of the token is stored)."""
    __tablename__ = "password_resets"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AccountStatus(Base):
    """Present only for an account whose access was removed (kept apart from users so the table needs no migration)."""
    __tablename__ = "account_status"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    disabled_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    disabled_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


class UserActivity(Base):
    """When someone last signed in and last used TalentPath. Its own table, so no column is added to users."""
    __tablename__ = "user_activity"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class UserAvatar(Base):
    """A profile picture: a small PNG, JPEG or WebP image stored in the database, like issue-report screenshots."""
    __tablename__ = "user_avatars"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    content_type: Mapped[str] = mapped_column(String(40))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ConsentRecord(Base):
    """The privacy notice version a user accepted, and when."""
    __tablename__ = "consent_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    version: Mapped[str] = mapped_column(String(20))
    accepted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CatalogRequest(Base):
    """A learner's wish for a technology stack or career role that was not listed, created by the AI model.

    The creator (and anyone else who asks for the same thing) can use it at once; everyone else sees it only
    after an administrator approves it. One row per requester; the first row (content set) holds what the
    model generated: topics, notes, why-texts and quiz questions."""
    __tablename__ = "catalog_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))                 # technology / role
    ref_id: Mapped[str] = mapped_column(String(60), index=True)   # the created technology or role id
    name: Mapped[str] = mapped_column(String(120))
    wish: Mapped[str] = mapped_column(String(300), default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)  # pending / approved / rejected
    content: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    review_note: Mapped[str] = mapped_column(String(300), default="")
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SupportQuery(Base):
    """A question or problem a user raises; administrators answer it (help desk)."""
    __tablename__ = "support_queries"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    subject: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(30), default="other")
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)  # open / answered / resolved
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SupportAttachment(Base):
    """A screenshot attached to a query (a tester's issue report)."""
    __tablename__ = "support_attachments"
    id: Mapped[int] = mapped_column(primary_key=True)
    query_id: Mapped[int] = mapped_column(ForeignKey("support_queries.id"), index=True)
    content_type: Mapped[str] = mapped_column(String(40))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TesterPersona(Base):
    """A test account that belongs to a tester: a 'View as' account (kind persona, one per role) or a sample
    person (kind sample). All of them live in the tester's own test college, apart from real people."""
    __tablename__ = "tester_personas"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    tester_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(10), default="persona")


class SupportMessage(Base):
    """One message in a query's conversation (from the user or an administrator)."""
    __tablename__ = "support_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    query_id: Mapped[int] = mapped_column(ForeignKey("support_queries.id"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Message(Base):
    """A reminder or announcement from an administrator, manager or mentor to people they manage.
    kind: "message" (written by the sender) or "nudge" (one-click follow-up reminder)."""
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20), default="message")
    subject: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(Text)
    emailed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class MessageRecipient(Base):
    """One recipient of an announcement, with when they read it."""
    __tablename__ = "message_recipients"
    __table_args__ = (UniqueConstraint("message_id", "user_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ChatMessage(Base):
    """One message in a two-way conversation between two people (core/chat.py decides who may write to whom)."""
    __tablename__ = "chat_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


# ---------- skill catalog (data, not code) ----------

class CareerRole(Base):
    """A career role learners can choose, such as DevOps Engineer."""
    __tablename__ = "career_roles"
    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")


class Technology(Base):
    """A technology learners can study, such as Python, with its category and the language its code runs in."""
    __tablename__ = "technologies"
    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60), default="")
    executable_language: Mapped[str | None] = mapped_column(String(30), nullable=True)


class Concept(Base):
    """One topic of a technology, with its difficulty and teaching notes."""
    __tablename__ = "concepts"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    technology_id: Mapped[str] = mapped_column(ForeignKey("technologies.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    difficulty: Mapped[int] = mapped_column(Integer, default=1)  # 1 fundamental, 2 intermediate, 3 advanced
    est_hours: Mapped[float] = mapped_column(Float, default=2.0)
    notes: Mapped[str] = mapped_column(Text, default="")


class RoleTechnology(Base):
    """A technology a career role needs, and the level it needs."""
    __tablename__ = "role_technologies"
    role_id: Mapped[str] = mapped_column(ForeignKey("career_roles.id"), primary_key=True)
    technology_id: Mapped[str] = mapped_column(ForeignKey("technologies.id"), primary_key=True)
    required_level: Mapped[int] = mapped_column(Integer, default=2)


class ConceptPrereq(Base):
    """A prerequisite link in the knowledge graph: one concept must be known before another."""
    __tablename__ = "concept_prereqs"
    concept_id: Mapped[str] = mapped_column(ForeignKey("concepts.id"), primary_key=True)
    prereq_id: Mapped[str] = mapped_column(ForeignKey("concepts.id"), primary_key=True)


class TechRelation(Base):
    """A link between two technologies, with the reason (used for recommendations)."""
    __tablename__ = "tech_relations"
    from_tech: Mapped[str] = mapped_column(ForeignKey("technologies.id"), primary_key=True)
    to_tech: Mapped[str] = mapped_column(ForeignKey("technologies.id"), primary_key=True)
    reason: Mapped[str] = mapped_column(Text, default="")


# ---------- learning ----------

class LearningGoal(Base):
    """What a learner chose to learn: how they entered (role, technology or recommendation), the role and technologies,
    and its status.
    """
    __tablename__ = "learning_goals"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    entry_option: Mapped[str] = mapped_column(String(20))  # role | technology | recommendation
    role_id: Mapped[str | None] = mapped_column(ForeignKey("career_roles.id"), nullable=True)
    technology_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SkillClaim(Base):
    """A level a person claims in a technology, by self-rating, a certificate or experience. Claims are shown but never
    count as verified.
    """
    __tablename__ = "skill_claims"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    technology_id: Mapped[str] = mapped_column(ForeignKey("technologies.id"))
    claimed_level: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(30), default="self")  # self | certificate | experience
    __table_args__ = (UniqueConstraint("user_id", "technology_id", "source"),)


class SkillCertificate(Base):
    """The uploaded certificate a learner attached to a skill they claimed from a certificate."""
    __tablename__ = "skill_certificates"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    technology_id: Mapped[str] = mapped_column(ForeignKey("technologies.id"), primary_key=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("profile_files.id", ondelete="CASCADE"), index=True)


class Evidence(Base):
    """One xAPI-shaped learning observation (C23)."""
    __tablename__ = "evidence"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    concept_id: Mapped[str | None] = mapped_column(ForeignKey("concepts.id"), nullable=True, index=True)
    technology_id: Mapped[str | None] = mapped_column(ForeignKey("technologies.id"), nullable=True)
    verb: Mapped[str] = mapped_column(String(40))  # answered, executed, requested-hint, asked, submitted, responded
    source: Mapped[str] = mapped_column(String(30))  # diagnostic, diagnostic_inferred, quiz, code_run, exercise, hint, tutor, assessment, viva
    score: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0..1 when it measures understanding
    mode: Mapped[str] = mapped_column(String(20), default="learning")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class ConceptMastery(Base):
    """How well a learner knows a concept, from evidence: the score, the weight of evidence behind it, its state and the
    evidence ids.
    """
    __tablename__ = "concept_mastery"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    concept_id: Mapped[str] = mapped_column(ForeignKey("concepts.id"), primary_key=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    weight: Mapped[float] = mapped_column(Float, default=0.0)
    state: Mapped[str] = mapped_column(String(20), default="unknown")
    evidence_ids: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Roadmap(Base):
    """A learner's personal plan for a goal, with its version and status."""
    __tablename__ = "roadmaps"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("learning_goals.id"))
    version: Mapped[int] = mapped_column(Integer, default=1)
    start_date: Mapped[date] = mapped_column(Date)
    daily_hours: Mapped[float] = mapped_column(Float)
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    notes: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class RoadmapItem(Base):
    """One step of a roadmap: its position, phase, kind (learn, remediation, assessment or viva), estimated hours,
    planned day, status and reason.
    """
    __tablename__ = "roadmap_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    roadmap_id: Mapped[int] = mapped_column(ForeignKey("roadmaps.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    phase: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20))  # learn | remediation | assessment | viva
    concept_id: Mapped[str | None] = mapped_column(ForeignKey("concepts.id"), nullable=True)
    technology_id: Mapped[str | None] = mapped_column(ForeignKey("technologies.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    est_hours: Mapped[float] = mapped_column(Float)
    day_index: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    reason: Mapped[str] = mapped_column(Text, default="")


class TutorMessage(Base):
    """One message in the tutor chat, from the learner or the tutor, for a concept."""
    __tablename__ = "tutor_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    concept_id: Mapped[str | None] = mapped_column(ForeignKey("concepts.id"), nullable=True)
    author: Mapped[str] = mapped_column(String(20))  # user | tutor | system
    content: Mapped[str] = mapped_column(Text)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Intervention(Base):
    """A re-teach the agents started for a weak concept: the strategy, the reasons and the evidence."""
    __tablename__ = "interventions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    concept_id: Mapped[str] = mapped_column(ForeignKey("concepts.id"))
    strategy: Mapped[str] = mapped_column(String(40))
    explanation: Mapped[str] = mapped_column(Text)
    exercise_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    evidence_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | resolved
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


# ---------- assessment & verification ----------

class AssessmentSession(Base):
    """A diagnostic or an independent (proctored) assessment attempt, with its state and result."""
    __tablename__ = "assessment_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    goal_id: Mapped[int | None] = mapped_column(ForeignKey("learning_goals.id"), nullable=True)
    technology_id: Mapped[str | None] = mapped_column(ForeignKey("technologies.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(20))  # diagnostic | independent
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | completed
    state: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Submission(Base):
    """Code a learner submitted for a problem, with the run result."""
    __tablename__ = "submissions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    session_id: Mapped[int | None] = mapped_column(ForeignKey("assessment_sessions.id"), nullable=True)
    problem_id: Mapped[str] = mapped_column(String(80))
    language: Mapped[str] = mapped_column(String(30))
    code: Mapped[str] = mapped_column(Text)
    passed: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    mode: Mapped[str] = mapped_column(String(20), default="learning")
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class VivaSession(Base):
    """A voice viva for an assessment: the plan of questions, the turns, the scores and the result."""
    __tablename__ = "viva_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessment_sessions.id"))
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"))
    status: Mapped[str] = mapped_column(String(20), default="open")
    plan: Mapped[list] = mapped_column(JSON, default=list)  # planned questions with rubric
    transcript: Mapped[list] = mapped_column(JSON, default=list)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class VerifiedSkill(Base):
    """History of verification results; the latest row per technology is current."""
    __tablename__ = "verified_skills"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    technology_id: Mapped[str] = mapped_column(ForeignKey("technologies.id"))
    met: Mapped[bool] = mapped_column(Boolean)
    level: Mapped[int] = mapped_column(Integer)
    score: Mapped[float] = mapped_column(Float)
    components: Mapped[dict] = mapped_column(JSON, default=dict)
    verified_concepts: Mapped[list] = mapped_column(JSON, default=list)
    remaining_weaknesses: Mapped[list] = mapped_column(JSON, default=list)
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("assessment_sessions.id"), nullable=True)
    verified_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SkillGrant(Base):
    """A skill level an administrator granted by hand, with the reason (for example a certification checked outside
    TalentPath). Always shown as granted, never as verified, and never counted by candidate ranking."""
    __tablename__ = "skill_grants"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    technology_id: Mapped[str] = mapped_column(ForeignKey("technologies.id"))
    level: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(300))
    granted_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    granted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    revoked_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Escalation(Base):
    """A student flagged to their college's mentors as still stuck on a concept, with the mentor's feedback."""
    __tablename__ = "escalations"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    college_id: Mapped[int] = mapped_column(ForeignKey("colleges.id"), index=True)
    concept_id: Mapped[str] = mapped_column(ForeignKey("concepts.id"))
    reason: Mapped[str] = mapped_column(Text)
    evidence_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="open")
    mentor_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


# ---------- projects (manager talent selection) ----------

class Project(Base):
    """A manager's project: role, start date, duration, location, headcount and the people selected."""
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    manager_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(200))
    role_id: Mapped[str | None] = mapped_column(ForeignKey("career_roles.id"), nullable=True)
    start_date: Mapped[date] = mapped_column(Date)
    duration_weeks: Mapped[int] = mapped_column(Integer)
    location: Mapped[str] = mapped_column(String(100))
    headcount: Mapped[int] = mapped_column(Integer, default=1)
    selected_user_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ProjectRequirement(Base):
    """A technology a project needs, and the level required."""
    __tablename__ = "project_requirements"
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    technology_id: Mapped[str] = mapped_column(ForeignKey("technologies.id"), primary_key=True)
    required_level: Mapped[int] = mapped_column(Integer)


# ---------- agent audit ----------

class EventLog(Base):
    """Every event on the bus, stored: topic, source, learner, payload and which agent handled it. Feeds notifications
    and Agent activity.
    """
    __tablename__ = "event_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(String(40), index=True)
    topic: Mapped[str] = mapped_column(String(60), index=True)
    source: Mapped[str] = mapped_column(String(60))
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    handled_by: Mapped[str | None] = mapped_column(String(60), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LrsCursor(Base):
    """C23: the last Evidence row forwarded to the external Learning Record Store (single row, id=1)."""
    __tablename__ = "lrs_cursor"
    id: Mapped[int] = mapped_column(primary_key=True)
    last_evidence_id: Mapped[int] = mapped_column(Integer, default=0)
    forwarded_total: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ContentChunk(Base):
    """C25: one retrievable piece of curated content and its embedding (re-embedded only when the
    text or the embedder changes)."""
    __tablename__ = "content_chunk"
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    concept_id: Mapped[str] = mapped_column(String(120), index=True)
    text: Mapped[str] = mapped_column(Text)
    text_hash: Mapped[str] = mapped_column(String(64))
    embedder: Mapped[str] = mapped_column(String(120))
    embedding: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class BankQuestion(Base):
    """A multiple-choice question on one topic written by the AI model for one learner's check
    (core/question_bank.py). Every check gets new questions; they are kept so the result review shows exactly
    what was asked, and so the next check for that learner can avoid repeating them."""
    __tablename__ = "bank_questions"
    id: Mapped[int] = mapped_column(primary_key=True)
    concept_id: Mapped[str] = mapped_column(String(80), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)  # written for
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(JSON)
    answer: Mapped[int] = mapped_column(Integer)
    explanation: Mapped[str] = mapped_column(Text, default="")
    difficulty: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class Passport(Base):
    """A person's profile record: the profile sections, verified contact details, and two-factor sign-in settings."""
    __tablename__ = "passports"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    sections: Mapped[dict] = mapped_column(JSON, default=dict)
    registration: Mapped[str | None] = mapped_column(String(100), unique=True)
    employee: Mapped[str | None] = mapped_column(String(50), unique=True)
    verified_email: Mapped[str | None] = mapped_column(String(200))
    verified_phone: Mapped[str | None] = mapped_column(String(30))
    secret: Mapped[str | None] = mapped_column(String(64))
    pending: Mapped[dict] = mapped_column(JSON, default=dict)
    revision: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": revision}


class ProfileFile(Base):
    """A document a person uploaded to their profile, such as a certificate."""
    __tablename__ = "profile_files"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    kind: Mapped[str] = mapped_column(String(30))
    mime: Mapped[str] = mapped_column(String(60))
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)


class ProfileEvent(Base):
    """An entry in a person's account log: who did what and when, including sign-in sessions."""
    __tablename__ = "profile_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(150))
    created: Mapped[datetime] = mapped_column(default=utcnow)
    session_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    expires: Mapped[datetime | None]


class NotificationState(Base):
    """How far each user has read their notifications (the highest EventLog id marked read)."""
    __tablename__ = "notification_states"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    last_read_seq: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow)


class TechLadder(Base):
    """The four-stage curriculum of a technology (Foundations, Intermediate, Advanced, Master class), built by the
    Curriculum Agent: a writer drafts the topics and a reviewer checks them before anything is shown."""
    __tablename__ = "tech_ladders"
    technology_id: Mapped[str] = mapped_column(ForeignKey("technologies.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default="building")  # building / ready / failed
    added: Mapped[int] = mapped_column(Integer, default=0)               # topics the agent added
    issues: Mapped[list] = mapped_column(JSON, default=list)             # what the reviewer flagged and dropped
    updated_at: Mapped[datetime] = mapped_column(default=utcnow)


class TopicContent(Base):
    """Content the Curriculum Agent wrote for one topic, shown only once the reviewer passed it."""
    __tablename__ = "topic_contents"
    concept_id: Mapped[str] = mapped_column(ForeignKey("concepts.id"), primary_key=True)
    why: Mapped[str] = mapped_column(Text, default="")
    quiz: Mapped[list] = mapped_column(JSON, default=list)
    lesson: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    lesson_status: Mapped[str] = mapped_column(String(20), default="none")  # none / ready / rejected
    issues: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow)
