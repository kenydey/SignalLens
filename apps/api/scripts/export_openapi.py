"""导出 OpenAPI 快照到 contracts/openapi.json（契约 SSOT）。"""
import json
import sys
from pathlib import Path

from signallens.main import create_app

OUT = Path(__file__).resolve().parents[3] / "contracts" / "openapi.json"


def main() -> int:
    spec = create_app().openapi()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
