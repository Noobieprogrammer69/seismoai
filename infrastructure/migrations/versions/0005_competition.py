"""Append-only preregistered prospective model comparisons."""

from alembic import op

from seismoai.db import CompetitionForecast, CompetitionProtocol, CompetitionVerification

revision = "0005_competition"
down_revision = "0004_verifications"


def upgrade():
    bind = op.get_bind()
    for model in (CompetitionProtocol, CompetitionForecast, CompetitionVerification):
        model.__table__.create(bind, checkfirst=True)
        if bind.dialect.name == "sqlite":
            for operation in ("UPDATE", "DELETE"):
                op.execute(
                    f"CREATE TRIGGER IF NOT EXISTS {model.__tablename__}_no_{operation.lower()} BEFORE {operation} ON {model.__tablename__} BEGIN SELECT RAISE(ABORT, 'Forecast archive is immutable'); END"
                )
        elif bind.dialect.name == "postgresql":
            op.execute(
                f"CREATE TRIGGER {model.__tablename__}_immutable BEFORE UPDATE OR DELETE ON {model.__tablename__} FOR EACH ROW EXECUTE FUNCTION reject_forecast_mutation()"
            )


def downgrade():
    raise RuntimeError("Restore a backup explicitly; scientific history must be retained")
