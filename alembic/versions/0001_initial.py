"""Initial: module schemas + wealth tables, views, partial index.

Hand-written: autogenerate misses views and the partial unique index
(one current definition per metric_key).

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
        sa.Column("valid_from", sa.Date, nullable=False),
        sa.Column("valid_to", sa.Date, nullable=True),
        sa.Column("is_current", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.UniqueConstraint("metric_key", "version"),
        sa.CheckConstraint("kind IN ('goal','metric')"),
        sa.CheckConstraint("comparison IN ('gte','lte','eq')"),
        sa.CheckConstraint("valid_to IS NULL OR valid_to > valid_from"),
        sa.CheckConstraint("is_current = (valid_to IS NULL)"),
        schema="wealth",
    )
    op.create_index("metric_definition_one_current", "metric_definition",
                    ["metric_key"], unique=True, schema="wealth",
                    postgresql_where=sa.text("is_current"))
    op.create_table(
        "metric_value",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("metric_key", sa.String, nullable=False),
        sa.Column("week_start", sa.Date, nullable=False),
        sa.Column("value", sa.Numeric, nullable=False),
        sa.Column("source", sa.String, nullable=False, server_default="manual"),
        sa.Column("recorded_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.UniqueConstraint("metric_key", "week_start"),
        schema="wealth",
    )
    op.create_index("metric_value_key_week", "metric_value",
                    ["metric_key", "week_start"], schema="wealth")
    op.execute("\nCREATE OR REPLACE VIEW wealth.current_definition AS\nSELECT * FROM wealth.metric_definition WHERE is_current;\nCREATE OR REPLACE VIEW wealth.metric_status AS\nSELECT d.metric_key, d.name, d.wealth, d.kind, d.unit, d.target_value,\n       d.comparison, d.window_days, d.aggregation, d.formula_text,\n       d.version AS definition_version,\n       v.week_start AS latest_week, v.value AS latest_value,\n       CASE WHEN d.kind='goal' OR d.target_value IS NULL OR v.value IS NULL\n              THEN NULL\n            WHEN d.comparison='gte' AND v.value>=d.target_value THEN 'on_track'\n            WHEN d.comparison='lte' AND v.value<=d.target_value THEN 'on_track'\n            WHEN d.comparison='eq' AND v.value=d.target_value THEN 'on_track'\n            ELSE 'behind' END AS status\nFROM wealth.current_definition d\nLEFT JOIN LATERAL (SELECT week_start, value FROM wealth.metric_value mv\n  WHERE mv.metric_key=d.metric_key ORDER BY week_start DESC LIMIT 1) v ON true;\nCREATE OR REPLACE VIEW wealth.weekly_history AS\nSELECT mv.metric_key, d.name, d.wealth, mv.week_start, mv.value,\n       mv.source, mv.recorded_at\nFROM wealth.metric_value mv\nLEFT JOIN wealth.current_definition d USING (metric_key);\n")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS wealth.weekly_history")
    op.execute("DROP VIEW IF EXISTS wealth.metric_status")
    op.execute("DROP VIEW IF EXISTS wealth.current_definition")
    op.drop_table("metric_value", schema="wealth")
    op.drop_table("metric_definition", schema="wealth")
