"""Generate fixed Nginx locations for explicitly approved public object references."""
import hashlib
import json
import re
import sys

entries = json.load(open(sys.argv[1], encoding="utf8"))
if not isinstance(entries, list) or not entries:
    raise SystemExit("Expected nonempty list of approved published URLs")
mapping = {}
for url in entries:
    if not isinstance(url,str) or not re.fullmatch(
            r"http://81[.]71[.]1[.]11:9001/fish-public/[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+[.](png|jpe?g|webp)",url):
        raise SystemExit("Unexpected origin or path")
    mapping[url] = "/fish-admin/published/" + hashlib.sha256(url.encode()).hexdigest()
with open(sys.argv[2], "x", encoding="utf8") as out:
    json.dump(mapping,out,sort_keys=True)
for url, route in sorted(mapping.items()):
    print(f"""location = {route} {{
    if ($args != "") {{ return 400; }}
    limit_except GET {{ deny all; }}
    proxy_pass {url};
    proxy_pass_request_headers off;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
    proxy_hide_header Set-Cookie;
    proxy_hide_header Access-Control-Allow-Origin;
    proxy_hide_header Cache-Control;
    proxy_hide_header Expires;
    proxy_intercept_errors on;
    error_page 301 302 303 307 308 =404 /fish-admin/assets/invalid-media.redirect;
    add_header X-Content-Type-Options nosniff always;
    add_header Cache-Control "no-store" always;
}}""")
