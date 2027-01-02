"""Scoped FishPose adapter for the existing owner Web app. No database access."""
from pathlib import Path
import hashlib
import os
import re
import time

import requests
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.id_token import fetch_id_token
from fastapi import HTTPException
from starlette.responses import Response, RedirectResponse, HTMLResponse
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).parent
AUDIENCE = "https://fishpose.internal/review/v1"
COOKIE = "__Host-fp-solo"
REVIEW = "/legacy/fishpose/review"
API = "/api/legacy/fishpose/"
STATIC = "/static/fishpose/"
_cache = (0, "")


def handles(path):
    return path == "/fishpose" or path.startswith((
        "/fishpose/", "/legacy/fishpose", API, STATIC,
        "/practice/legacy/fishpose", "/practice"+API,
    ))


def relay(host, method, path, query="", body=b"", *, ticket="", owner="", headers=None):
    global _cache
    if _cache[0] <= time.monotonic():
        _cache = (time.monotonic()+1500, fetch_id_token(GoogleRequest(), AUDIENCE))
    out = {"Host":host, "X-Forwarded-Proto":"https",
           "Authorization":"Bearer "+_cache[1], "Accept-Encoding":"identity"}
    if ticket:
        out["Cookie"] = "fp_review_session=" + ticket
    if owner:
        out["X-FP-Owner"] = owner
    if method == "POST":
        out["Origin"] = "https://" + host
        for key in ("content-type", "x-csrf-token", "idempotency-key"):
            if key in headers:
                out[key] = headers[key]
    url = os.environ["FISHPOSE_LINK"] + path + ("?"+query if query else "")
    return requests.request(method, url, data=body, headers=out,
                            verify=str(ROOT/"link.pem"), timeout=(8, 40),
                            allow_redirects=False)


def login_page(message=""):
    template = (ROOT/"login.html").read_text()
    head, rest = template.split("<h1>", 1)
    details = rest[rest.index("<details>"):rest.index("<footer>")]
    return HTMLResponse(head.replace("管理员登录","本人姿态快审") + """
<h1>鱼体姿态快审</h1>
<p>核对头、尾与背侧，拖动标记即可修正。合成练习与正式数据独立保存。</p>
<button id="login">使用后台通行密钥登录</button>
<p id="notice" role="status">""" + message + """</p>
<details><summary>使用个人审核口令</summary>
<form method="post" action="/fishpose/login">
<p><input type="password" name="access_key" required autocomplete="current-password" placeholder="原 FishPose 个人口令"></p>
<button>进入快审</button></form></details>""" +
        details + '<footer><a href="/">返回管理后台</a> · 仅限本人</footer></main></html>')


def check(ok, status=403):
    if not ok:
        raise HTTPException(status)


async def dispatch(req, host, active, signout):
    path = req.url.path
    check(req.headers.getlist("host") == [host])
    check(re.fullmatch(r"/[a-zA-Z0-9_./-]*",path) and ".." not in path and "//" not in path,404)
    check(len(req.scope["query_string"]) <= 2048,414)
    check(req.method in ("GET","POST"),405)
    if path == "/fishpose":
        return RedirectResponse("/fishpose/",303)
    if path == "/fishpose/" and req.method == "GET":
        return login_page()
    password = path == "/fishpose/login"
    exchange = path == "/fishpose/open"
    if req.method == "POST":
        check(req.headers.getlist("origin") == ["https://"+host])
        check(req.headers.get("sec-fetch-site","same-origin") == "same-origin")
        check(req.headers.get("content-type","").split(";")[0] ==
              ("application/x-www-form-urlencoded" if password else "application/json"),415)
        check(password or exchange or path.startswith((API,"/practice"+API)))
        limit = 8192 if password or exchange else 262144
        raw = bytearray()
        async for part in req.stream():
            check(len(raw)+len(part)<=limit,413)
            raw.extend(part)
    else:
        check(not (exchange or password),405)
        raw = b""
    ticket = req.cookies.get(COOKIE,"")
    entry = None
    if exchange or (not password and not ticket):
        try:
            entry = await run_in_threadpool(active,req)
        except HTTPException as exc:
            if req.method == "GET" and "/legacy/fishpose" in path and "/api/" not in path:
                return RedirectResponse("/fishpose/",303)
            raise exc
        ticket = entry.get("fishpose","")
    if exchange or password:
        owner = hashlib.sha256(os.environ["OWNER_SUB"].encode()).hexdigest() if exchange else ""
        r = await run_in_threadpool(relay,host,"POST","/login",body=bytes(raw),
                                    owner=owner,headers=req.headers)
        if r.status_code != 303:
            if password and r.status_code in (401,403,429):
                return login_page("口令未通过或尝试过多，请稍后再试。")
            raise HTTPException(r.status_code if r.status_code>=400 else 503)
        token = r.cookies.get("fp_review_session","")
        check(re.fullmatch("[a-zA-Z0-9_-]{43}",token),503)
        if exchange:
            entry["fishpose"] = token
            response = Response(status_code=204)
            response.delete_cookie(COOKIE,secure=True,httponly=True,samesite="strict")
        else:
            response = RedirectResponse(REVIEW,303)
            response.set_cookie(COOKIE,token,max_age=3600,secure=True,httponly=True,samesite="strict")
        return response
    document = path.startswith(("/legacy/fishpose","/practice/legacy/fishpose"))
    if not ticket and document:
        return RedirectResponse("/fishpose/",303)
    check(re.fullmatch("[a-zA-Z0-9_-]{43}",ticket),401)
    check(document or path.startswith((STATIC,API,"/practice"+API)),404)
    if path.startswith(STATIC):
        check(re.fullmatch(r"/static/fishpose/[a-z]+\.(js|css)",path),404)
    r = await run_in_threadpool(relay,host,req.method,path,req.scope["query_string"].decode("ascii"),
                                bytes(raw),ticket=ticket,headers=req.headers)
    if document and r.status_code in (401,303):
        return RedirectResponse("/fishpose/",303)
    check(r.status_code < 300 or r.status_code >= 400,403)
    if path == API+"logout" and req.method == "POST" and r.status_code == 200:
        response = signout(req) if entry else Response(status_code=204)
        response.delete_cookie(COOKIE,secure=True,httponly=True,samesite="strict")
        return response
    data = r.content
    if document and r.status_code == 200:
        data = data.replace(b'<body class="fp-shell">',b'<body data-gateway="web" class="fp-shell">')
    return Response(data,r.status_code,headers={"content-type":r.headers.get("content-type","application/octet-stream")})


async def gateway(req, host, active, signout):
    try:
        res = await dispatch(req,host,active,signout)
    except HTTPException as exc:
        res = Response(status_code=exc.status_code)
    except Exception as exc:
        print("fishpose_link",type(exc).__name__,flush=True)
        res = Response("审核服务暂不可用，请稍后再试。",status_code=503)
    res.headers.update({"Cache-Control":"private, no-store", "Referrer-Policy":"same-origin",
        "Content-Security-Policy":"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'",
        "X-Frame-Options":"DENY","X-Content-Type-Options":"nosniff",
        "Strict-Transport-Security":"max-age=31536000"})
    return res


def probe(host):
    """Best effort only, never make the admin app depend on the private worker."""
    try:
        r = relay(host, "GET", "/health")
        ready = r.status_code == 200 and r.json().get("service") == "fishpose"
        print("fishpose_health", r.status_code, ready, flush=True)
    except Exception as exc:
        print("fishpose_health",type(exc).__name__,flush=True)
