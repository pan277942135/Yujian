"""Private Cloud Run endpoint. No browser cookies accepted here."""

import os, json, time, hmac, hashlib
from functools import lru_cache
from fastapi import FastAPI, Request, HTTPException
from starlette.concurrency import run_in_threadpool
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.id_token import verify_oauth2_token
from google.cloud import storage
from google.cloud.sql.connector import Connector, IPTypes
from sqlalchemy import create_engine
from webauthn import verify_authentication_response, base64url_to_bytes
from webauthn.helpers import bytes_to_base64url
from core import check, execute, LIMIT

app = FastAPI(docs_url=None, openapi_url=None, redoc_url=None)
RP = "yujian-r32-web-675975160410.asia-east1.run.app"
P = "project-9ed80efd-dc7c-4960-b6b"


@lru_cache
def resources():
    c = Connector(refresh_strategy="LAZY")
    db = create_engine(
        "postgresql+pg8000://",
        pool_size=1,
        max_overflow=0,
        pool_pre_ping=True,
        hide_parameters=True,
        creator=lambda: c.connect(
            P + ":asia-east1:yujian-r3",
            "pg8000",
            user="r33_writer",
            password=os.environ["DB_PASSWORD"],
            db="yujian_r3",
            ip_type=IPTypes.PRIVATE,
        ),
    )
    return db, storage.Client().bucket(P + "-r3-media")


def verify(data, registry):
    key = data["key"]
    check(
        data["epoch"] == registry["epoch"]
        and key in registry["keys"]
        and registry["subject"] == os.environ["SUBJECT"],
        "登录已撤销",
        403,
    )
    if data["action"] in (
        "publish",
        "restore",
        "r35-publish",
        "r35-restore",
        "r35-account",
    ):
        proof = data["proof"]
        challenge = hashlib.sha256(
            bytes.fromhex(proof["nonce"])
            + json.dumps(
                [data["action"], data["body"]], sort_keys=True, separators=(",", ":")
            ).encode()
        ).digest()
        v = verify_authentication_response(
            credential=proof["credential"],
            expected_challenge=challenge,
            expected_rp_id=RP,
            expected_origin="https://" + RP,
            require_user_verification=True,
            credential_public_key=base64url_to_bytes(registry["keys"][key]["pub"]),
            credential_current_sign_count=0,
        )
        check(bytes_to_base64url(v.credential_id) == key, "请使用当前登录密钥", 403)


def process(payload, token, signature):
    try:
        if not hmac.compare_digest(
            signature,
            hmac.digest(os.environ["PROOF"].encode(), payload, "sha256").hex(),
        ):
            raise ValueError()
        claims = verify_oauth2_token(
            token, GoogleRequest(), audience=os.environ["AUDIENCE"]
        )
        if claims[
            "email"
        ] != "yujian-r32-web@" + P + ".iam.gserviceaccount.com" or not claims.get(
            "email_verified"
        ):
            raise ValueError()
        meta, raw = payload.split(b"\n", 1)
        data = json.loads(meta)
        if abs(time.time() - data["time"]) > 90:
            raise ValueError()
        db, bucket = resources()
        reg = bucket.blob("r323-passkey-registry")
        reg.reload(timeout=6)
        if str(reg.generation) != os.environ["REGISTRY_GENERATION"]:
            raise ValueError()
        verify(data, json.loads(reg.metadata["registry"]))
    except Exception as e:
        print("rejected", type(e).__name__)
        raise HTTPException(403, "身份或密钥验证未通过")
    try:
        if data["action"].startswith("r35-"):
            import library35

            return library35.execute(
                "owner:" + os.environ["SUBJECT"], data["action"], data["body"], raw
            )
        return execute(
            db,
            bucket,
            "owner:" + os.environ["SUBJECT"],
            data["action"],
            data["body"],
            raw,
        )
    except HTTPException:
        raise
    except Exception as e:
        print("write failure", type(e).__name__)
        raise HTTPException(503, "操作未确认，请重新查询槽位")


@app.post("/execute")
async def call(req: Request):
    size = int(req.headers.get("content-length", "-1"))
    check(0 < size <= LIMIT + 65536, "长度错误", 413)
    data = bytearray()
    async for chunk in req.stream():
        check(len(data) + len(chunk) <= size, "长度错误", 413)
        data.extend(chunk)
    check(len(data) == size, "长度错误", 400)
    return await run_in_threadpool(
        process,
        bytes(data),
        req.headers.get("x-identity", ""),
        req.headers.get("x-proof", ""),
    )
