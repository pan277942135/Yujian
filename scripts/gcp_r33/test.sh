set -euo pipefail
umask 077
dir=$(mktemp -d)
name=r33-web-$$
d(){ sudo -n docker "$@"; }
trap 'd stop "$name" >/dev/null 2>&1 || true' EXIT
sed -e 's/8183/8383/g' -e '/^uvicorn.run/i web.reader.query=lambda sql,**kw: [dict(id="demo",name_cn="测试",role="HERO",ref=None,obj=None,ambiguous=False)] if "cross join" in sql else []' scripts/gcp_r32/web/fixture.py > "$dir/fixture.py"
chmod 644 "$dir/fixture.py"
d run -d --rm --name "$name" -p 127.0.0.1:8383:8383 -v "$dir/fixture.py:/fixture.py:ro" -v "$PWD/app/admin_r32:/srv:ro" yujian-r32-web:local python /fixture.py
for n in {1..20}; do if curl -s http://127.0.0.1:8383/ >/dev/null; then break; fi; sleep 1; done
sed -e 's/8183/8383/g' -e '/^    browser.close()/d' scripts/gcp_r32/web/browser_check.py > "$dir/browser.py"
cat >> "$dir/browser.py" <<'PY'
    for width in (375,1440):
        t.set_viewport_size(dict(width=width,height=800))
        t.goto(origin+'/admin/#gaps')
        t.locator('.preflight select').first.select_option(label='未绑定')
        t.get_by_text('选择此槽').click()
        field=t.locator('input[type=file]').first
        field.set_input_files(dict(name='bad.png',mimeType='image/png',buffer=b'bad'))
        t.get_by_text('预检失败',exact=False).wait_for()
        import base64
        png=t.evaluate("document.createElement('canvas').toDataURL().split(',')[1]")
        field.set_input_files(dict(name='HERO.png',mimeType='image/png',buffer=base64.b64decode(png)))
        t.get_by_text('SHA256',exact=False).wait_for()
        assert post(t,'/admin/write/v1/publish')==403
        print(width,'preflight passed')
    browser.close()
PY
python3 "$dir/browser.py"
sed 's/name=r32-test/name=r33-pg/' scripts/gcp_r32/test.sh | bash
