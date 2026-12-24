"""Synthetic demo data. Every college, user, verification and project created here is
flagged is_synthetic / labelled 'SYNTHETIC' and is not real data.

Run:  python -m app.seed   (creates schema, catalog and demo accounts)"""
from __future__ import annotations

import os

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.security import hash_password
from app.core import mastery, xapi
from app.core.catalog import load_catalog
from app.db.models import (College, ManagerCollegeGrant, Project, ProjectRequirement, SkillClaim, User,
                           VerifiedSkill)

DEMO_PASSWORD = "talentpath123"


def seed(db: Session) -> dict:
    """Load the catalog and, on an empty database only, add three demo colleges and the demo accounts for each role with
    sample progress. Returns whether anything was seeded.
    """
    load_catalog(db)
    if db.scalar(select(User).limit(1)) is not None:
        return {"seeded": False}
    pw = hash_password(DEMO_PASSWORD)
    colleges = [College(name="Synthetic Institute of Technology", city="Chennai"),
                College(name="Demo College of Engineering", city="Coimbatore"),
                College(name="Sample University", city="Hyderabad")]
    db.add_all(colleges)
    db.flush()
    c1, c2, c3 = colleges

    def user(email: str, name: str, role: str, **kw) -> User:
        u = User(email=email, name=name, role=role, password_hash=pw, is_synthetic=True, **kw)
        db.add(u)
        db.flush()
        return u

    students = [
        user("student@demo.talentpath.dev", "Asha (synthetic student)", "student", college_id=c1.id, department="CSE",
             year_of_study=3, interests=["web", "React"], career_goal="Full Stack Developer", daily_learning_hours=2),
        user("student2@demo.talentpath.dev", "Bala (synthetic student)", "student", college_id=c1.id, department="IT",
             year_of_study=4, interests=["data", "Python"], career_goal="Data Analyst"),
        user("student3@demo.talentpath.dev", "Chitra (synthetic student)", "student", college_id=c2.id,
             department="ECE", year_of_study=3, interests=["cloud"], career_goal="Cloud Engineer"),
        user("student4@demo.talentpath.dev", "Dev (synthetic student)", "student", college_id=c3.id, department="CSE",
             year_of_study=2, interests=["AI"], career_goal="AI Engineer"),
    ]
    user("mentor@demo.talentpath.dev", "Prof. Kumar (synthetic mentor)", "mentor", college_id=c1.id, department="CSE")
    user("tester@demo.talentpath.dev", "Tia (synthetic tester)", "tester")
    user("mentor2@demo.talentpath.dev", "Prof. Latha (synthetic mentor)", "mentor", college_id=c2.id,
         department="ECE")
    manager = user("manager@demo.talentpath.dev", "Meera (synthetic manager)", "manager",
                   current_location="Chennai")
    db.add_all([ManagerCollegeGrant(manager_id=manager.id, college_id=c1.id),
                ManagerCollegeGrant(manager_id=manager.id, college_id=c2.id)])

    today = date.today()
    associates = [
        dict(email="associate@demo.talentpath.dev", name="Ravi (synthetic associate)", employee_id="SYN-1001",
             experience_years=3, skill_cluster="Frontend", bench_days=20, current_location="Chennai",
             permanent_location="Chennai", interests=["Angular", "TypeScript"], career_goal="Full Stack Developer",
             claims={"javascript": 3, "react": 3, "html-css": 3}, verified={"javascript": 3, "react": 3}),
        dict(email="associate2@demo.talentpath.dev", name="Sana (synthetic associate)", employee_id="SYN-1002",
             experience_years=5, skill_cluster="Backend", bench_days=0, current_project="Synthetic Bank Portal",
             project_end=today + timedelta(days=60), current_location="Hyderabad", permanent_location="Chennai",
             claims={"python": 4, "fastapi": 3, "sql": 3}, verified={"python": 3, "sql": 2}),
        dict(email="associate3@demo.talentpath.dev", name="Tarun (synthetic associate)", employee_id="SYN-1003",
             experience_years=2, skill_cluster="Backend", bench_days=35, current_location="Bengaluru",
             permanent_location="Bengaluru", claims={"python": 3, "docker": 2}, verified={"python": 2}),
        dict(email="associate4@demo.talentpath.dev", name="Uma (synthetic associate)", employee_id="SYN-1004",
             experience_years=4, skill_cluster="Full Stack", bench_days=10, current_location="Chennai",
             permanent_location="Chennai", claims={"javascript": 3, "nodejs": 3, "react": 2, "sql": 2},
             verified={"javascript": 3, "python": 2}),
    ]
    for a in associates:
        u = user(a["email"], a["name"], "associate", employee_id=a["employee_id"],
                 experience_years=a["experience_years"], skill_cluster=a["skill_cluster"], bench_days=a["bench_days"],
                 current_project=a.get("current_project"), project_end_date=a.get("project_end"),
                 current_location=a["current_location"], permanent_location=a["permanent_location"],
                 interests=a.get("interests", []), career_goal=a.get("career_goal"))
        for tech, lvl in a["claims"].items():
            db.add(SkillClaim(user_id=u.id, technology_id=tech, claimed_level=lvl, source="experience"))
        for tech, lvl in a["verified"].items():
            db.add(VerifiedSkill(user_id=u.id, technology_id=tech, met=True, level=lvl, score=0.6 + 0.1 * lvl,
                                 components={"note": "SYNTHETIC seed record — not a real verification"},
                                 verified_concepts=[], remaining_weaknesses=[]))

    # synthetic learning evidence so college analytics are not empty
    demo_evidence = {
        students[1].id: {"python.basics": [1, 1], "python.lists": [1], "python.dicts": [0, 1], "sql.select": [1]},
        students[2].id: {"linux.shell": [1], "aws.core": [1, 0]},
        students[3].id: {"python.basics": [1], "python.recursion": [0, 0]},
    }
    for uid, per in demo_evidence.items():
        for concept, scores in per.items():
            for s in scores:
                xapi.record(db, user_id=uid, verb="answered", source="quiz", concept_id=concept, score=s,
                            detail={"synthetic": True})
            mastery.recompute(db, uid, concept)

    p = Project(manager_id=manager.id, name="SYNTHETIC: Retail Analytics Portal", role_id="full-stack-developer",
                start_date=today + timedelta(days=21), duration_weeks=16, location="Chennai", headcount=2)
    db.add(p)
    db.flush()
    db.add_all([ProjectRequirement(project_id=p.id, technology_id="javascript", required_level=3),
                ProjectRequirement(project_id=p.id, technology_id="react", required_level=2),
                ProjectRequirement(project_id=p.id, technology_id="python", required_level=2)])
    db.flush()
    # browser tests only (set by scripts/e2e-backend.mjs): demo learners who have already learned some technologies'
    # roadmap topics, so a journey can reach those assessments; format "email:tech+tech,email:tech"
    for pair in filter(None, os.getenv("TALENTPATH_E2E_ASSESSMENT_READY", "").split(",")):
        email, techs = pair.split(":", 1)
        learner = db.scalar(select(User).where(User.email == email))
        if learner is not None:
            ready_for_assessment(db, learner, *techs.split("+"))
    db.commit()
    return {"seeded": True, "password": DEMO_PASSWORD}


def ready_for_assessment(db: Session, user: User, *techs: str) -> None:
    """Demo and test data: one goal with these technologies whose roadmap topics and checkpoints are done, so their
    assessments are open (an assessment opens only after them)."""
    from app.core import roadmap as roadmaps
    from app.db.models import LearningGoal
    missing = [t for t in techs if t not in roadmaps.assessment_readiness(db, user.id)]
    if missing:
        goal = LearningGoal(user_id=user.id, entry_option="technology", technology_ids=missing)
        db.add(goal)
        db.flush()
        roadmaps.generate(db, user, goal)
    for r in roadmaps.active_roadmaps(db, user.id):
        reached: set[str] = set()
        for it in roadmaps.items(db, r):
            if it.technology_id not in techs or it.technology_id in reached:
                continue
            if it.kind == "assessment":
                reached.add(it.technology_id)
            elif it.kind in ("learn", "remediation", "checkpoint"):
                it.status = "done"
    db.flush()

if __name__ == "__main__":
    from app.db.session import SessionLocal, create_schema

    create_schema()
    with SessionLocal() as s:
        print(seed(s))
