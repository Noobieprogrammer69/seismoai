"""Initial research schema. Existing local bootstrap databases can be stamped at this revision."""

from alembic import op

from seismoai.db import Base

revision = "0001_catalog"
down_revision = None


def upgrade():
    Base.metadata.create_all(op.get_bind())


def downgrade():
    raise RuntimeError("Destructive schema downgrades are disabled; restore a backup explicitly.")
