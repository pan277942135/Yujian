import ast
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_reader_routes_are_isolated():
    tree = ast.parse((ROOT / "app/admin_r32/reader.py").read_text())
    paths = set()
    for fn in tree.body:
        if isinstance(fn, ast.FunctionDef):
            for d in fn.decorator_list:
                if (
                    isinstance(d, ast.Call)
                    and isinstance(d.func, ast.Attribute)
                    and d.func.attr in ("get", "post")
                ):
                    arg = d.args[0]
                    path = (
                        arg.value
                        if isinstance(arg, ast.Constant)
                        else "/admin/api/v1" + arg.right.value
                    )
                    paths.add((d.func.attr.upper(), path))
    with (ROOT / "docs/backend/gcp-r32/routes.csv").open() as f:
        assert paths == {
            (r["method"], r["path"]) for r in csv.DictReader(f) if r["phase"] == "1"
        } | {("GET", "/admin/{file}")}


def test_grant_allowlist():
    tree = ast.parse((ROOT / "scripts/gcp_r32/grants.py").read_text())
    fields = ast.literal_eval(
        next(n.value for n in tree.body if isinstance(n, ast.Assign))
    )
    assert set(fields["users"].split(",")) == {
        "id",
        "nickname",
        "disabled",
        "created_at",
        "avatar_object_name",
    }
    assert not {"story", "location", "client_record_id"}.intersection(
        fields["fish_catches"].split(",")
    )
