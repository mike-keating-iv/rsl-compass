"""Write the API's OpenAPI schema to backend/openapi.json.

The frontend generates its types from this file. CI fails if it is out of date.
"""

import json
from pathlib import Path

from rsl_compass.api.main import app

OUT = Path(__file__).parents[1] / "openapi.json"


def main() -> None:
    OUT.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
