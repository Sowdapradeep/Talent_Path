"""Skill levels granted by an administrator (skill_grants)."""
from alembic import op
from app.db.models import SkillGrant

revision = "c4d2b9e7a1f3"
down_revision = "a7c3e91f2d40"


def upgrade():
    SkillGrant.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    SkillGrant.__table__.drop(op.get_bind(), checkfirst=True)
