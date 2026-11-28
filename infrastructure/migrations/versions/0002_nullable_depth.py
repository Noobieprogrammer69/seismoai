"""Preserve historical earthquakes with unknown source depth."""

import sqlalchemy as sa
from alembic import op

revision = "0002_nullable_depth"
down_revision = "0001_catalog"


def upgrade():
    with op.batch_alter_table("earthquakes") as batch:
        batch.alter_column("depth", existing_type=sa.Float(), nullable=True)


def downgrade():
    raise RuntimeError("Cannot restore NOT NULL without discarding legitimate unknown-depth records.")
