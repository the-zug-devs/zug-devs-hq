# Entity-relationship diagram

Generated from SQLAlchemy models by `scripts/gen_erd.py` —
do not edit by hand. CI fails if this file is stale.

```mermaid
erDiagram
    wealth_metric_definition {
        integer id PK
        string metric_key
        integer version
        string name
        string wealth
        string kind
        string unit
        numeric target_value
        string comparison
        integer window_days
        string aggregation
        text formula_text
        date valid_from
        date valid_to
        boolean is_current
        datetime created_at
    }
    wealth_metric_value {
        integer id PK
        string metric_key
        date week_start
        numeric value
        string source
        datetime recorded_at
    }
    wealth_metric_definition ||--o{ wealth_metric_value : "metric_key (logical)"
```
