"""Relay only native HTTP requests to the existing R31 service. Never forward browser session state."""
import asyncio
import re
import threading
import time
import requests
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.id_token import fetch_id_token
from starlette.responses import Response
from starlette.concurrency import run_in_threadpool

URL = "https://yujian-r31-mobile-g5jwioga4q-de.a.run.app"
_lock = threading.Lock()
_identity = None


def identity():
    global _identity
    with _lock:
        if not _identity or _identity[0] < time.monotonic():
            _identity = time.monotonic() + 1500, fetch_id_token(GoogleRequest(), URL)
        return _identity[1]


def relay(method, target, headers, body):
    headers["Authorization"] = "Bearer " + identity()
    with requests.Session() as session:
        session.trust_env = False
        with session.request(method, URL + target, headers=headers, data=body,
                             stream=True, timeout=(5, 65), allow_redirects=False) as r:
            if 300 <= r.status_code < 400:
                return Response(status_code=502)
            data = r.raw.read((32 << 20) + 1, decode_content=False)
            if len(data) > (32 << 20) or r.headers.get('content-encoding','identity') != 'identity':
                return Response(status_code=502)
            allowed = {k: v for k, v in r.headers.items() if k.lower() in ('content-type','retry-after')}
            return Response(data, status_code=r.status_code, headers=allowed)


async def forward(req):
    path = req.scope['raw_path'].decode('ascii')
    query = req.scope['query_string'].decode('ascii')
    if (req.method not in ('GET','POST','PATCH','PUT','DELETE') or len(path)>512
            or not re.fullmatch(r'/health|/api/v1/[A-Za-z0-9_./-]+',path)
            or '..' in path or '//' in path or '/./' in path or len(query)>128
            or (query and (path!='/api/v1/catches' or not re.fullmatch(r'[a-z0-9=&]+',query)))):
        return Response(status_code=404)
    if any(k in req.headers for k in ('origin','x-serverless-authorization','x-yujian-ingest-key','x-r37-app')):
        return Response(status_code=403)
    headers = {'Accept-Encoding':'identity'}
    for key in ('content-type','authorization','x-yujian-request'):
        if len(req.headers.getlist(key))>1:
            return Response(status_code=400)
        if key in req.headers:
            headers['X-R37-App' if key=='authorization' else key] = req.headers[key]
    length = int(req.headers.get('content-length','0'))
    limit = (26 << 20) if path in ('/api/v1/me/avatar','/api/v1/catches/upload-image') else 65536
    if not 0 <= length <= limit:
        return Response(status_code=413)
    body=bytearray()
    async with asyncio.timeout(30):
        async for chunk in req.stream():
            if len(body)+len(chunk)>length:
                return Response(status_code=400)
            body.extend(chunk)
    if len(body)!=length:
        return Response(status_code=400)
    return await run_in_threadpool(relay,req.method,path+('?' + query if query else ''),headers,bytes(body))
