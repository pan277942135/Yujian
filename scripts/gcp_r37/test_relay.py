from starlette.testclient import TestClient
from scripts.gcp_r31.test_gateway import Backend
from scripts.gcp_r31.gateway import Gateway
from scripts.gcp_r37 import relay
from app.admin_r32.web import mobile


def test_invoker_is_never_user(monkeypatch):
    backend = Backend()
    monkeypatch.setattr(relay, 'gateway', Gateway(backend))
    with TestClient(relay.app, client=('127.0.0.1',443)) as client:
        service={'authorization':'Bearer service'}
        assert client.get('/api/v1/me',headers=service).status_code == 401
        assert client.get('/admin/',headers=service).status_code == 404
        assert client.get('/api/v1/me',headers={**service,'x-r37-app':'Bearer native'}).status_code==200
        assert backend.sent['Authorization']=='Bearer native'


def test_web_relay_drops_admin_state(monkeypatch):
    from starlette.applications import Starlette
    from starlette.routing import Route
    from starlette.responses import Response
    seen=[]
    def stub(*args):
        seen.append(args)
        return Response(status_code=200)
    monkeypatch.setattr(mobile,'relay',stub)
    with TestClient(Starlette(routes=[Route('/{path:path}',mobile.forward,methods=['GET','POST'])])) as c:
        assert c.get('/admin/').status_code==404
        assert c.get('/api/v1/me',headers={'X-R37-App':'Bearer fake'}).status_code==403
        assert c.get('/api/v1/me?other=1').status_code==404
        assert c.get('/api/v1/me',headers={'Cookie':'session=abc','Authorization':'Bearer user'}).status_code==200
        assert seen[0][2]=={'Accept-Encoding':'identity','X-R37-App':'Bearer user'}
        assert c.post('/api/v1/auth/login',json={'test':1}).status_code==200
        assert len(seen)==2
