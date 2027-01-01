#!/bin/bash
# Export only synthetic rows from the disconnected writer fixture.
set -euo pipefail
umask 077
out=$(mktemp -d)
name=r35-mobile-$$
docker run --rm -d --name "$name" --network none -e POSTGRES_DB=yujian_r3 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:15-bookworm
trap 'docker stop "$name" >/dev/null' EXIT
for i in {1..30}; do if docker exec "$name" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi; sleep 1; done
cat >"$out/dump.py" <<'PY'
def capture(result):
    import base64
    with admin.begin() as db:
        version = db.execute(text("""select id,species_id,asset_role,asset_type,version,
            object_name,image_url,status,sha256,metadata_json from fish_knowledge_asset_versions
            where status='ACTIVE' and asset_role='COVER_HERO'""")).mappings().one()
        assert result['url']==version['image_url']
        content=store[version['object_name']]
        assert sha(content)==result['sha']==json.loads(version['metadata_json'])['derived_sha256']
        with open('/out/projection.jsonl','a') as f:
            print(json.dumps([dict(version),base64.b64encode(content).decode()]),file=f)
PY
sed -e '/^def run(role)/i exec(open("/out/dump.py").read())' \
    -e '/^    pub = call/a\    if role=="COVER_HERO": capture(pub)' \
    -e '/^        restore = call/a\        if role=="COVER_HERO": capture(restore)' \
    -e 's/png("blue")/png("blue" if not first["current"] else "green")/g' \
    scripts/gcp_r33/fixture_write.py > "$out/test.py"
docker run --rm --user "$(id -u):$(id -g)" --network container:"$name" -v "$out:/out" \
 -v "$PWD/app/admin_r33:/writer:ro" -v "$PWD/app/fish_knowledge:/models:ro" -v "$PWD/scripts/gcp_r33:/tools:ro" \
 yujian-r33-read:local python /out/test.py
CLOUD_SQL_CONNECTION_NAME='' REGISTRY_DB_URL=sqlite:///:memory: PYTHONPATH=. python3 scripts/gcp_r35/mobile.py "$out/projection.jsonl"
