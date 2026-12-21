"""Two-way conversations (chat_messages)."""
from alembic import op
from app.db.models import ChatMessage

revision = "a7c3e91f2d40"
down_revision = "e805f7443d51"


def upgrade():
    ChatMessage.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    ChatMessage.__table__.drop(op.get_bind(), checkfirst=True)
