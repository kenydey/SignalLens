"""契约快照：OpenAPI 导出与 contracts/openapi.json 一致（CI 阻塞门禁）。"""
import json
from pathlib import Path

from signallens.main import create_app

CONTRACT = Path(__file__).resolve().parents[3] / "contracts" / "openapi.json"


def test_openapi_snapshot_matches():
    spec = create_app().openapi()
    expected = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert json.dumps(spec, indent=2, sort_keys=True) == json.dumps(expected, indent=2, sort_keys=True)


def test_openapi_contains_health_paths():
    spec = create_app().openapi()
    assert "/healthz" in spec["paths"]
    assert "/readyz" in spec["paths"]