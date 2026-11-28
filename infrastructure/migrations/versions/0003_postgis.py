"""Optional PostGIS geometry/geography and immutable forecast triggers on PostgreSQL."""

from alembic import op

revision = "0003_postgis"
down_revision = "0002_nullable_depth"


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute(
        "ALTER TABLE earthquakes ADD COLUMN IF NOT EXISTS geom geometry(Point,4326) GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude,latitude),4326)) STORED"
    )
    op.execute(
        "ALTER TABLE earthquakes ADD COLUMN IF NOT EXISTS geog geography(Point,4326) GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude,latitude),4326)::geography) STORED"
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_events_geom ON earthquakes USING GIST(geom)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_events_geog ON earthquakes USING GIST(geog)")
    op.execute(
        "CREATE OR REPLACE FUNCTION reject_forecast_mutation() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Forecast archive is immutable'; END; $$"
    )
    op.execute("DROP TRIGGER IF EXISTS forecasts_immutable ON forecasts")
    op.execute(
        "CREATE TRIGGER forecasts_immutable BEFORE UPDATE OR DELETE ON forecasts FOR EACH ROW EXECUTE FUNCTION reject_forecast_mutation()"
    )


def downgrade():
    raise RuntimeError("Restore a backup explicitly; destructive downgrade disabled.")
