"""Professional profile endpoints."""
from datetime import timedelta
from io import BytesIO
import hashlib
import hmac
import json
import os
import re
import secrets

import httpx
import pyotp
from fastapi import APIRouter, Depends, Form, UploadFile, Request, Response
from PIL import Image
from pydantic import BaseModel, Field, EmailStr
from pypdf import PdfReader
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db, get_llm
from app.api.security import hash_password, verify_password, decode_token
from app.api.ratelimit import get_limiter
from app.config import settings
from app.core import passport, sessions, mailer, accounts, validation
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.core.validation import NewPassword
from app.db.models import ProfileEvent, ProfileFile, SkillCertificate, User, utcnow

router = APIRouter(prefix="/api/passport", tags=["Professional profile"])
DB = Depends(get_db)
ME = Depends(current_user)


class Section(BaseModel):
    """Request body for saving a profile section: its rows and the revision it was edited from."""
    revision: int
    rows: list[dict[str, str]] = Field(max_length=30)


@router.get("/person/{uid}")
def read(uid: int, db: Session = DB, user: User = ME):
    """Return a profile the user may see (their own or a person they manage)."""
    return passport.view(db, user, passport.target_for(db, user, uid))


@router.put("/person/{uid}/{section}")
def update(uid: int, section: str, body: Section, db: Session = DB, user: User = ME):
    """Save one profile section; refused if the profile changed since it was loaded."""
    return passport.save(db, user, passport.target_for(db, user, uid), section, body.rows, body.revision)


@router.post("/summary")
def summary(db: Session = DB, user: User = ME, llm=Depends(get_llm), limiter=Depends(get_limiter)):
    """Write a short summary of the user's verified strengths and one suggestion with the AI model (5 a minute), or from
    the learning record when no model answers.
    """
    key = f"summary:{user.id}"
    limiter.check(key, 5)
    limiter.hit(key)
    r = passport.report(db, user)
    facts = {"verified": [v["technology"] for v in r["skills"]["verified"] if v["met"]],
             "needs_verification": r["gaps"], "mastery": r["mastery"]}
    try:
        raw = llm.catalog_json("Return a JSON object with one string field summary. Write two short sentences about verified strengths and one learning suggestion. Use only these facts.", json.dumps(facts))
        result = json.loads(raw or "{}").get("summary")
        if isinstance(result, str) and result.strip():
            return {"text": result[:1200], "source": "AI suggestion"}
    except Exception:
        pass
    strengths = ", ".join(facts["verified"]) or "None yet"
    next_step = "Practise " + ", ".join(r["gaps"][:3]) if r["gaps"] else "Review your next roadmap step or choose a new goal"
    return {"text": f"Verified skills — {strengths}. {next_step}.", "source": "Learning record summary"}


@router.get("/countries")
def countries(user: User = ME):
    """Countries for the Country search and the mobile number's country code."""
    return passport.COUNTRIES


@router.get("/documents")
def files(db: Session = DB, user: User = ME):
    """List the user's uploaded documents."""
    return [{"id": f.id, "name": f.name, "kind": f.kind} for f in db.scalars(
        select(ProfileFile).where(ProfileFile.user_id == user.id).order_by(ProfileFile.id.desc()))]


def store_document(db: Session, user: User, kind: str, file: UploadFile) -> ProfileFile:
    """Check an uploaded document and keep it in the user's private documents."""
    if user.role == "admin":
        raise Forbidden("Administrator accounts do not keep documents")
    if kind not in {"Resume", "Certificate", "Project"} or len(files(db, user)) >= 30:
        raise Invalid("Choose a valid document type and keep up to 30 files")
    raw = file.file.read(5242881)
    if not raw or len(raw) > 5242880:
        raise Invalid("Choose a non-empty file up to 5 MB")
    name = re.sub(r"[^a-zA-Z0-9_. -]", "_", file.filename or "document")[-140:]
    try:
        if raw.startswith(b"%PDF-") and name.lower().endswith(".pdf"):
            pdf = PdfReader(BytesIO(raw), strict=True)
            if pdf.is_encrypted or not len(pdf.pages) or any(k in pdf.root_object for k in ["/OpenAction", "/AA", "/JavaScript"]):
                raise ValueError()
            mime = "application/pdf"
        else:
            with Image.open(BytesIO(raw), formats=["JPEG", "PNG"]) as image:
                if kind == "Resume" or image.width*image.height > 16000000:
                    raise ValueError()
                fmt = image.format
                if not name.lower().endswith((".jpg", ".jpeg") if fmt == "JPEG" else (".png",)):
                    raise ValueError()
                buf = BytesIO()
                image.save(buf, format=fmt)
                raw = buf.getvalue()
                if len(raw) > 5242880:
                    raise ValueError()
                mime = Image.MIME[fmt]
    except Exception:
        raise Invalid("Use a readable PDF for resumes, or PDF, JPG or PNG for evidence") from None
    doc = ProfileFile(user_id=user.id, name=name, data=raw, mime=mime, kind=kind)
    db.add(doc)
    sessions.audit(db, user, "Uploaded " + kind)
    db.flush()
    return doc


@router.post("/documents/{kind}")
def upload(kind: str, file: UploadFile, db: Session = DB, user: User = ME):
    """Upload a document of the given kind to the user's profile."""
    return {"saved": True, "id": store_document(db, user, kind, file).id}


@router.post("/certificates")
def add_certificate(file: UploadFile, certificate: str = Form(...), issuer: str = Form(...),
                    issue_date: str = Form(""), db: Session = DB, user: User = ME):
    """Upload a certificate (name, provider, file) and add it to the profile's Credentials and Certifications."""
    try:
        certificate, issuer = validation.certificate_text(certificate), validation.certificate_text(issuer)
    except ValueError as e:
        raise Invalid(str(e)) from None
    if len(certificate) < 2 or len(issuer) < 2 or len(certificate) > 80 or len(issuer) > 80:
        raise Invalid("Enter the certificate name and the provider (2 to 80 characters each)")
    schema = passport.spec(user.role)["Credentials"]
    row = passport.clean(schema, {"Certificate": certificate, "Issuer": issuer, "Issue date": issue_date})
    doc = store_document(db, user, "Certificate", file)
    record = passport.get_record(db, user)
    rows = list(record.sections.get("Credentials", [])) + [row]
    if len(rows) > 30:
        raise Invalid("Keep up to 30 credentials")
    passport.save(db, user, user, "Credentials", rows, record.revision or 0)
    entry = certificate + validation.CERT_SEPARATOR + issuer
    if entry.casefold() not in {c.casefold() for c in (user.certifications or [])}:
        user.certifications = [*(user.certifications or []), entry][-30:]
    db.flush()
    return {"id": doc.id, "name": doc.name, "kind": doc.kind, "certification": entry}


def owned_file(db, user, fid):
    """Return the user's own uploaded document, or raise NotFound."""
    doc = db.get(ProfileFile, fid)
    if not doc or doc.user_id != user.id:
        raise NotFound("Document unavailable")
    return doc


@router.get("/documents/{fid}")
def download(fid: int, db: Session = DB, user: User = ME):
    """Download one of the user's documents."""
    doc = owned_file(db, user, fid)
    return Response(doc.data, media_type=doc.mime, headers={"Content-Disposition": f'attachment; filename="{doc.name}"',
                    "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/person/{uid}/certificates/{fid}")
def skill_certificate(uid: int, fid: int, db: Session = DB, user: User = ME):
    """A certificate the person attached to a claimed skill, for them and the people who manage them."""
    target = passport.target_for(db, user, uid)
    linked = db.scalar(select(SkillCertificate.file_id).where(SkillCertificate.user_id == target.id,
                                                              SkillCertificate.file_id == fid))
    doc = db.get(ProfileFile, fid) if linked else None
    if not doc:
        raise NotFound("Certificate unavailable")
    return Response(doc.data, media_type=doc.mime, headers={"Content-Disposition": f'attachment; filename="{doc.name}"',
                    "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.delete("/documents/{fid}")
def delete(fid: int, db: Session = DB, user: User = ME):
    """Delete one of the user's documents and its links to claimed skills."""
    doc = owned_file(db, user, fid)
    for link in db.scalars(select(SkillCertificate).where(SkillCertificate.file_id == doc.id)):
        db.delete(link)
    db.delete(doc)
    sessions.audit(db, user, "Removed a document")
    return {"removed": True}


@router.get("/security")
def security(request: Request, db: Session = DB, user: User = ME):
    """Return the user's account security state: two-factor sign-in, recovery codes left, email and SMS availability
    and, for administrators only, active sessions and sign-in history.
    """
    record = passport.get_record(db, user)
    sid = decode_token(request.headers["authorization"].split(" ",1)[1]).get("sid")
    admin = user.role == "admin"  # active sessions and sign-in history are shown to administrators only
    events = list(db.scalars(select(ProfileEvent).where(ProfileEvent.user_id == user.id).order_by(ProfileEvent.id.desc()).limit(50))) if admin else []
    active = db.scalars(select(ProfileEvent).where(ProfileEvent.user_id == user.id, ProfileEvent.expires > utcnow())) if admin else []
    return {"remaining_codes": len(record.sections.get("_recovery", [])), "factor": bool(record.secret), "email": settings.email_enabled,
            "sms": bool(os.getenv("TALENTPATH_SMS_WEBHOOK","").startswith("https://")),
            "phone_verified": bool(record.verified_phone and record.verified_phone == record.sections.get("Introduction",[{}])[0].get("Mobile number")),
            "sessions": [{"current": s.session_id == sid, "start": s.created, "expires": s.expires} for s in active],
            "history": [{"action": e.action, "date": e.created, "actor": e.actor_id} for e in events]}


class Confirm(BaseModel):
    """Request body for an account security action: the current password, the two-factor code, and the new password,
    email or verification code.
    """
    password: str = Field(min_length=1, max_length=128)
    otp: str = Field(default="", pattern="^(?:[0-9]{0,6}|[a-fA-F0-9]{16})$")
    new_password: NewPassword | None = None
    email: EmailStr | None = None
    code: str = Field(default="", pattern="^[0-9]{0,6}$")


@router.post("/security/{action}")
def change(action: str, body: Confirm, response: Response, db: Session = DB, user: User = ME, limiter=Depends(get_limiter)):
    """Run an account security action after checking the current password (8 a minute): set up, enable or disable
    two-factor sign-in, replace recovery codes, send and check an email or phone verification code, change the
    password, or sign out everywhere. Other sessions end afterwards.
    """
    response.headers["Cache-Control"] = "no-store"
    key = f"security:{user.id}"
    limiter.check(key, 8)
    limiter.hit(key)
    if not verify_password(body.password, user.password_hash):
        raise Invalid("Check your current password")
    sessions.check_factor(db, user, body.otp, limiter)
    record = passport.get_record(db, user)
    db.add(record)
    expiry = (utcnow()+timedelta(minutes=10)).isoformat()
    pending = record.pending
    if action == "setup" and not record.secret:
        secret = pyotp.random_base32()
        codes = [secrets.token_hex(8).upper() for _ in range(8)]
        record.pending = {"secret": secret, "expiry": expiry,
                          "digests": [sessions.recovery_digest(code) for code in codes]}
        return {"secret": secret, "uri": pyotp.TOTP(secret).provisioning_uri(user.email, issuer_name="TalentPath"),
                "codes": codes}
    if action == "cancel":
        record.pending = {}
        return {"cancelled": True}
    if action == "regenerate" and record.secret:
        codes = [secrets.token_hex(8).upper() for _ in range(8)]
        record.sections = {**record.sections, "_recovery": [sessions.recovery_digest(c) for c in codes]}
        sessions.audit(db, user, "Replaced recovery codes")
        return {"codes": codes}
    if action in {"email", "phone"}:
        dest = (body.email or user.email).lower() if action == "email" else record.sections.get("Introduction",[{}])[0].get("Mobile number")
        if not dest or len(dest) > 200:
            raise Invalid("Check your contact details first")
        code = f"{secrets.randbelow(1000000):06d}"
        msg = f"Your TalentPath verification code is {code}. It expires in 10 minutes."
        if action == "email":
            if not settings.email_enabled or not mailer.send(dest, "Verify your TalentPath email", msg):
                raise Invalid("Email delivery is unavailable")
        else:
            url = os.getenv("TALENTPATH_SMS_WEBHOOK","")
            try:
                if not url.startswith("https://") or not httpx.post(url,json={"to": dest,"message":msg}, timeout=8).is_success:
                    raise Invalid("SMS delivery is unavailable")
            except httpx.HTTPError:
                raise Invalid("SMS delivery is unavailable") from None
        record.pending = {"kind":action,"dest":dest,"expiry":expiry,"digest":hashlib.sha256(code.encode()).hexdigest()}
        return {"sent": True}
    if action in {"enable", "verify"} and pending.get("expiry","") <= utcnow().isoformat():
        raise Invalid("Request a fresh code")
    if action == "enable":
        if record.secret or not pending.get("secret") or not pyotp.TOTP(pending["secret"]).verify(body.code):
            raise Invalid("Enter your authenticator code")
        record.secret = pending["secret"]
        record.sections = {**record.sections, "_recovery": pending.get("digests", [])}
    elif action == "disable" and record.secret:
        record.secret = None
        record.sections = {k:v for k,v in record.sections.items() if k != "_recovery"}
    elif action == "verify":
        if not hmac.compare_digest(pending.get("digest",""), hashlib.sha256(body.code.encode()).hexdigest()):
            raise Invalid("Check your verification code")
        dest = pending["dest"]
        if pending["kind"] == "email":
            if db.scalar(select(User.id).where(func.lower(User.email)==dest, User.id != user.id)):
                raise Conflict("Email already in use")
            record.verified_email = user.email = dest
        else:
            record.verified_phone = dest
    elif action == "password" and body.new_password:
        accounts._not_email(body.new_password, user.email)
        user.password_hash = hash_password(body.new_password)
    elif action != "logout":
        raise Invalid("Check the requested account action")
    record.pending = {}
    if action != "password":
        user.password_hash = hash_password(body.password)
    sessions.revoke(db, user)
    sessions.audit(db, user, "Account security · " + action)
    return {"logout": True}


class Review(BaseModel):
    """Request body: the profile revision being reviewed."""
    revision: int


@router.post("/person/{uid}/{section}/review")
def review(uid: int, section: str, body: Review, db: Session = DB, user: User = ME):
    """Mark another person's Education or Credentials section as reviewed."""
    target = passport.target_for(db, user, uid)
    data = passport.view(db, user, target)
    if user.id == uid or section not in {"Education","Credentials"} or not data["data"].get(section):
        raise Invalid("Choose a visible section on a managed profile")
    record = passport.get_record(db, target)
    if record.revision != body.revision:
        raise Conflict("Details changed. Reload and review the new version.")
    record.sections = {**record.sections, section+" review": {"by":user.id, "date":utcnow().date().isoformat()}}
    sessions.audit(db, target, "Reviewed "+section, user)
    return {"reviewed":True}


@router.post("/sign-out")
def sign_out(request: Request, db: Session = DB, user: User = ME):
    """End the current sign-in session."""
    sid = decode_token(request.headers["authorization"].split(" ",1)[1]).get("sid")
    if sid:
        event = db.scalar(select(ProfileEvent).where(ProfileEvent.session_id==sid, ProfileEvent.user_id==user.id))
        if event:
            event.expires = utcnow()
    return {"signed_out":True}
