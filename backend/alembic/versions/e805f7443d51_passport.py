"""Professional profiles, attachments and account activity."""
from alembic import op
from app.db.models import NotificationState, Passport, ProfileEvent, ProfileFile

revision = "e805f7443d51"
down_revision = "6655bf60b191"


def upgrade():
    for model in (Passport, ProfileEvent, ProfileFile, NotificationState):
        model.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    for model in (NotificationState, ProfileFile, ProfileEvent, Passport):
        model.__table__.drop(op.get_bind(), checkfirst=True)
