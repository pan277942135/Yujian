"""Offline smoke test. python lab.py <backend root> <extracted kit> <PG15 bin dir>. Run unprivileged."""
import socket,secrets,sys,os,subprocess,tempfile,json,hashlib,concurrent.futures as futures
from pathlib import Path
if not __debug__: raise RuntimeError('Enable Python assertions')
for key in list(os.environ):
    if key.startswith('PG') or key in ['DATABASE_URL','DB_URL']: os.environ.pop(key)
import psycopg as pg
from psycopg.types.json import Jsonb
repo,kit,binpath=map(lambda x:Path(x).resolve(),sys.argv[1:])
here=Path(__file__).resolve().parent
assert os.geteuid()!=0 and (binpath/'pg_ctl').is_file()
checks=[]
def ok(label,condition):
    if not condition: raise AssertionError(label)
    checks.append(label)
def test(run):
    def connect():return pg.connect(host="127.0.0.1",port=port,password=secret,sslmode="disable",user='postgres',dbname='postgres',autocommit=True,connect_timeout=4)
    def query(c,s,p=None):return c.execute(s,p)
    def race(s):
        def worker(_):
            with connect() as c:return c.execute(s).rowcount
        with futures.ThreadPoolExecutor(6) as pool:return sum(pool.map(worker,range(6)))
    with connect() as c:
        q=c.execute
        def val(s):return q(s).fetchone()[0]
        version=val('show server_version')
        ok('PG15 loopback only',version.startswith('15.') and val('show data_directory')==data and val('show listen_addresses')=='127.0.0.1')
        hashes={}
        for f in ['0020_user_catches_mvp_v1.sql','0033_catch_metadata_p0_v1.sql']:
            sql=(repo/'schemas'/f).read_bytes()
            hashes[f]=hashlib.sha256(sql).hexdigest()
            q(sql.decode())
        for _ in range(2):q((here/'lab.sql').read_text())
        ok('reapply probe',val("select to_regclass('ac_lab.events') is not null"))
        rules=json.loads((kit/'spec/contract.json').read_text())['rules']
        art=json.loads((kit/'spec/badge_asset_manifest.json').read_text())['assets']
        for table,items in [('rules',rules),('art',art)]:
            with c.cursor() as cur:cur.executemany('insert into '+table+' values(%s,%s)',[(k,Jsonb(v)) for k,v in items.items()])
        ok('46 rules and 90 assets, 50 slots',q("select (select count(*) from rules),count(*),count(distinct spec->>'slot_key') from art").fetchone()==(46,90,50))
        q("insert into users(id,username,password_hash,nickname) values ('u','u','unused','test'),('v','v','unused','test')")
        q("insert into archive(owner) values ('u'),('v')")
        def add(i,o='u',client='same'):
            q("insert into fish_catches(id,user_id,image_url,image_object_name,species_id,species_name,confidence,model_version,client_record_id) values(%s,%s,'lab','lab','mandarin_fish','test',1,'lab',%s)",(i,o,client))
        def expect(label,exc,fn):
            try:fn()
            except exc:checks.append(label)
            else:raise AssertionError(label)
        add('a');add('b','v');add('x','u',None);add('y','u',None)
        ok('two owners reuse client key and two null legacy rows',val('select count(*) from fish_catches')==4)
        expect('same owner duplicate blocked',pg.errors.UniqueViolation,lambda:add('d'))
        expect('cross owner FK rejected',pg.errors.ForeignKeyViolation,lambda:q("insert into changes values('u',1,'o1','b')"))
        try:
            with c.transaction():
                add('z','u','rollback')
                q("update archive set head=head+1 where owner='u'")
                q("insert into changes values('u',1,'op','z')")
                raise RuntimeError('rollback')
        except RuntimeError:pass
        ok('catch + stream rollback',val("select head+(select count(*) from fish_catches where id='z')+(select count(*) from changes) from archive where owner='u'")==0)
        q("update archive set head=2 where owner='u'")
        q("insert into changes values('u',1,'o1','a'),('u',2,'o2','x')")
        expect('op unique',pg.errors.UniqueViolation,lambda:q("insert into changes values('u',3,'o1','a')"))
        ok('no seq gap consumed',q("update archive set done=2 where owner='u' and done=1").rowcount==0)
        ok('consume seq 1 once',race("update ac_lab.archive set done=1 where owner='u' and done=0")==1)
        ok('event race dedup',race("insert into ac_lab.events values('u',gen_random_uuid()::text,'A02','mandarin_fish','once',true,1) on conflict do nothing")==1)
        ev=val("select id from events")
        q("insert into delivery values('u',1,'READY',null),('u',2,'SILENT',null)")
        claim="update ac_lab.delivery set state='CLAIMED',device='test' where owner='u' and state='READY'"
        ok('only one claim',race(claim)==1)
        ok('silent history',val("select state from delivery where seq=2")=='SILENT')
        q("update fish_catches set deleted_at=now() where id='a'")
        q("update events set active=false where id=%s",(ev,))
        ok('invalidated',val('select count(*) from events where active')==0)
        q("update fish_catches set deleted_at=null where id='a'")
        q("update events set active=true where id=%s",(ev,))
        ok('same event restored without replay',val("select id from events where active")==ev and q(claim).rowcount==0)
        q("insert into slots values ('u','E05')")
        q("insert into variants values('u','E05','yj_badge_e05_mandarin_fish'),('u','E05','yj_badge_e05_grass_carp')")
        ok('two E05 variants single slot',q('select count(*),count(distinct slot) from variants').fetchone()==(2,1))
        expect('excluded A03',pg.errors.ForeignKeyViolation,lambda:q("insert into events values('u','bad','A03','a','once',true,1)"))
        return dict(probe='constraints and fixture transitions only; no production migration, app or evaluator tests',version=version,ddl_sha256=hashes,passed=len(checks),checks=checks)
with tempfile.TemporaryDirectory(prefix='ac_pg_',dir='/tmp') as run:
    data=run+'/pg'
    def cmd(name,*args):subprocess.run([str(binpath/name),'-D',data,*args],check=True,stdout=subprocess.DEVNULL)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    secret=secrets.token_urlsafe(32)
    pw=Path(run)/'pw'
    pw.write_text(secret+'\n')
    cmd('initdb','-U','postgres','--no-locale','-E','UTF8','-A','scram-sha-256','--pwfile='+str(pw))
    try:cmd('pg_ctl','-l',run+'/server.log','-o',f"-c unix_socket_directories='' -c listen_addresses=127.0.0.1 -p {port}",'-w','start')
    except subprocess.CalledProcessError:
        print(Path(run+'/server.log').read_text(),file=sys.stderr)
        raise
    try:result=test(run)
    finally:cmd('pg_ctl','-m','fast','-w','stop')
print(json.dumps(result,indent=2))
