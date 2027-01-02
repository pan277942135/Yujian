"""Browser entry point. Never allow the CLI-token identity path on this listener."""
import hashlib, json, os, re, secrets, time
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool
from webauthn import (generate_authentication_options, generate_registration_options,
    verify_authentication_response, verify_registration_response, options_to_json,base64url_to_bytes)
from webauthn.helpers import bytes_to_base64url
from webauthn.helpers.structs import AuthenticatorSelectionCriteria,ResidentKeyRequirement,UserVerificationRequirement
import reader

RP="yujian-r32-web-675975160410.asia-east1.run.app"
ORIGIN="https://"+RP
OWNER="r323-owner-approval"
REGISTRY="r323-passkey-registry"
ROOT=Path(__file__).parent
SESSION="__Host-r323"
PAIR="__Host-r323-pair"
FLOW="__Host-r323-flow"
COOKIE=dict(secure=True,httponly=True,samesite="strict",path="/")
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None,redirect_slashes=False)
WRITES=bool(os.getenv('WRITER') and os.getenv('PROOF'))
if os.getenv("K_SERVICE"):
    from target import validate
    validate("admin", os.environ)
if WRITES:
    from web import bridge
if os.getenv("FISHPOSE_LINK"):
    from web import fishpose
    if os.environ.get("K_REVISION", "").startswith("yujian-r32-web-fp-"):
        import threading
        threading.Thread(target=fishpose.probe,args=(RP,),daemon=True).start()
sessions={}
flows={}
rates={}
now=time.time
hash_text=lambda s:hashlib.sha256(s.encode()).hexdigest()

def require(condition,status=403):
    if not condition:raise HTTPException(status)

def load(name):
    obj=reader.bucket().blob(name)
    obj.reload(timeout=4,retry=None)
    require(str(obj.generation)==os.environ["GEN_"+name.replace("-","_")])
    return obj

def registry():
    obj=load(REGISTRY)
    data=json.loads(obj.metadata["registry"])
    require(data['subject']==hash_text(os.environ['OWNER_SUB']))
    return obj,data

def save(obj,data):
    raw=json.dumps(data,separators=(',',':'))
    require(len(raw)<7200,409)
    obj.metadata={'registry':raw}
    obj.patch(if_generation_match=obj.generation,if_metageneration_match=obj.metageneration,retry=None,timeout=5)

def pairing(req,data):
    cookie=req.cookies.get(PAIR,"")
    require(re.fullmatch(r"(?:add|reset)\.[0-9]{10}\.[A-Za-z0-9_-]{43}",cookie))
    action,expires,nonce=cookie.split(".")
    require(action in ("add","reset") and now()<int(expires)<=now()+901 and len(nonce)==43)
    obj=load(OWNER)
    code=action+"-"+hash_text(cookie)[:32]
    require(obj.metageneration>data["used"] and secrets.compare_digest(obj.metadata.get("approve",""),code))
    require(0<=now()-obj.updated.timestamp()<905)
    return action,obj.metageneration,code

def active(req,touch=True):
    sid=hash_text(req.cookies.get(SESSION,""))
    entry=sessions.get(sid)
    require(entry and entry['end']>now() and entry['idle']>now(),401)
    _,data=registry()
    require(data['epoch']==entry['epoch'] and entry['key'] in data['keys'] and sessions.get(sid) is entry,401)
    if touch:entry["idle"]=now()+900
    return entry

def clean():
    t=now()
    for store in (sessions,flows):
        for k,v in list(store.items()):
            if min(v['end'],v.get('idle',v['end']))<=t:store.pop(k,None)

reader.identity=lambda req:getattr(req.state,'r323',False) is True

@app.middleware("http")
async def gate(req:Request,call_next):
    try:
        clean()
        path=req.url.path
        require(req.headers.get('host')==RP)
        if os.getenv("FISHPOSE_LINK") and fishpose.handles(path):
            return await fishpose.gateway(req, RP, active, signout)
        if os.getenv('R37_MOBILE') == '1' and (path == '/health' or path.startswith('/api/v1/')):
            from web import mobile
            response = await mobile.forward(req)
            response.headers.update({'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'"})
            return response
        write=WRITES and (path.startswith('/admin/write/') or path=='/auth/write-options')
        if write:require(req.method=='POST',405)
        if req.method=="POST":
            require(req.headers.get('origin')==ORIGIN and req.headers.get('x-r323')=='1')
            require(req.headers.get('sec-fetch-site','same-origin')=='same-origin')
            if write:await bridge.accept(req,active)
            else:
                require(req.headers.get('content-type')=='application/json')
                require(0<=int(req.headers.get('content-length','-1'))<=32768,413)
        else:require(req.method=='GET',405)
        require(len(req.scope['query_string'])<=2048,414)
        if path.startswith('/auth/'):
            minute=int(now()//60)
            if minute not in rates:rates.clear()
            rates[minute]=rates.get(minute,0)+1
            require(rates[minute]<=150,429)
        if path.startswith('/admin') and not write:
            require(req.method=='GET')
            if path=='/admin/':
                try:await run_in_threadpool(active,req)
                except HTTPException:return RedirectResponse('/',303,headers={"Cache-Control":"no-store"})
            else:await run_in_threadpool(active,req)
            req.state.r323=True
        response=await call_next(req)
    except HTTPException as exc:response=Response(status_code=exc.status_code)
    except Exception as exc:
        print("gate",type(exc).__name__)
        response=Response(status_code=503)
    response.headers.update({"Cache-Control":"private, no-store","Referrer-Policy":"no-referrer",
        "Content-Security-Policy":"default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'",
        "X-Frame-Options":"DENY","X-Content-Type-Options":"nosniff","Permissions-Policy":"publickey-credentials-get=(self), publickey-credentials-create=(self)",
        "Strict-Transport-Security":"max-age=31536000"})
    return response

@app.get("/")
def login():
    return FileResponse(ROOT/'login.html')

@app.get("/public/{name}")
def files(name:str):
    require(name in ('login.js','login.css','session.js'),404)
    return FileResponse(ROOT/name)

@app.get('/admin/')
def dashboard():
    html=(reader.base/'index.html').read_text().replace('<html ', '<html data-preflight="1" ')
    if WRITES:html=html.replace('<html ','<html data-writes="1" ').replace('GCP · 只读','GCP · 鱼鉴编辑')
    if os.getenv("FISHPOSE_LINK"):
        html=html.replace('<span id="account">','<a href="/fishpose/">鱼体姿态快审</a><span id="account">')
    return HTMLResponse(html.replace('<script defer src="ui.js">','<script defer src="/public/session.js"></script><script defer src="ui.js">'))

@app.post("/auth/pair")
def pair(body:dict):
    action=body.get("action")
    require(action in ("add","reset"))
    cookie=f"{action}.{int(now())+900}.{secrets.token_urlsafe(32)}"
    res=JSONResponse({"code":action+"-"+hash_text(cookie)[:32]})
    res.set_cookie(PAIR,cookie,max_age=900,**COOKIE)
    return res

@app.post("/auth/options")
def options(req:Request,body:dict):
    register=body.get("register") is True
    flow=secrets.token_urlsafe(32)
    challenge=secrets.token_bytes(32)
    uv=UserVerificationRequirement.REQUIRED
    if register:
        _,data=registry()
        approval=pairing(req,data)
        require(approval[0]=='reset' or len(data['keys'])<6,409)
        opts=generate_registration_options(rp_id=RP,rp_name="渔见管理后台",user_name="渔见管理员",
            user_id=secrets.token_bytes(32),challenge=challenge,authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,user_verification=uv))
    else:
        approval=None
        opts=generate_authentication_options(rp_id=RP,challenge=challenge,user_verification=uv)
    require(len(flows)<256,429)
    flows[hash_text(flow)]=dict(end=now()+120,challenge=challenge,approval=approval)
    res=Response(options_to_json(opts),media_type='application/json')
    res.set_cookie(FLOW,flow,max_age=120,**COOKIE)
    return res

@app.post("/auth/finish")
def finish(req:Request,body:dict):
    flow=flows.pop(hash_text(req.cookies.get(FLOW,'')),None)
    require(flow and flow['end']>now())
    try:
        args=dict(credential=body,expected_challenge=flow['challenge'],expected_rp_id=RP,expected_origin=ORIGIN,require_user_verification=True)
        obj,data=registry()
        if flow['approval']:
            action,version,code=pairing(req,data)
            require((action,version,code)==flow['approval'])
            verified=verify_registration_response(**args)
            kid=bytes_to_base64url(verified.credential_id)
            require(kid not in data['keys'])
            if action=='reset':
                data['keys']={}
                data['epoch']+=1
            require(len(data['keys'])<6,409)
            data['keys'][kid]=dict(pub=bytes_to_base64url(verified.credential_public_key),created=int(now()))
            data['used']=version
            save(obj,data)
            print("owner_enrolled",action,version)
            res=JSONResponse({"registered":True})
            res.delete_cookie(PAIR,**COOKIE)
        else:
            kid=body['id']
            item=data['keys'][kid]
            verified=verify_authentication_response(**args,credential_public_key=base64url_to_bytes(item['pub']),credential_current_sign_count=0)
            require(bytes_to_base64url(verified.credential_id)==kid)
            sid=secrets.token_urlsafe(32)
            sessions.pop(hash_text(req.cookies.get(SESSION,'')),None)
            require(len(sessions)<32,429)
            sessions[hash_text(sid)]=dict(key=kid,end=now()+28800,idle=now()+900,epoch=data['epoch'])
            res=JSONResponse({"registered":False})
            res.set_cookie(SESSION,sid,max_age=28800,**COOKIE)
        res.delete_cookie(FLOW,**COOKIE)
        return res
    except HTTPException:raise
    except Exception as exc:
        print('auth_rejected',type(exc).__name__)
        raise HTTPException(403)

@app.get('/auth/session')
def session(req:Request):
    entry=active(req,False)
    _,data=registry()
    return dict(remaining=int(min(entry['idle'],entry['end'])-now()),devices=[
        dict(key=hash_text(k)[:20],created=v['created'],current=k==entry['key']) for k,v in data['keys'].items()])

@app.post('/auth/revoke')
def revoke(req:Request,body:dict):
    entry=active(req)
    obj,data=registry()
    require(data['epoch']==entry['epoch'])
    target=body.get('key')
    if target!='all':
        match=next((k for k in data['keys'] if hash_text(k)[:20]==target),None)
        require(match and match!=entry['key'],409)
        del data['keys'][match]
    data['epoch']+=1
    save(obj,data)
    sessions.clear()
    return signout(req)

@app.post('/auth/logout')
def signout(req:Request):
    sessions.pop(hash_text(req.cookies.get(SESSION,'')),None)
    flows.pop(hash_text(req.cookies.get(FLOW,'')),None)
    res=Response(status_code=204,headers={'Clear-Site-Data':'"cache", "cookies", "storage"'})
    for name in (SESSION,FLOW,PAIR):res.delete_cookie(name,**COOKIE)
    return res



@app.get('/admin/api/v1/slots')
def slot_inventory(species: str = ""):
    """Authenticated Web only. Do not infer object existence from historical status."""
    from concurrent.futures import ThreadPoolExecutor
    from functools import lru_cache

    require(not species or re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", species), 400)
    rows = reader.query(reader.effective + """
        select s.id,s.name_cn,t.role,l.ref,l.obj,
        exists(select 1 from fish_knowledge_asset_versions v
          where v.species_id=s.id and v.image_url=l.obj and v.status<>'ACTIVE'
          and coalesce(nullif(v.asset_role,''),v.asset_type)=t.role) claimed,
        exists(select 1 from candidates x where x.species_id=s.id and x.role=t.role) ambiguous
        from fish_species s join species_catalog c on c.species_key=s.id
        cross join (values ('COVER_HERO'),('HERO'),('IDENTIFICATION'),('ECO'),('GEAR'),('SKILL')) t(role)
        left join live l on l.species_id=s.id and l.role=t.role
        where s.status='ACTIVE' and (:species='' or s.id=:species)
        order by s.id,t.role""", species=species)

    @lru_cache(None)
    def check(key):
        try:
            blob = reader.bucket().blob(key)
            blob.reload(timeout=4, retry=None)
            return '存在', str(blob.generation)
        except reader.NotFound:
            return '当前缺失', None
        except reader.Forbidden:
            return '无权限', None
        except Exception:
            return '未知', None

    def describe(row):
        obj = row.pop('obj')
        ref = row['ref']
        if not ref:
            return dict(row, state='绑定冲突' if row.pop('ambiguous') else '未绑定')
        row.pop('ambiguous')
        key = obj if ref.isdigit() else reader.legacy_key(obj, row['id'])
        if not reader.valid('asset', key, ''):
            return dict(row, state='未知')
        state, generation = check(key)
        if state == '存在' and not ref.isdigit() and row['claimed'] and re.search(r'/v[0-9]+\.webp$', obj):
            state = '旧链接冲突'
        return dict(row, state=state, generation=generation, reference=reader.fingerprint(key)[:12])

    with ThreadPoolExecutor(4) as pool:
        items = list(pool.map(describe, rows))
    prior = {k[:12] for k in reader.history()}
    for item in items:
        item['historical'] = item.get('reference') in prior
    current = {item.get("reference") for item in items}
    historical = [key[:12] for key in reader.history() if key[:12] not in current] if not species else []
    return dict(items=items, historical=historical)

if WRITES:bridge.install(app,active,SESSION)
app.mount('/',reader.app)
