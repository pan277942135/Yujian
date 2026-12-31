import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "r33_reconcile",
    Path(__file__).resolve().parents[1] / "scripts/gcp_r33/reconcile.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_readable_blob_is_not_http_success():
    rows = [
        dict(
            role=role,
            state="unknown",
            species_id="demo",
            version="1",
            generation=1,
            decoded=True,
            sha256="a" * 64,
            http=404,
        )
        for role in "COVER_HERO HERO IDENTIFICATION ECO GEAR SKILL".split()
    ]
    result = module.reconcile(
        dict(rows=rows), dict(rows=[dict(rows[0], generation=2)] + rows[1:])
    )
    assert result["after"] == {"ok": 6}
    assert result["media"] == {"unknown": 6}
    assert result["media_404"] == 6
    assert result["binding_changes"] == [("demo", "COVER_HERO")]
    assert rows[0]["state"] == "unknown"
