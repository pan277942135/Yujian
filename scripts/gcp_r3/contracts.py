"""Produce interface evidence from the actual mobile app, never from the aggregate console."""

import csv
import json
import sys
from pathlib import Path

from app.mobile import app

root = Path("docs/backend/gcp-r3")
sys.path.insert(0, str(root))
from routes import missing

out = root / "delivery"
out.mkdir(exist_ok=True)
doc = app.openapi()
assert not missing(doc)
(out / "openapi.json").write_text(
    json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
)


def schema(s):
    if "$ref" in s:
        return schema(doc["components"]["schemas"][s["$ref"].split("/")[-1]])
    if "anyOf" in s:
        return "|".join(schema(x) for x in s["anyOf"])
    if s.get("type") == "array":
        return "[" + schema(s["items"]) + "]"
    if "properties" in s:
        return (
            "{"
            + ", ".join(
                k + ("" if k in s.get("required", []) else "?") + " " + schema(v)
                for k, v in s["properties"].items()
            )
            + "}"
        )
    return s.get("format", s.get("type", "any"))


def parsers(path, method):
    android = ios = "—"
    if (
        "/auth/" in path
        or "/me" in path
        and "/catches" not in path
        and "/fish" not in path
    ):
        android = "AuthRepository → profileFrom / privacyFrom / unwrapEnvelope"
        if path.endswith(("login", "register")):
            ios = "YujianAccountAPI → YujianLoginResponse / YujianRegisterResponse"
        if path.endswith("avatar/media"):
            android = "avatar_url（需验证图片请求鉴权）"
    elif "/catches" in path and method != "delete":
        android = (
            "CatchRepository → parseCatch / GuestCatchRepository"
            if "/uploads/" not in path
            else "仅兼容"
        )
        if path.endswith("capabilities"):
            android = "requireMetadataMigrationSupport"
        if path.endswith("statistics"):
            android = "CatchRepository.statistics"
        if "bside" in path:
            android = "parseBsideGeneration / result_uri"
        if path.endswith(("upload-image", "{client_record_id}", "{catch_id}")) or (
            path.endswith("catches") and method == "post"
        ):
            ios = "YujianAccountAPI.syncCatch → CatchUploadResponse / RemoteCatchRecord"
    elif "/fish/" in path:
        if path.endswith(("species", "detail")):
            android = "FishKnowledgeRepository → parseSpeciesJson / parseDetailJson"
            ios = "FishKnowledgeClient → RemoteFishSpecies / RemoteFishSpeciesDetail"
        elif "media" in path:
            android = ios = "相对资源 URL"
    elif path.endswith(("ingest", "inference/upload")):
        android = "FeedbackRepository → HTTP 2xx"
    return android, ios


with (out / "clients.csv").open("w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        [
            "方法",
            "路径",
            "鉴权",
            "请求媒体",
            "参数与请求（?可省，null可空）",
            "成功响应",
            "错误按场景",
            "Android",
            "iOS",
        ]
    )
    for path, operations in doc["paths"].items():
        for method, op in operations.items():
            media, body = next(
                iter(op.get("requestBody", {}).get("content", {}).items()), ("", {})
            )
            params = [
                p["name"] + " " + schema(p["schema"]) for p in op.get("parameters", [])
            ]
            if body:
                params.append(schema(body["schema"]))
            auth = (
                "X-YuJian-Ingest-Key"
                if "APIKeyHeader" in str(op.get("security"))
                else "Bearer"
                if op.get("security")
                else "开放读取或注册登录"
            )
            response = next(
                (
                    k
                    + " "
                    + schema(
                        v.get("content", {})
                        .get("application/json", {})
                        .get("schema", {})
                    )
                    for k, v in op["responses"].items()
                    if k.startswith("2")
                ),
                "",
            )
            if "/media" in path or "knowledge-media" in path or "bside-media" in path:
                response = "200 image/* (private, no-store)"
            errors = ["503"]
            if method != "get":
                errors += ["422", "429"]
            if auth == "Bearer" or path.endswith("login"):
                errors += ["401"]
            if auth.startswith("X-") or "password" in path:
                errors += ["403"]
            if "{" in path or "media" in path:
                errors += ["404"]
            if (
                path.endswith(("catches", "avatar", "profile", "register", "password"))
                and method != "get"
            ):
                errors += ["409"]
            if media:
                errors += ["400"]
            if "multipart" in media:
                errors += ["413"]
            if "by-client" in path:
                errors += ["410"]
            w.writerow(
                [
                    method.upper(),
                    path,
                    auth,
                    media,
                    ", ".join(params),
                    response,
                    ",".join(errors),
                    *parsers(path, method),
                ]
            )
