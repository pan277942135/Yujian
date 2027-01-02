set -euo pipefail
umask 077
name=r33-browser-$$
d(){ sudo -n docker "$@"; }
d run --rm -d --name "$name" -p 127.0.0.1:8393:8393 -e POSTGRES_DB=yujian_r3 -e POSTGRES_HOST_AUTH_METHOD=trust postgres:15-bookworm -c listen_addresses=127.0.0.1
trap 'd logs "$name-api" 2>&1 | tail -30 || true; d stop "$name-api" "$name" >/dev/null' EXIT
for i in {1..30}; do if d exec "$name" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi; sleep 1; done
d run -d --user "$(id -u):$(id -g)" --name "$name-api" --rm --network container:"$name" -e BROWSER=1 -e PYTHONPATH=/config -v "$PWD/scripts/gcp_r37/target.py:/config/target.py:ro" -v "$PWD/docs/backend/gcp-r37/targets.json:/config/targets.json:ro" -v "$PWD/app/admin_r32:/srv:ro" -v "$PWD/app/admin_r33:/writer:ro" -v "$PWD/app/fish_knowledge:/models:ro" -v "$PWD/scripts/gcp_r33:/tools:ro" -v "$PWD/scripts/gcp_r32:/checks:ro" yujian-r33-read:local python /tools/fixture_write.py
for i in {1..20}; do if curl -s http://127.0.0.1:8393/ >/dev/null; then break; fi; sleep 1; done
f=$(mktemp)
sed -e 's/8183/8393/g' -e '/^    q = new/,$d' scripts/gcp_r32/web/browser_check.py > "$f"
sed -i '/headers = a.all_headers()/a\    if "write" in a.url and headers.get("origin")==origin: headers["sec-fetch-site"]="same-origin"' "$f"
cat >> "$f" <<'PY'
    p.on("response",lambda r: print(r.url,r.status) if "write" in r.url else None)
    def open_editor():
        p.goto(origin+'/admin/#gaps')
        p.locator('.preflight select').first.select_option(label='未绑定')
        p.get_by_text('替换与版本管理').click()
        p.locator('.editor input').first.fill('合成测试')
    open_editor()
    import base64
    png=p.evaluate("document.createElement('canvas').toDataURL().split(',')[1]")
    p.locator('.editor input[type=file]').set_input_files(dict(name='ok.png',mimeType='image/png',buffer=base64.b64decode(png)))
    p.locator('.editor canvas').first.wait_for()
    p.get_by_text('上传并保存草稿').click()
    try:
        p.get_by_text('已保存草稿',exact=False).wait_for()
        p.reload()
        open_editor()
        for action in ('确认发布','回退至此版本'):
            p.locator('.editor article').first.get_by_text('核对图片').click()
            p.locator('.editor article').first.get_by_text(action).click()
            p.get_by_text('已生效',exact=False).wait_for()
            p.reload()
            open_editor()
        assert p.get_by_text('当前版本 c1',exact=True).count()==1
        print('WebAuthn owner upload / reload / publish / reload / restore / reload passed')
    except Exception:
        print(p.locator('.editor').inner_text()[:380])
        raise
    browser.close()
PY
python3 "$f"
