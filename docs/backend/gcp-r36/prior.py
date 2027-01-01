"""Read only the original two local R3 metadata JSONs. Never open backups."""
from pathlib import Path
from collections import Counter
import json,os
from audit import CFG,PREFIXES,digest
def read_file(p):
    if p.is_symlink() or not p.is_file() or p.stat().st_size>32*1024**2:raise ValueError('source')
    data=p.read_bytes()
    return json.loads(data),digest(data),int(p.stat().st_mtime)
def summary(folder):
    if folder.is_symlink():raise ValueError('folder')
    rows,h,tm=read_file(folder/'manifest.json')
    counts,h2,tm2=read_file(folder/'inventory.json')
    groups=Counter();sizes=Counter();totals={}
    for key,pin in rows.items():
        gen,n,crc=pin
        if type(gen)!=int or type(n)!=int or n<0 or gen<=0 or not isinstance(crc,str):raise ValueError('pin')
        k=key.split('/')[0]
        if k not in PREFIXES:k='OTHER'
        groups[k]+=1;sizes[k]+=n
    for k,values in counts.items():
        if k not in PREFIXES:continue
        totals[k]={field:int(values[field]) for field in ('source','referenced','orphan','missing')}
    return dict(source='HISTORICAL_ONLY',manifest_sha256=h,inventory_sha256=h2,mtime_unix=[tm,tm2],
               totals=totals,matched=dict(groups),bytes=dict(sizes),
               mismatch=sorted(k for k in set(groups)|set(totals) if totals.get(k,{}).get('referenced')!=groups[k]))
if __name__=='__main__':
    os.umask(0o077)
    try:
        print(json.dumps(summary(Path.home()/'yujian-backend/evidence/gcp-r3'/CFG['new']['project']),indent=2))
    except Exception as e:print(json.dumps({'state':'UNKNOWN','reason':type(e).__name__}));raise SystemExit(3)
