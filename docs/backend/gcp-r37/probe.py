"""Read-only public fish guide probe. Use only with a real deployment receipt."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import urllib.request
from pathlib import Path
from kit import ROLES, rows, verify_config, require


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def select(sid, role, summary, detail):
    require(summary["id"] == detail["species"]["id"] == sid, "species")
    if role == "COVER_HERO":
        def hero(row):
            return tuple(row.get("cover_hero_"+k) for k in ("image","version_id","status"))
        url, v, state = hero(summary)
        require(hero(detail) == hero(summary) and state=="ACTIVE" and type(v) is int and v>0,"cover")
    else:
        asset = detail["knowledge_assets"][role]
        require(asset["asset_role"]==role and asset["asset_status"]=="ACTIVE","inactive")
        cards=[r for r in detail["cards"] if r.get("card_type")==role and r.get("status")=="ACTIVE"]
        require(len(cards)==1 and cards[0]["species_id"]==sid and cards[0]["id"]==asset["card_id"],"card")
        url, v = asset["image_url"],asset.get("version_id")
        require(asset.get("publication_source") in ("LEGACY_CARD", "VERSIONED_ASSET") and cards[0].get("publication_source")==asset["publication_source"] and type(asset["card_id"]) is int and asset["card_id"]>0,"source")
        require(url==cards[0]["image_url"] and v==cards[0].get("asset_version_id"),"binding")
        if asset.get("publication_source") == "LEGACY_CARD":
            require(v is None and asset.get("version") is None,"legacy")
            v="c"+str(asset["card_id"])
        else:
            require(type(v) is int and v>0,"version")
    require(re.fullmatch(r"/api/v1/fish/knowledge-media/"+re.escape(sid)+"/"+role.lower()+
                         r"/[a-zA-Z0-9_-]{1,128}\.(jpg|png|webp)",url),"media path")
    return url, v


def main():
    from PIL import Image
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument("receipt",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--species",nargs="+",default=["black_carp","grass_carp"])
    parser.add_argument("--all",action="store_true")
    args=parser.parse_args()
    cfg=verify_config(args.receipt)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    def get(path, image=False):
        cap=(32 if image else 4)<<20
        with opener.open(cfg["url"]+path,timeout=15) as r:
            require(r.status==200,"http")
            raw=r.read(cap+1)
            require(0<len(raw)<=cap,"size")
            if image:
                require(r.headers.get_content_type() in ("image/jpeg","image/png","image/webp","application/octet-stream"),"mime")
                with Image.open(io.BytesIO(raw),formats=["WEBP","PNG","JPEG"]) as im:
                    require(im.width*im.height<=24_000_000 and im.n_frames==1,"image")
                    im.load()
                return hashlib.sha256(raw).hexdigest()
            return json.loads(raw)
    known={r["species"] for r in rows("slots.csv")}
    wanted=known if args.all else set(args.species)
    require(wanted and wanted<=known,"unknown species")
    base="/api/v1/fish/species"
    catalog=get(base)
    failed=0
    with args.output.open("x",newline="") as out:
        w=csv.writer(out)
        w.writerow(["species","role","revision","version","media_sha256","result"])
        for sid in sorted(wanted):
            try:
                summary,=[r for r in catalog if r["id"]==sid]
                detail=get(base+"/"+sid+"/detail")
            except Exception as exc:
                for role in ROLES:
                    w.writerow([sid,role,cfg["revision"],"","","DETAIL_"+str(getattr(exc,"code",type(exc).__name__))])
                failed+=6
                continue
            for role in ROLES:
                ver=digest=""
                try:
                    path,ver=select(sid,role,summary,detail)
                    digest=get(path,True)
                    status="READ"
                except Exception as exc:
                    status="GAP_"+str(getattr(exc,"code",type(exc).__name__))
                    failed+=1
                w.writerow([sid,role,cfg["revision"],ver,digest,status])
            out.flush()
    print("R37_READ_ONLY",len(wanted)*6,"gaps",failed)
    return 3 if failed else 0


if __name__=="__main__":
    raise SystemExit(main())
