"""Write the OpenAPI schema without running a server: `python -m app.openapi_dump > x.json`."""

import json
import sys

from app.main import app

json.dump(app.openapi(), sys.stdout, ensure_ascii=False, indent=1, sort_keys=True)
sys.stdout.write("\n")
