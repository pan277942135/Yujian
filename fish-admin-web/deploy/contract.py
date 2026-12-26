"""Offline contract inventory. Send stdout to a mode-600 file outside Git."""
import hashlib
import json
import sys
from pathlib import Path

raw = Path(sys.argv[1]).read_bytes()
spec = json.loads(raw)
if not spec.get("openapi") or not any("/fish/admin/" in p for p in spec.get("paths", {})):
    raise SystemExit("Missing fish administration contract")


def resolve(obj, seen=()):
    if isinstance(obj, list):
        return [resolve(item, seen) for item in obj]
    if not isinstance(obj, dict):
        return obj
    fields = {k: resolve(v, seen) for k, v in obj.items()
              if k not in {"$ref", "example", "examples", "description", "default"}}
    if "$ref" not in obj:
        return fields
    ref = obj["$ref"]
    if not ref.startswith("#/"):
        raise SystemExit("Remote or external reference refused")
    if ref in seen:
        return {"recursive": ref}
    target = spec
    for key in ref[2:].split("/"):
        field = key.replace("~1", "/").replace("~0", "~")
        target = target[int(field)] if isinstance(target, list) else target[field]
    return {**resolve(target, (*seen, ref)), **fields}


operations = []
for path, item in spec["paths"].items():
    if "/fish/" not in path:
        continue
    entry = resolve(item)
    for method, op in entry.items():
        if method not in {"get", "put", "post", "patch", "delete", "head", "options"}:
            continue
        operations.append(dict(path=path, method=method.upper(),
            security=op.get("security", spec.get("security", [])),
            parameters=entry.get("parameters", []) + op.get("parameters", []),
            body=op.get("requestBody"), responses=op.get("responses")))
json.dump(dict(sha256=hashlib.sha256(raw).hexdigest(), version=spec["openapi"],
               schemes=resolve(spec.get("components", {}).get("securitySchemes", {})),
               operations=operations), sys.stdout, ensure_ascii=False, indent=2)
