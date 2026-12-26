"""Generate docs/erd.md (Mermaid erDiagram) from SQLAlchemy metadata.

Run after any model change:  python scripts/gen_erd.py
CI regenerates and fails if docs/erd.md differs — that is what keeps
the diagram constantly up-to-date. Also wired as `make erd` /
pre-commit friendly (exit 0, writes file).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.models import Base  # noqa: E402
from app.modules.wealth import models as _wealth  # noqa: E402,F401

# Import future modules' models here so their tables appear too.


def render() -> str:
    lines = ["# Entity-relationship diagram", "",
             "Generated from SQLAlchemy models by `scripts/gen_erd.py` —",
             "do not edit by hand. CI fails if this file is stale.", "",
             "```mermaid", "erDiagram"]
    for table in Base.metadata.sorted_tables:
        name = f"{table.schema}_{table.name}" if table.schema else table.name
        lines.append(f"    {name} {{")
        for col in table.columns:
            typ = col.type.__class__.__name__.lower()
            key = " PK" if col.primary_key else ""
            lines.append(f"        {typ} {col.name}{key}")
        lines.append("    }")
    lines.append("    wealth_metric_definition ||--o{ wealth_metric_event"
                 " : \"metric_key (logical)\"")
    lines.append("    wealth_metric_definition ||--o{ wealth_metric_reading"
                 " : \"metric_key (logical)\"")
    lines.append("    public_app_user ||--o{ wealth_metric_event"
                 " : \"user_id\"")
    lines.append("    public_app_user ||--o{ wealth_metric_reading"
                 " : \"user_id\"")
    lines += ["```", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "docs" / "erd.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(render())
    print(f"wrote {out}")
