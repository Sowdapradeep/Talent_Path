"""Role-specific passport sections. The form and API use the same field definitions."""
from datetime import date, timedelta
from urllib.parse import urlsplit
import re

import phonenumbers
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from app.core import accounts, analytics, profiling, sessions
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.db.models import Passport, User, Roadmap, RoadmapItem, LearningGoal, Project, utcnow

COMMON = {
    "Introduction": "Headline:120|About me:1000|Country|Preferred language|Time zone|Mobile number:tel",
    "Links": "LinkedIn:url|GitHub:url|Portfolio:url|LeetCode:url|HackerRank:url",
    "Experience": "Title*|Organization*|Role|Start date*:date|End date:date|Currently working:Yes,No|Responsibilities:1000|Achievements:1000|Evidence:url",
    "Projects": "Title*|Organization|Role|Technologies|Start date*:date|End date:date|Currently working:Yes,No|Description:1000|Contributions:1000|GitHub:url|Live project:url|Evidence:url",
    "Credentials": "Certificate*|Issuer*|Credential ID|Issue date*:date|Expiry date:date|Verification link:url",
    "Achievements": "Title*|Category:Award,Hackathon,Badge,Other|Date:date|Description:1000|Evidence:url",
    "Skill experience": "Technology*|Category|Years:0-60|Last used:date|Evidence:url",
}
ROLES = {
    "student": {
        "Education": "University*|Registration number*|Degree*|Specialization|Semester*:1-16|Admission year*:1950-2100|Graduation year*:1951-2110|Grading scale:4,5,10,100|CGPA or percentage:0-100|Active backlogs:0-100",
        "Career": "Target role|Technology stack|Preferred location|Internship experience:1000|Available for internships:Yes,No",
        "Assignment": "Assigned mentor|Batch",
    },
    "associate": {
        "Career": "Primary skill*|Secondary skills|Relevant experience (years)*:0-60|Preferred career path",
        "Employment": "Employee ID*|Designation*|Department*|Business unit*|Band|Joining date*:date|Reporting manager*|Work location*",
        "Allocation": "Status*:Allocated,Bench,Training,Available|Allocation percentage*:0-100|Current project|Start date:date|End date:date|Bench since:date|Available from:date",
    },
    "manager": {
        "Employment": "Employee ID*|Designation*|Department*|Business unit*|Reporting manager|Work location",
        "Leadership": "Technology expertise|Resource responsibilities:1000|Team",
    },
    "mentor": {
        "Teaching": "Designation|Qualifications|Teaching years:0-60|Industry years:0-60|Expertise|Technologies|Mentoring availability",
        "Assignment": "Mentor ID|Assigned batches",
    },
}
MULTIPLE = {"Experience", "Projects", "Credentials", "Achievements", "Skill experience"}
MANAGED = {"Assignment", "Employment", "Allocation"}
DOMAINS = {"LinkedIn": "linkedin.com", "GitHub": "github.com", "LeetCode": "leetcode.com", "HackerRank": "hackerrank.com"}


def spec(role):
    return {"Introduction": COMMON["Introduction"], **ROLES.get(role, {}), **COMMON,
            "Preferences": "Portfolio visibility:Private,Managed viewers|Learning reminders:On,Off|Message notifications:On,Off"}


def fields(schema):
    for item in schema.split("|"):
        label, _, kind = item.partition(":")
        yield label.rstrip("*"), kind or "200", label.endswith("*")


def clean(schema, row):
    result = {}
    for label, kind, required in fields(schema):
        value = row.get(label, "").strip()
        if not value:
            if required:
                raise Invalid(f"{label} is required")
            continue
        limit = int(kind) if kind.isdigit() else 500 if kind == "url" else 200
        if len(value) > limit or any(c in "<>" or ord(c) < 32 and c not in "\n\r\t" for c in value):
            raise Invalid(f"Check {label} for unsupported characters or more than {limit} characters")
        try:
            if kind == "date":
                value = date.fromisoformat(value).isoformat()
                if label in {"Joining date", "Bench since", "Issue date", "Last used"} and value > date.today().isoformat():
                    raise Invalid(f"{label} cannot be in the future")
            elif kind == "tel":
                phone = phonenumbers.parse(value, None)
                if not phonenumbers.is_valid_number(phone):
                    raise Invalid("Use a valid mobile number with country code")
                value = phonenumbers.format_number(phone, phonenumbers.PhoneNumberFormat.E164)
            elif kind == "url":
                u = urlsplit(value)
                host = (u.hostname or "").removeprefix("www.")
                if (u.scheme != "https" or not host or "." not in host or u.username is not None or
                        re.search(r"[\\\s]", value) or (label in DOMAINS and
                        (host != DOMAINS[label] or not u.path.strip("/")))):
                    raise Invalid(f"Enter a valid HTTPS link for {label}")
                _ = u.port
            elif "," in kind and value not in kind.split(","):
                raise Invalid(f"Choose a valid {label}")
            elif "-" in kind:
                low, high = map(int, kind.split("-"))
                n = float(value)
                if not low <= n <= high or label in {"Admission year", "Graduation year", "Semester", "Active backlogs"} and not n.is_integer():
                    raise Invalid(f"Check the range for {label}")
            elif label in {"Registration number", "Employee ID", "Mentor ID"}:
                if not re.fullmatch(r"[A-Za-z0-9-]{2,20}", value):
                    raise Invalid(f"{label} needs 2–20 letters, digits or hyphens")
            elif kind.isdigit() and not any(c.isalpha() for c in value) and label not in {"Band", "Batch", "Credential ID", "Assigned batches"}:
                raise Invalid(f"Enter words for {label}")
        except (ValueError, phonenumbers.NumberParseException):
            raise Invalid(f"Check {label}") from None
        result[label] = value
    if set(row) - {k for k, _, _ in fields(schema)}:
        raise Invalid("Unexpected field")
    for start, end in [("Start date", "End date"), ("Issue date", "Expiry date"), ("Admission year", "Graduation year")]:
        if end in result and (start not in result or result[start] > result[end] or
                              start != "Start date" and result[start] == result[end]):
            raise Invalid(f"Check {start} and {end}")
    if result.get("Currently working") == "Yes" and "End date" in result:
        raise Invalid("Remove the end date for an ongoing position")
    if "CGPA or percentage" in result and ("Grading scale" not in result or float(result["CGPA or percentage"]) > float(result["Grading scale"])):
        raise Invalid("Choose a grading scale that covers your score")
    return result


def target_for(db, viewer, uid):
    user = db.get(User, uid)
    if not user:
        raise NotFound("Profile unavailable")
    if viewer.id != uid and not accounts.can_manage(db, viewer, user):
        raise Forbidden("This profile is outside your scope")
    return user


def editable(viewer, user, key):
    if viewer.id == user.id:
        return key not in MANAGED
    return key in MANAGED and viewer.role in {"admin", "manager", "mentor"}


def get_record(db, user):
    return db.get(Passport, user.id) or Passport(user_id=user.id, sections={}, pending={})


def save(db, viewer, user, key, rows, revision):
    schema = spec(user.role).get(key)
    if not schema or not editable(viewer, user, key):
        raise Forbidden("You cannot change this section")
    record = get_record(db, user)
    if revision != (record.revision or 0):
        raise Conflict("Profile changed. Reload before saving.")
    if len(rows) > (30 if key in MULTIPLE else 1) or not rows and key not in MULTIPLE:
        raise Invalid("Check the number of entries")
    entries = [clean(schema, r) for r in rows]
    data = entries[0] if entries else {}
    if key == "Skill experience" and len({r["Technology"].casefold() for r in entries}) != len(entries):
        raise Invalid("Each technology can appear once")
    if key in {"Education", "Credentials"}:
        record.sections = {k:v for k,v in record.sections.items() if k != key+" review"}
    if key == "Education":
        record.registration = f'{user.college_id}:{data["Registration number"].casefold()}'
    if key == "Employment":
        employee = data["Employee ID"]
        if db.scalar(select(User.id).where(User.id != user.id, User.employee_id.ilike(employee))):
            raise Conflict("Employee ID already assigned")
        if len(data["Department"]) > 100:
            raise Invalid("Department is limited to 100 characters")
        record.employee = employee.lower()
        user.employee_id, user.department = employee, data["Department"]
    if key == "Career" and user.role == "associate":
        if user.experience_years is None or float(data["Relevant experience (years)"]) > user.experience_years:
            raise Invalid("Set total experience in Edit profile first. Relevant experience cannot exceed it.")
    if key == "Allocation":
        allocated = data["Status"] == "Allocated"
        if allocated and (not data.get("Current project") or not data.get("Start date") or not float(data["Allocation percentage"])):
            raise Invalid("An allocation needs a project, start date and positive percentage")
        if not allocated and (float(data["Allocation percentage"]) or {"Start date", "End date", "Current project"} & data.keys()):
            raise Invalid("Clear the project and dates and use 0% for unallocated staff")
        if (data["Status"] == "Bench") != ("Bench since" in data):
            raise Invalid("Supply a bench start date only for employees on the bench")
        user.current_project = data.get("Current project")
        user.project_start_date = date.fromisoformat(data["Start date"]) if allocated else None
        user.project_end_date = date.fromisoformat(data["End date"]) if "End date" in data else None
        user.bench_days = (date.today() - date.fromisoformat(data["Bench since"])).days if "Bench since" in data else 0
    record.sections = {**record.sections, key: entries}
    db.add(record)
    sessions.audit(db, user, f"Updated {key}", viewer)
    try:
        db.flush()
    except (IntegrityError, StaleDataError):
        raise Conflict("ID already assigned or profile changed. Reload and check your details.") from None
    return {"revision": record.revision}


def report(db, user):
    from app.core.roadmap import active_roadmaps
    metrics = analytics.personal(db, user)
    days = {d["date"]: d["events"] for d in metrics["activity_by_day"]}
    today = utcnow().date()
    streak = 0
    cursor = today if today.isoformat() in days else today - timedelta(days=1)
    while cursor.isoformat() in days:
        streak += 1
        cursor -= timedelta(days=1)
    active = active_roadmaps(db, user.id)
    items = list(db.scalars(select(RoadmapItem).where(RoadmapItem.roadmap_id.in_([r.id for r in active]))))
    done = [i for i in items if i.status == "done"]
    hours = sum(i.est_hours for i in done)
    verified = profiling.verified_levels(db, user.id)
    required = {}
    for goal in db.scalars(select(LearningGoal).where(LearningGoal.user_id == user.id, LearningGoal.status == "active")):
        levels, _ = profiling.goal_requirements(db, goal)
        for tech, level in levels.items():
            required[tech] = max(required.get(tech, 0), level)
    gaps = [k for k, level in required.items() if verified.get(k, 0) < level]
    completed = [r for r in active if any(i.roadmap_id == r.id for i in done)
                 and all(i.status == "done" for i in items if i.roadmap_id == r.id)]
    return {"mastery": metrics["mastery_by_technology"], "days": days, "streak": streak,
            "skills": profiling.skill_profile(db, user), "readiness": round(100*(1-len(gaps)/len(required))) if required else None,
            "gaps": gaps, "hours": round(hours, 1), "done": len(done), "total": len(items),
            "completed": len(completed), "daily": user.daily_learning_hours,
            "remaining": round((sum(i.est_hours for i in items)-hours)/max(1, user.daily_learning_hours), 1)}


def view(db, viewer, user):
    record = get_record(db, user)
    own = viewer.id == user.id
    sections = record.sections
    prefs = sections.get("Preferences", [{}])[0]
    visible = own or prefs.get("Portfolio visibility") == "Managed viewers"
    schema = {key: s for key, s in spec(user.role).items() if own or key in MANAGED or
              key != "Preferences" and (visible or key in {"Education", "Career", "Teaching", "Leadership"})}
    data = {k: sections[k] for k in schema if k in sections}
    if not own and "Introduction" in data:
        data["Introduction"] = [{k:v for k,v in data["Introduction"][0].items() if k in {"Headline", "About me"}}]
    if "Employment" in schema and "Employment" not in data and user.employee_id:
        data["Employment"] = [{"Employee ID": user.employee_id}]
    bench = data.get("Allocation", [{}])[0].get("Bench since")
    out = {"schema": schema, "multiple": sorted(MULTIPLE), "data": data, "revision": record.revision or 0,
           "editable": [k for k in schema if editable(viewer, user, k)], "email_verified": record.verified_email == user.email,
           "bench": (date.today()-date.fromisoformat(bench)).days if bench else user.bench_days}
    out["reviews"] = {k: sections[k+" review"] for k in ("Education", "Credentials")
                      if k in data and k+" review" in sections}
    if own:
        out["factor"] = bool(record.secret)
        checks = {"Name": user.name, "Email": user.email, "Location": user.current_location,
                  "Headline": data.get("Introduction", [{}])[0].get("Headline"), "About me": data.get("Introduction", [{}])[0].get("About me"),
                  **{k: data.get(k) for k in ROLES.get(user.role, {}) if k not in MANAGED}}
        if user.role == "student":
            checks.update(College=user.college_id, Department=user.department, Year=user.year_of_study)
        out["missing"] = [k for k,v in checks.items() if not v]
        out["completion"] = round(100*(1-len(out["missing"])/len(checks)))
    if user.role in {"student", "associate", "manager", "mentor"}:
        out["report"] = report(db, user)
    if user.role == "manager" and own:
        out["workforce"] = analytics.workforce(db, user)
        from app.core import talent_selection
        out["projects"] = []
        ready = set()
        for project in db.scalars(select(Project).where(Project.manager_id == user.id)):
            out["projects"].append(project.name)
            ready.update(c["user_id"] for c in talent_selection.rank_candidates(db, user, project)
                         if c["coverage"] == 1 and c["available"] and c["location_fit"])
        count = out["workforce"]["associates"]
        out["team_ready"] = round(100*len(ready)/count) if count and out["projects"] else None
    if user.role == "mentor" and own and user.college_id:
        group = analytics.college(db, user, user.college_id)
        students = list(db.scalars(select(User).where(User.role=="student", User.college_id==user.college_id)))
        finished = sum(analytics.student_summary(db, student)["roadmap_progress"] == 1 for student in students)
        out["classroom"] = {"students": group["students"], "ready": group["campus_to_corporate_ready"],
                            "mastery": group["avg_mastery"], "completion": finished/len(students) if students else None}
    return out
