"""Raw event/reading layer + in_paper; drop weekly rollups.

Martin's design (2026-12-26): store raw occurrences, derive judgment.
metric_value (weekly rollups) is replaced by metric_event (things that
happen) and metric_reading (measurements), both bigint PK with
idempotent unique (metric_key, timestamp, source). metric_definition
gains in_paper (default true); doctor cadence definitions seed with
in_paper=false — ordinary metrics, target 1 per window, count
aggregation, no cadence kind. Views: current_definition stays;
metric_status/weekly_history drop (derivation lives in app code,
app/modules/wealth/derive.py).

Pre-real-data, but written as a real migration. Existing metric_value
rows (none expected) are not migrated — weekly rollups cannot be
un-rolled into raw occurrences honestly.

Revision ID: 0003
"""
import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

DOCTORS = [
    {"metric_key": "dentist_cleaning", "name": "Dentist cleaning",
     "window_days": 182,
     "formula_text": "1 cleaning per 182 days; app-only (in_paper=false)."},
    {"metric_key": "annual_physical", "name": "Annual physical",
     "window_days": 365,
     "formula_text": "1 physical per 365 days; app-only (in_paper=false)."},
    {"metric_key": "dermatologist", "name": "Dermatologist",
     "window_days": 1095,
     "formula_text": "1 visit per 1095 days; app-only (in_paper=false)."},
    {"metric_key": "eye_exam", "name": "Eye exam",
     "window_days": 365,
     "formula_text": "1 eye exam per 365 days; app-only (in_paper=false)."},
]


def upgrade() -> None:
    op.add_column("metric_definition",
                  sa.Column("in_paper", sa.Boolean, nullable=False,
                            server_default=sa.true()),
                  schema="wealth")
    op.create_check_constraint(
        "metric_definition_aggregation_check", "metric_definition",
        "aggregation IS NULL OR aggregation IN "
        "('count','sum','avg','latest','diff','ratio')", schema="wealth")
    op.create_table(
        "metric_event",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("metric_key", sa.String, nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("magnitude", sa.Numeric, nullable=True),
        sa.Column("source", sa.String, nullable=False,
                  server_default="manual"),
        sa.Column("recorded_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.UniqueConstraint("metric_key", "occurred_at", "source"),
        schema="wealth",
    )
    op.create_index("metric_event_key_time", "metric_event",
                    ["metric_key", "occurred_at"], schema="wealth")
    op.create_table(
        "metric_reading",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("metric_key", sa.String, nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("value", sa.Numeric, nullable=False),
        sa.Column("source", sa.String, nullable=False,
                  server_default="manual"),
        sa.Column("recorded_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.UniqueConstraint("metric_key", "measured_at", "source"),
        schema="wealth",
    )
    op.create_index("metric_reading_key_time", "metric_reading",
                    ["metric_key", "measured_at"], schema="wealth")
    op.execute("DROP VIEW IF EXISTS wealth.weekly_history")
    op.execute("DROP VIEW IF EXISTS wealth.metric_status")
    op.drop_table("metric_value", schema="wealth")
    bind = op.get_bind()
    for row in DOCTORS:
        bind.execute(sa.text(
            "INSERT INTO wealth.metric_definition (metric_key,version,name,"
            "wealth,kind,unit,target_value,comparison,window_days,"
            "aggregation,formula_text,in_paper,valid_from) "
            "SELECT :metric_key,1,:name,'physical','metric','visits',1,"
            "'gte',:window_days,'count',:formula_text,false,"
            "DATE '2026-12-26' WHERE NOT EXISTS (SELECT 1 FROM "
            "wealth.metric_definition WHERE metric_key=:metric_key "
            "AND is_current)"), row)


def downgrade() -> None:
    op.execute(
        "DELETE FROM wealth.metric_definition WHERE metric_key IN "
        "('dentist_cleaning','annual_physical','dermatologist','eye_exam')")
    op.create_table(
        "metric_value",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("metric_key", sa.String, nullable=False),
        sa.Column("week_start", sa.Date, nullable=False),
        sa.Column("value", sa.Numeric, nullable=False),
        sa.Column("source", sa.String, nullable=False,
                  server_default="manual"),
        sa.Column("recorded_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now()),
        sa.UniqueConstraint("metric_key", "week_start"),
        schema="wealth",
    )
    op.create_index("metric_value_key_week", "metric_value",
                    ["metric_key", "week_start"], schema="wealth")
    op.execute("""
CREATE OR REPLACE VIEW wealth.metric_status AS
SELECT d.metric_key, d.name, d.wealth, d.kind, d.unit, d.target_value,
       d.comparison, d.window_days, d.aggregation, d.formula_text,
       d.version AS definition_version,
       v.week_start AS latest_week, v.value AS latest_value,
       CASE WHEN d.kind='goal' OR d.target_value IS NULL OR v.value IS NULL
              THEN NULL
            WHEN d.comparison='gte' AND v.value>=d.target_value
              THEN 'on_track'
            WHEN d.comparison='lte' AND v.value<=d.target_value
              THEN 'on_track'
            WHEN d.comparison='eq' AND v.value=d.target_value THEN 'on_track'
            ELSE 'behind' END AS status
FROM wealth.current_definition d
LEFT JOIN LATERAL (SELECT week_start, value FROM wealth.metric_value mv
  WHERE mv.metric_key=d.metric_key ORDER BY week_start DESC LIMIT 1)
  v ON true;
CREATE OR REPLACE VIEW wealth.weekly_history AS
SELECT mv.metric_key, d.name, d.wealth, mv.week_start, mv.value,
       mv.source, mv.recorded_at
FROM wealth.metric_value mv
LEFT JOIN wealth.current_definition d USING (metric_key);
""")
    op.drop_table("metric_reading", schema="wealth")
    op.drop_table("metric_event", schema="wealth")
    op.drop_constraint("metric_definition_aggregation_check",
                       "metric_definition", schema="wealth")
    op.drop_column("metric_definition", "in_paper", schema="wealth")
