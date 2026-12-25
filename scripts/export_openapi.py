"""Export the FastAPI OpenAPI schema to openapi.json (repo root).

The front end generates TypeScript types from it:
    cd web && npm run gen:types
Run this after changing any API model, and commit both files.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app

out = Path(__file__).resolve().parent.parent / "openapi.json"
out.write_text(json.dumps(app.openapi(), indent=2) + "\n")
print(f"wrote {out}")
