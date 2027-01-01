import pytest
from app.fishpose import storage as s
from app.fishpose.geometry import classify, points, disagreements
from fastapi import HTTPException


def test_isolation(tmp_path, monkeypatch):
    url = "sqlite:///" + str(tmp_path / "fishpose.sqlite3")
    monkeypatch.setenv("FISHPOSE_DB_URL", url)
    monkeypatch.setenv("REGISTRY_DB_URL", url)
    with pytest.raises(ValueError):
        s.migrate()
    assert not list(tmp_path.iterdir())
    monkeypatch.setenv("REGISTRY_DB_URL", "sqlite:///:memory:")
    s.migrate()
    s.migrate()
    with s.database(True) as db:
        db.execute("insert into fp_snapshot(id,mode) values('fixture','fixture')")
    s.maintenance("offline")
    assert not s.target().exists()
    s.maintenance("restore")
    with s.database() as db:
        assert db.execute("select id from fp_snapshot").fetchone()[0] == "fixture"


def test_geometry():
    p = points(
        [
            dict(x=x, y=y, v=2, reviewed=True)
            for x, y in ((0.1, 0.5), (0.9, 0.5), (0.5, 0.2))
        ]
        + [None] * 6
    )
    status, complete, g = classify("submit", "three", p, "", 1000, 300, 800)
    assert not complete and g["turn"] == 0 and status == "direction_reviewed"
    with pytest.raises(HTTPException):
        classify("submit", "six", p, "", 1000, 300, 800)
    with pytest.raises(HTTPException):
        points([dict(x=0, y=0, v=0)] * 9)
    with pytest.raises(HTTPException):
        points([dict(x=0, y=float("nan"), v=1)] * 9)
    t = dict(mode="three", geometry=g, points=p)
    assert not disagreements(t, t, 1000, 300, 800)
    assert disagreements(t, dict(t, points=[p[1], p[0], *p[2:]]), 1000, 300, 800)
