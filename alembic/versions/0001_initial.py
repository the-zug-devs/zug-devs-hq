"""Initial: module schemas, wealth tables, view. Schema only.

Squashed 2026-12-26, pre-first-deploy: no database
had ever been created anywhere, so the original 0001 (EAV+SCD2) +
0002 (seed 24 definitions) + 0003 (raw events/readings, in_paper,
cadence definitions) chain carried no compatibility obligation and was
replaced by this single initial migration creating the final schema
directly. From first deploy onward, migrations are append-only.

Design (2026-12-26): auto-increment bigint PKs on every
table; raw occurrences stored in metric_event (things that happen)
and metric_reading (measurements), judgments derived at read time —
no weekly rollup table. No cadence kind: long-window rows are ordinary metrics (target 1
per window, count aggregation) possibly with in_paper=false
(app-only; paper-facing queries filter in_paper=true).

app_user (public schema, platform-level identity serving all modules)
was folded into this same initial migration 2026-12-26 under the same
pre-first-deploy squash rule — still no database has ever existed.
metric_exemption (folded in 2027-01-01, same squash rule: still no
database created) records periods where the opportunity to do a
metric did not exist — type vacation / office_closure / holiday /
no_scheduled_event / other; metric_key NULL covers every metric.
Derivation shrinks the expected target for exempt days; a fully
exempt window is unscored (status NULL), never behind. The raw
layer is never rewritten.
metric_event/metric_reading carry user_id FKs to it; definitions stay
global for now. databricks_user_id is nullable-until-known (unique;
Postgres allows multiple NULLs), no seeded value.

Hand-written: autogenerate misses the view and the partial unique
index (one current definition per metric_key). NO seed definitions: this repo is public, so real metric
definitions live only in the database, seeded privately at deploy
time (POST /api/wealth/definitions). An empty database yields an
empty metrics list, handled gracefully by the UI.

Revision ID: 0001
"""
import sqlalchemy as sa

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    for schema in ("gym", "food", "wealth"):
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    # Platform identity, above the per-module schemas. No seed row:
    # the owner's row is created on first authenticated request.
    op.create_table(
        "app_user",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("entra_oid", sa.String, nullable=False, unique=True),
        sa.Column("display_name", sa.String, nullable=True),
        sa.Column("email", sa.String, nullable=True),
        sa.Column("avatar_url", sa.String, nullable=True),
        sa.Column("databricks_user_id", sa.String, nullable=True,
                  unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        schema="public",
    )
    op.create_index("ix_app_user_entra_oid", "app_user", ["entra_oid"],
                    schema="public")
    op.create_table(
        "metric_definition",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("metric_key", sa.String, nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("wealth", sa.String, nullable=False),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("unit", sa.String, nullable=False),
        sa.Column("target_value", sa.Numeric, nullable=True),
        sa.Column("comparison", sa.String, nullable=True),
        sa.Column("window_days", sa.Integer, nullable=True),
        sa.Column("aggregation", sa.String, nullable=True),
        sa.Column("formula_text", sa.Text, nullable=False),
        sa.Column("in_paper", sa.Boolean, nullable=False,
                  server_default=sa.true()),
        sa.Column("valid_from", sa.Date, nullable=False),
        sa.Column("valid_to", sa.Date, nullable=True),
        sa.Column("is_current", sa.Boolean, nullable=False,
                  server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.UniqueConstraint("metric_key", "version"),
        sa.CheckConstraint("kind IN ('goal','metric')"),
        sa.CheckConstraint("comparison IN ('gte','lte','eq')"),
        sa.CheckConstraint(
            "aggregation IS NULL OR aggregation IN "
            "('count','sum','avg','latest','diff','ratio')",
            name="metric_definition_aggregation_check"),
        sa.CheckConstraint("valid_to IS NULL OR valid_to > valid_from"),
        sa.CheckConstraint("is_current = (valid_to IS NULL)"),
        schema="wealth",
    )
    op.create_index("metric_definition_one_current", "metric_definition",
                    ["metric_key"], unique=True, schema="wealth",
                    postgresql_where=sa.text("is_current"))
    op.create_table(
        "metric_event",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("user_id", sa.BigInteger,
                  sa.ForeignKey("public.app_user.id"), nullable=False),
        sa.Column("metric_key", sa.String, nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("magnitude", sa.Numeric, nullable=True),
        sa.Column("source", sa.String, nullable=False,
                  server_default="manual"),
        sa.Column("recorded_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "metric_key", "occurred_at",
                            "source"),
        schema="wealth",
    )
    op.create_index("metric_event_key_time", "metric_event",
                    ["metric_key", "occurred_at"], schema="wealth")
    op.create_index("ix_metric_event_user_id", "metric_event",
                    ["user_id"], schema="wealth")
    op.create_table(
        "metric_reading",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("user_id", sa.BigInteger,
                  sa.ForeignKey("public.app_user.id"), nullable=False),
        sa.Column("metric_key", sa.String, nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("value", sa.Numeric, nullable=False),
        sa.Column("source", sa.String, nullable=False,
                  server_default="manual"),
        sa.Column("recorded_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "metric_key", "measured_at",
                            "source"),
        schema="wealth",
    )
    op.create_index("metric_reading_key_time", "metric_reading",
                    ["metric_key", "measured_at"], schema="wealth")
    op.create_index("ix_metric_reading_user_id", "metric_reading",
                    ["user_id"], schema="wealth")
    op.create_table(
        "metric_exemption",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("user_id", sa.BigInteger,
                  sa.ForeignKey("public.app_user.id"), nullable=False),
        sa.Column("metric_key", sa.String, nullable=True),
        sa.Column("start_date", sa.Date, nullable=False),
        sa.Column("end_date", sa.Date, nullable=False),
        sa.Column("type", sa.String, nullable=False),
        sa.Column("reason", sa.Text, nullable=True),
        sa.Column("source", sa.String, nullable=False,
                  server_default="manual"),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.CheckConstraint(
            "type IN ('vacation','office_closure','holiday',"
            "'no_scheduled_event','other')",
            name="metric_exemption_type_check"),
        sa.CheckConstraint("end_date >= start_date"),
        schema="wealth",
    )
    op.create_index("metric_exemption_user_dates", "metric_exemption",
                    ["user_id", "start_date", "end_date"],
                    schema="wealth")
    op.create_index("ix_metric_exemption_user_id", "metric_exemption",
                    ["user_id"], schema="wealth")
    op.execute(
        "CREATE OR REPLACE VIEW wealth.current_definition AS "
        "SELECT * FROM wealth.metric_definition WHERE is_current")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS wealth.current_definition")
    op.drop_table("metric_exemption", schema="wealth")
    op.drop_table("metric_reading", schema="wealth")
    op.drop_table("metric_event", schema="wealth")
    op.drop_table("metric_definition", schema="wealth")
    op.drop_table("app_user", schema="public")
    for schema in ("wealth", "food", "gym"):
        op.execute(f"DROP SCHEMA IF EXISTS {schema}")
