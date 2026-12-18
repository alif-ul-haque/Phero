"""Export Phero OpenAPI v1 JSON offline (`python -m phero.presentation.export_openapi`)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from phero.config import Settings
from phero.presentation.main import create_app


def build_openapi_schema() -> dict[str, Any]:
    """Generate the full OpenAPI 3.1 schema dictionary using test settings (no DB needed)."""
    app = create_app(settings=Settings(app_env="test"))
    return app.openapi()


def build_openapi_json() -> str:
    """Return deterministically formatted OpenAPI JSON text."""
    return json.dumps(build_openapi_schema(), indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    rendered = build_openapi_json()
    if args:
        out_path = Path(args[0])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
