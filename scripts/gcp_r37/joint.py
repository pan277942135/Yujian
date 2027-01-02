"""Bounded synthetic exercise using the local allowlist and IAM-protected mobile upstream."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import sys
from PIL import Image
from starlette.testclient import TestClient
from scripts.gcp_r31.gateway import Gateway
from scripts.gcp_r31.private_probe import LocalCaller

sys.path.insert(0, 'docs/backend/gcp-r37')
from probe import select, rows

out = Path(os.environ["E"])
os.umask(0o077)
api = '/api/v1'
if not __debug__:
    raise RuntimeError('assertions required')


def call(method, path, token=None, status=200, **kwargs):
    headers = {'Authorization': 'Bearer '+token} if token else {}
    r = client.request(method, api+path, headers=headers, **kwargs)
    print(method, path.split('/')[1], r.status_code, r.headers.get('x-request-id','-'), flush=True)
    if r.status_code != status:
        raise RuntimeError('unexpected HTTP status')
    if status >= 400:
        return
    if r.headers.get('content-type','').startswith('application/json'):
        return r.json()
    image = Image.open(io.BytesIO(r.content))
    image.load()
    return hashlib.sha256(r.content).hexdigest()


def account(suffix):
    file = out / ('private-'+suffix+'.json')
    if not file.exists():
        data = dict(username='r31_'+secrets.token_hex(8),password=secrets.token_urlsafe(24))
        with file.open('x') as f:
            json.dump(data,f)
        identity = call('POST','/auth/register',json=dict(data,nickname='联调'),status=201)
        assert set(identity)=={'user_id','username'} and identity['username']==data['username']
        data['id']=identity['user_id']
        file.write_text(json.dumps(data))
    data=json.loads(file.read_text())
    def login():
        token=call('POST','/auth/login',json={k:data[k] for k in ('username','password')})['access_token']
        me=call('GET','/me',token)
        assert me['id']==data['id']
        return token,me
    return login


def negative(token):
    data=json.loads((out/'private-a.json').read_text())
    me=call('GET','/me',token)
    assert me['id']==data['id']
    payload=dict(username=data['username'],password=data['password'],nickname='联调')
    call('POST','/auth/register',json=payload,status=409)
    call('POST','/auth/register',json=dict(payload,username='?'),status=422)
    call('POST','/auth/login',json=dict(username=data['username'],password=secrets.token_urlsafe(16)),status=401)
    assert call('GET','/me',token)['id']==data['id']
    print('PRIVATE_NEGATIVE_PASS')


def business():
    login=account('a')
    token,me=login()
    negative(token)
    other,_=account('b')()
    caps=call('GET','/catches/capabilities',token)
    assert caps['metadata_version']>=1 and caps['idempotency_keys'] and caps['lookup_by_client_record_id']
    if me['nickname']!='联调复验':
        payload=dict(nickname='联调复验',profile_version=me['profile_version'])
        call('PATCH','/me/profile',token,json=payload)
        call('PATCH','/me/profile',token,json=payload,status=409)
    avatars=[]
    for color in ('teal','orange'):
        buf=io.BytesIO()
        Image.new('RGB',(64,48),color).save(buf,'JPEG')
        photo=('test.jpg',buf.getvalue(),'image/jpeg')
        call('POST','/me/avatar',token,files={'file':photo})
        assert call('GET','/me',token)['nickname']=='联调复验'
        avatars.append(call('GET','/me/avatar/media',token))
    assert avatars[0]!=avatars[1]
    call('GET','/me/avatar/media',other,status=404)
    for key,minute in [('one','15:59'),('two','16:00')]:
        path='/catches/by-client-record/'+key
        lookup=client.get(api+path,headers={'Authorization':'Bearer '+token})
        if lookup.status_code==404:
            uploaded=call('POST','/catches/upload-image',token,files={'image':photo})
            body=dict(image_upload_id=uploaded['image_upload_id'],client_record_id=key,
                      captured_at='2026-01-01T'+minute+':00Z',location='上海',story='验收',
                      species_id='sharpbelly',species_name='白条',model_version='synthetic-contract',
                      confidence=0,length_cm=15,weight_kg=0.1)
            first=call('POST','/catches',token,json=body)
            assert first['catch_id']==call('POST','/catches',token,json=body)['catch_id']
            call('POST','/catches',token,json=dict(body,story='冲突'),status=409)
        else:
            assert lookup.status_code==200
    fresh,_=login()
    assert call('GET','/me/avatar/media',fresh)==avatars[-1]
    assert call('GET','/catches/statistics',fresh)['record_days']==2
    records=call('GET','/catches?limit=100&offset=0',fresh)
    assert len(records)==2 and {r['client_record_id'] for r in records}=={'one','two'}
    for row in records:
        path='/catches/'+row['id']+'/media'
        assert call('GET',path,fresh)==hashlib.sha256(photo[1]).hexdigest()
        call('GET',path,other,status=404)
    print('PRIVATE_ACCOUNT_PASS',avatars)


def slots(catalog):
    details={}
    with (out/'private-slots.csv').open('w') as f:
        w=csv.writer(f)
        w.writerow(['species','role','version','sha256','result'])
        for row in rows('slots.csv'):
            sid,role=row['species'],row['role']
            if sid not in details:
                details[sid]=call('GET','/fish/species/'+sid+'/detail')
            version=digest=''
            try:
                summary,=[i for i in catalog if i['id']==sid]
                path,version=select(sid,role,summary,details[sid])
                digest=call('GET',path[len(api):])
                result='READ'
            except Exception as exc:
                result=type(exc).__name__+':'+str(exc)[:48]
            w.writerow([sid,role,version,digest,result])
            f.flush()


if __name__=='__main__':
    with TestClient(Gateway(LocalCaller('https://yujian-r3-test-g5jwioga4q-de.a.run.app')),
                    base_url='https://local',client=('127.0.0.1',443)) as client:
        assert client.get('/health').status_code==200
        catalog=call('GET','/fish/species')
        call('GET','/me',status=401)
        call('GET','/me/avatar/media',status=401)
        assert client.get('/docs').status_code==404
        if sys.argv[1]=='slots':
            slots(catalog)
        elif sys.argv[1]=='negative':
            negative(account('a')()[0])
        else:
            business()
