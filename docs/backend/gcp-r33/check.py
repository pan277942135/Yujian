"""离线对账。输入前后两个 JSON 数组，仅检查清单，不代替现场验收。"""
import json,sys,re
from pathlib import Path
from collections import Counter
ROLES="COVER_HERO HERO IDENTIFICATION ECO GEAR SKILL".split()

def index(rows):
    out={}
    for row in rows:
        key=(row["species_id"],row["role"])
        state=row["state"]
        if not key[0] or key in out or key[1] not in ROLES or state not in ("ok","missing","unbound","unknown","broken"):
            raise ValueError("invalid slot")
        if state=="ok" and not (row.get("version") and re.fullmatch("[0-9a-f]{64}",row.get("sha256","")) and row.get("decoded") is True):
            raise ValueError("missing media evidence")
        out[key]=row
    if not out or len(out)!=6*len({k[0] for k in out}):
        raise ValueError("incomplete species matrix")
    return out

def compare(before,after):
    a,b=index(before),index(after)
    if a.keys()!=b.keys():
        raise ValueError("inventory changed: reconcile separately")
    targets=[k for k in a if a[k]["state"]=="missing"]
    failed=[k for k in targets if b[k]["state"]!="ok" or b[k].get("source") not in ("exact","approved") or not b[k].get("audit")]
    changed=[k for k in a if k not in targets and any(a[k].get(x)!=b[k].get(x) for x in ("state","version","sha256"))]
    counts=Counter(r["state"] for r in a.values())
    end=Counter(r["state"] for r in b.values())
    return dict(before=counts,after=end,failed=failed,review=changed,baseline_match=counts==Counter(ok=81,missing=17,unbound=22),
                inventory_ok=not(failed or changed or end["unknown"] or end["broken"] or end["missing"]))

def test():
    a=[dict(species_id="demo",role=r,state="missing") for r in ROLES]
    b=[dict(x,state="ok",version="1",sha256="a"*64,decoded=True,source="exact",audit="ref") for x in a]
    assert compare(a,b)["inventory_ok"]
    for state in ("missing","unbound","unknown","broken"):
        assert not compare(a,[dict(b[0],state=state)]+b[1:])["inventory_ok"]
    assert not compare(b,[dict(b[0],version="2")]+b[1:])["inventory_ok"]
    for bad in (b[:-1],b+b[:1],[dict(b[0],decoded=False)]+b[1:]):
        try: index(bad)
        except ValueError: continue
        raise RuntimeError("invalid matrix accepted")
    print("9 checks passed")

if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]: test()
    else:
        first,last=sys.argv[1:]
        result=compare(*[json.loads(Path(p).read_text()) for p in (first,last)])
        print(json.dumps(result,ensure_ascii=False))
        sys.exit(0 if result["inventory_ok"] and result["baseline_match"] else 2)
