"""Post-approval smoke against the verified mobile gateway only. Never sends Google identity."""
import argparse,json,sys
from pathlib import Path
from urllib.parse import urlsplit
import requests

def origin(config):
    url=config["url"]
    u=urlsplit(url)
    if (config.get("project")!="project-9ed80efd-dc7c-4960-b6b" or
        config.get("service")!="yujian-r31-mobile" or
        config.get("public_verified") is not True or
        not u.hostname or not u.hostname.startswith("yujian-r31-mobile-") or
        not u.hostname.endswith(".run.app") or url!="https://"+u.hostname):
        raise ValueError("unverified origin")
    return url

class Client(requests.Session):
    def __init__(self,url):
        super().__init__()
        self.trust_env=False
        self.url=url
    def request(self,method,path,**kw):
        if not path.startswith("/") or path.startswith("//") or "://" in path:
            raise ValueError("invalid path")
        kw.update(timeout=(10,90),allow_redirects=False)
        r=super().request(method,self.url+path,**kw)
        if r.is_redirect:
            raise ValueError("redirect")
        return r

def check(client):
    cases=[("/health",(200,)),("/api/v1/me",(401,)),
           ("/api/v1/catches",(401,)),("/api/v1/me/avatar/media",(401,)),
           ("/docs",(404,)),("/openapi.json",(404,)),
           ("/api/v1/admin/fish/species",(404,)),("/api/v1/fish/species",(200,))]
    for path,expected in cases:
        r=client.get(path)
        if r.status_code not in expected:
            raise RuntimeError("unexpected status %s %s"%(path,r.status_code))
        if path.endswith("/species") and r.status_code==200:
            data=r.json()
            if not isinstance(data,list) or not data:
                raise RuntimeError("empty catalog")
    print("MOBILE_READ_PASS")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("config",type=Path)
    parser.add_argument("--synthetic-write",action="store_true")
    args=parser.parse_args()
    with Client(origin(json.loads(args.config.read_text()))) as client:
        check(client)
        if args.synthetic_write:
            if not __debug__:
                raise RuntimeError("assertions disabled")
            sys.path.insert(0,str(Path.cwd()))
            from scripts.gcp_r3.business import exercise
            exercise(client)
            print("MOBILE_SYNTHETIC_PASS")
if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("MOBILE_FAIL",type(exc).__name__)
        raise SystemExit(1)
