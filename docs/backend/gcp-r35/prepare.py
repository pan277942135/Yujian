"""Verify frozen sources and reconstruct the offline reference outside the checkout."""
from pathlib import Path
import base64,csv,gzip,hashlib,json,sys,tempfile,collections
D=Path(__file__).resolve().parent
def check(ok,what):
    if not ok: raise SystemExit('FAIL '+str(what))
def sha(x):return hashlib.sha256(x).hexdigest()
def read(n):
    with (D/n).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def prepare():
    for line in (D/'SHA256SUMS').read_text().splitlines():
        h,n=line.split('  ',1)
        check(sha((D/n).read_bytes())==h,n)
    data=gzip.decompress(b''.join((D/f'frozen/R35.html.gz.{i:02d}').read_bytes() for i in range(35)))
    check(sha(data)=='cf836d6860edb6859966bf6d0a0451a6bf7993978a94d49c3430bdf0621e2606','HTML')
    text=data.decode()
    fish,badges=[json.JSONDecoder().raw_decode(text.split(s,1)[1])[0] for s in ('const F=',',B=')]
    def digest(s):return sha(base64.b64decode(s.split(',')[1],validate=True))
    slots=read('slots.csv'); assets=read('assets.csv')
    check(collections.Counter(r['r015_state'] for r in slots)==dict(READ=13,CONFLICT=68,MISSING=17,NO_BIND=19,AMBIGUOUS=3),'R015')
    check(len(fish)==len(set(f['id'] for f in fish))==20 and len(badges)==90 and len(assets)==130,'catalog')
    m={(x['species'],x['role']):x for x in slots}
    a={x['key']:x for x in assets}
    check(len(m)==120 and len(a)==130,'unique keys')
    for f in fish:
        i=f['id']
        check(digest(f['img'])==a['still/'+i]['demo_sha256'] and a['swim/'+i]['depends_on']=='still/'+i,i)
        for j,r in enumerate('COVER_HERO HERO IDENTIFICATION ECO GEAR SKILL'.split()):
            v=f['assets'][j];row=m[i,r]
            check(bool(v)==bool(row['original_sha256'])==((i,r)!=('mud_carp','COVER_HERO')),(i,r))
            if v:check(digest(v[0])==row['demo_sha256'],(i,r))
    for k,n,t,i,u,_ in badges:check(a[k]['demo_sha256']==digest(u) and a[k]['species']==(i or ''),k)
    p=Path(tempfile.mkdtemp(prefix='yj-r35-'))/'Yujian_Admin_R35.html'
    p.write_bytes(data)
    return p
if __name__=='__main__':print(prepare())
