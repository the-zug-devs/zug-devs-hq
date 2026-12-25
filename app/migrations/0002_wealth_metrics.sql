-- Wealth metrics: EAV values + SCD2 definitions. See docs/wealth-schema.md.
CREATE SCHEMA IF NOT EXISTS wealth;

CREATE TABLE IF NOT EXISTS wealth.metric_definition (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    metric_key    text NOT NULL CHECK (metric_key ~ '^[a-z][a-z0-9_]*$'),
    version       integer NOT NULL CHECK (version >= 1),
    name          text NOT NULL,
    wealth        text NOT NULL,  -- physical|mental|social|financial|time
    kind          text NOT NULL CHECK (kind IN ('goal','metric')),
    unit          text NOT NULL,
    target_value  numeric,        -- NULL = target unset / not yet tracking
    comparison    text CHECK (comparison IN ('gte','lte','eq')),
    window_days   integer CHECK (window_days > 0),
    aggregation   text CHECK (aggregation IN ('sum','avg','latest','diff','ratio')),
    formula_text  text NOT NULL,  -- descriptive definition of record
    valid_from    date NOT NULL,
    valid_to      date,           -- NULL while current; exclusive end
    is_current    boolean NOT NULL DEFAULT true,
    created_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (metric_key, version),
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (is_current = (valid_to IS NULL))
);
-- Exactly one current version per metric.
CREATE UNIQUE INDEX IF NOT EXISTS metric_definition_one_current
    ON wealth.metric_definition (metric_key) WHERE is_current;

CREATE TABLE IF NOT EXISTS wealth.metric_value (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    metric_key  text NOT NULL,
    week_start  date NOT NULL,  -- Sunday starting the Sun-Sat week
    value       numeric NOT NULL,
    source      text NOT NULL DEFAULT 'manual',
    recorded_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (metric_key, week_start)
);
CREATE INDEX IF NOT EXISTS metric_value_key_week
    ON wealth.metric_value (metric_key, week_start DESC);

CREATE OR REPLACE VIEW wealth.current_definition AS
SELECT * FROM wealth.metric_definition WHERE is_current;

-- Latest raw value per metric + derived binary status (metrics only).
-- NOTE: status compares the latest weekly raw value to target; windowed
-- derivation (trailing sums/averages) is done by the reader using
-- window_days/aggregation until a judged-value view is added.
CREATE OR REPLACE VIEW wealth.metric_status AS
SELECT d.metric_key, d.name, d.wealth, d.kind, d.unit, d.target_value,
       d.comparison, d.window_days, d.aggregation, d.formula_text,
       d.version AS definition_version,
       v.week_start AS latest_week, v.value AS latest_value,
       CASE
         WHEN d.kind = 'goal' OR d.target_value IS NULL OR v.value IS NULL
           THEN NULL
         WHEN d.comparison = 'gte' AND v.value >= d.target_value THEN 'on_track'
         WHEN d.comparison = 'lte' AND v.value <= d.target_value THEN 'on_track'
         WHEN d.comparison = 'eq'  AND v.value =  d.target_value THEN 'on_track'
         ELSE 'behind'
       END AS status
FROM wealth.current_definition d
LEFT JOIN LATERAL (
    SELECT week_start, value FROM wealth.metric_value mv
    WHERE mv.metric_key = d.metric_key
    ORDER BY week_start DESC LIMIT 1
) v ON true;

CREATE OR REPLACE VIEW wealth.weekly_history AS
SELECT mv.metric_key, d.name, d.wealth, mv.week_start, mv.value,
       mv.source, mv.recorded_at
FROM wealth.metric_value mv
LEFT JOIN wealth.current_definition d USING (metric_key);
