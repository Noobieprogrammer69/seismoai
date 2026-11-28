"""Append-only catalog-versioned forecast verification records."""

import sqlalchemy as sa
from alembic import op

revision = "0004_verifications"
down_revision = "0003_postgis"


def upgrade():
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("forecast_verifications"):
        op.create_table(
            "forecast_verifications",
            sa.Column("forecast_id", sa.String(80), primary_key=True),
            sa.Column("catalog_hash", sa.String(64), primary_key=True),
            sa.Column("evaluated_at", sa.DateTime, nullable=False),
            sa.Column("result", sa.JSON, nullable=False),
        )
    if bind.dialect.name == "sqlite":
        for operation in ("UPDATE", "DELETE"):
            op.execute(
                f"CREATE TRIGGER IF NOT EXISTS forecast_verifications_no_{operation.lower()} BEFORE {operation} ON forecast_verifications BEGIN SELECT RAISE(ABORT, 'Forecast archive is immutable'); END"
            )
    elif bind.dialect.name == "postgresql":
        op.execute(
            "CREATE TRIGGER forecast_verifications_immutable BEFORE UPDATE OR DELETE ON forecast_verifications FOR EACH ROW EXECUTE FUNCTION reject_forecast_mutation()"
        )


def downgrade():
    raise RuntimeError("Restore a backup explicitly; verification history must be retained.")
