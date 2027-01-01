"""R36 metadata collector. No cloud mutation, app imports, or object/media GETs."""
import argparse, collections, csv, datetime, hashlib, hmac, json, os, re
import secrets, subprocess, tempfile, urllib.parse, urllib.request, urllib.error
from pathlib import Path

ROOT=Path(__file__).resolve().parent
CFG=json.loads((ROOT/'config.json').read_text())
SQL=json.loads((ROOT/'queries.json').read_text())
PREFIXES=set('backup bside-assets cleaning datasets detector-datasets experiments fish-assets fish-bside image_studio incoming inference-tests models operator-audits powerpaint_shape_guided_lab raw user_avatars user_catches fish_knowledge'.split())
def digest(data): return hashlib.sha256(data).hexdigest()
def verify():
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        h,n=line.split('  ',1)
        if digest((ROOT/n).read_bytes())!=h:raise ValueError('kit digest '+n)
def readcsv(name):
    with (ROOT/name).open(encoding='utf-8') as f:return list(csv.DictReader(f))
def checkbase():
    rows=readcsv('role-map.csv')
    counts=collections.Counter(r['r015'] for r in rows)
    if (counts!=dict(READ=13,MISSING=17,CONFLICT=68,AMBIGUOUS=3,NO_BIND=19,OUTSIDE_SIX=60)
        or len({(r['species'],r['role']) for r in rows})!=180
        or sum(bool(r['original_candidate_sha256']) for r in rows)!=119
        or collections.Counter(r['kind'] for r in readcsv('r35-ref.csv'))!=dict(still=20,swim=20,badge=90)
        or sum(r['r3_policy']=='HISTORY' for r in readcsv('table-map.csv'))!=25):
        raise ValueError('baseline mismatch')
    return counts
def private_id(salt,value):
    return hmac.new(salt,value.encode(),'sha256').hexdigest()
def normalize(v,species,ref):
    if not v:return None
    if str(ref).startswith('c'):
        parts=v.split('/')
        if len(parts)!=8 or parts[:6]!=['','api','v1','fish','knowledge-media',species]:return None
        kind,name=parts[-2:]
        if re.fullmatch(r'v[0-9]+\.webp',name):return f'fish-assets/fish-knowledge/{species}/{kind}/{name}'
        if re.fullmatch(r'[0-9a-f]{64}\.(?:webp|jpg|png)',name):return None
        return f'fish-assets/{species}/cards/{name}'
    return v
def canonicalize(row,salt,default):
    for name in list(row):
        if not name.endswith('_ref'):continue
        v=row.pop(name)
        if name=='object_ref':v=normalize(v,row.get('species'),row.get('ref'))
        if not v:continue
        if v.startswith('gs://'):
            bucket,sep,key=v[5:].partition('/')
            if not sep or not key:continue
        elif '://' not in v and name=='object_ref':
            bucket,key=default,v
        else:continue
        row[name+'_id']=private_id(salt,bucket+'/'+key)
    return row
def sql_payload(name,db):
    stmt=SQL[name].strip()
    if db not in {c['database'] for c in CFG.values()} or not re.match(r'(?i)^(SELECT|WITH)\s',stmt) or ';' in stmt:
        raise ValueError('scope')
    return f"""BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL search_path=pg_catalog;
SET LOCAL statement_timeout='12s';
SET LOCAL lock_timeout='800ms';
SELECT 1 / CASE WHEN current_database()='{db}' AND current_setting('transaction_read_only')='on' THEN 1 ELSE 0 END;
SELECT row_to_json(q) FROM ({stmt}) q LIMIT 10001;
ROLLBACK;
"""
def query(service,name,cfg,salt):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',service):raise ValueError('service')
    r=subprocess.run(['psql','-X','-qAtw','-v','ON_ERROR_STOP=1','--dbname=service='+service],
        input=sql_payload(name,cfg['database']),capture_output=True,text=True,timeout=24,
        env={**os.environ,'PGCONNECT_TIMEOUT':'6','PGOPTIONS':'-c default_transaction_read_only=on'})
    if r.returncode:raise RuntimeError('DB_UNAVAILABLE')
    lines=r.stdout.splitlines()
    if not lines or lines[0]!='1':raise ValueError('guard')
    if len(lines)>10001:raise OverflowError('truncated')
    return [canonicalize(json.loads(line),salt,cfg['buckets'][0]) for line in lines[1:]]
class DenyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def google(token):
    opener=urllib.request.build_opener(DenyRedirect)
    def get(base,**params):
        if urllib.parse.urlsplit(base).hostname not in ('storage.googleapis.com','run.googleapis.com','sqladmin.googleapis.com','cloudresourcemanager.googleapis.com'):raise ValueError('host')
        r=urllib.request.Request(base+'?'+urllib.parse.urlencode(params),
              headers={'Authorization':'Bearer '+token},method='GET')
        with opener.open(r,timeout=15) as f:return json.load(f)
    return get
def listing(get,url,field,cap,**params):
    items=[]; token=''
    for _ in range(cap):
        page=get(url,**params,**({'pageToken':token} if token else {}))
        items.extend(page.get(field,[]))
        token=page.get('nextPageToken','')
        if not token:return items
    raise OverflowError('incomplete pages')
def identity(get,cfg):
    r=get('https://cloudresourcemanager.googleapis.com/v3/projects/'+cfg['project'],fields='name,projectId,state')
    if (r.get('name'),r.get('projectId'),r.get('state'))!=('projects/'+cfg['number'],cfg['project'],'ACTIVE'):
        raise ValueError('project mismatch')
    return r
def cloud(get,cfg,kind):
    p=cfg['project']
    if kind=='sql':
        return listing(get,'https://sqladmin.googleapis.com/sql/v1beta4/projects/'+p+'/instances','items',10,
            fields='nextPageToken,items(name,region,databaseVersion,state,settings(tier,activationPolicy,dataDiskSizeGb))')
    if kind=='run':
        return listing(get,'https://run.googleapis.com/v2/projects/'+p+'/locations/asia-east1/services','services',10,
            fields='nextPageToken,services(name,latestReadyRevision,template(volumes(cloudSqlInstance(instances))))')
    return listing(get,'https://storage.googleapis.com/storage/v1/b','items',10,project=p,
                   fields='nextPageToken,items(name,location,projectNumber,storageClass,versioning(enabled))')
def objects(get,bucket,pages,salt):
    rows=listing(get,'https://storage.googleapis.com/storage/v1/b/'+bucket+'/o','items',pages,
        maxResults=1000,fields='nextPageToken,items(name,size,generation,crc32c,storageClass)')
    groups=collections.Counter(); volume=collections.Counter(); inventory={}
    for x in rows:
        name=x['name'];k=name.split('/')[0];k=k if k in PREFIXES else 'OTHER'
        size=int(x['size']); groups[k]+=1;volume[k]+=size
        inventory[private_id(salt,bucket+'/'+name)]=[x['generation'],size,x.get('crc32c'),x.get('storageClass')]
    return dict(count=groups,bytes=volume,objects=inventory)
def reconcile(db,index):
    result=[]
    for r in db:
        k=r.get('object_ref_id')
        state=('NO_REF' if not r.get('ref') else 'UNRESOLVED' if not k else
               'LISTED' if k in index else 'UNVERIFIED')
        result.append({**r,'lookup':state,'object_metadata':index.get(k)})
    return result
def run():
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('--cloud',action='store_true')
    parser.add_argument('--db',action='store_true')
    parser.add_argument('--buckets',action='store_true')
    parser.add_argument('--pages',type=int,choices=range(0,51),default=0,metavar='0..50')
    args=parser.parse_args()
    if (args.pages or args.buckets) and not args.cloud:parser.error('--pages/--buckets requires --cloud')
    verify()
    report={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'reference':checkbase(),
            'mode':vars(args),'status':{},'results':{},'decision':'HOLD'}
    root=Path.home()/'yujian-backend/evidence/gcp-r36'
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(dir=root,prefix='audit-'))
    salt=secrets.token_bytes(32)
    def flush():
        f=out/'inventory.tmp'
        f.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        f.replace(out/'inventory.json')
    def record(key,func):
        try:
            val=func()
            report['results'][key]=val
            report['status'][key]='OBSERVED'
        except urllib.error.HTTPError as e:report['status'][key]='HTTP_'+str(e.code)
        except Exception as e:report['status'][key]='PARTIAL_OR_BLOCKED:'+type(e).__name__
        flush()
        return report['results'].get(key)
    print('PRIVATE',out,flush=True)
    get=None
    if args.cloud:
        try:
            token=subprocess.run(['gcloud','auth','print-access-token','--quiet'],capture_output=True,
                                 text=True,timeout=25,check=True).stdout.strip()
            if token:get=google(token)
        except Exception:pass
        if not get:report['status']['gcp']='NO_ACTIVE_CREDENTIAL'
    for env,cfg in CFG.items():
        pre=env+'.';index={}
        if get and record(pre+'project',lambda:identity(get,cfg)):
            if not (args.buckets or args.pages):report['status'][pre+'buckets']='LIST_DEFERRED'
            for kind in (('sql','run','buckets') if args.buckets or args.pages else ('sql','run')):
                record(pre+kind,lambda:cloud(get,cfg,kind))
            allowed={b['name'] for b in report['results'].get(pre+'buckets',[]) if str(b.get('projectNumber'))==cfg['number']}
            for i,bucket in enumerate(cfg['buckets']):
                key=pre+'objects'+str(i)
                if not args.pages:report['status'][key]='LIST_DEFERRED'
                elif bucket not in allowed:report['status'][key]='OWNER_UNVERIFIED'
                else:
                    res=record(key,lambda:objects(get,bucket,args.pages,salt))
                    if res:index.update(res['objects'])
        if args.db:
            svc=os.getenv('R36_'+env.upper()+'_SERVICE')
            if not svc:report['status'][pre+'db']='NO_EXISTING_READ_SERVICE'
            else:
                for name in SQL:
                    rows=record(pre+name,lambda:query(svc,name,cfg,salt))
                    if rows is None and name=='catalog':break
                    if rows is not None and name in ('active','extra_roles'):
                        report['results'][pre+name]=reconcile(rows,index)
        flush()
    print('baseline',dict(report['reference']))
    print('status',json.dumps(report['status']))
    print('HOLD: metadata only. Never infer readiness, no dependencies or deletion eligibility.')
    if any(v!='OBSERVED' for v in report['status'].values()):return 3
    return 0
if __name__=='__main__':raise SystemExit(run())
