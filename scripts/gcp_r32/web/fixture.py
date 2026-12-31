"""Use only with the loopback test container. No cloud connections."""

import os, sys, datetime, copy, json

sys.path.insert(0, "/srv")
from web import main as web
import uvicorn
from fastapi import Request

os.environ.update(OWNER_SUB="test", OWNER="test@example.invalid", MEDIA_SUB="test")


class Object:
    def __init__(self, metadata):
        self.metadata = metadata
        self.metageneration = 1
        self.generation = 1
        self.updated = datetime.datetime.now(datetime.timezone.utc)

    def patch(self, if_generation_match, if_metageneration_match, **kw):
        assert if_metageneration_match == reg.metageneration
        reg.metadata = self.metadata
        reg.metageneration += 1


reg = Object(
    {
        "registry": json.dumps(
            dict(subject=web.hash_text("test"), keys={}, used=0, epoch=0)
        )
    }
)
approval = Object({"approve": "pending"})
web.load = lambda name: copy.deepcopy(reg if name == web.REGISTRY else approval)
web.reader.one = lambda *args, **kw: {"users": 15}


@web.app.post("/test/approve")
def approve(body: dict):
    approval.metageneration += 1
    approval.metadata["approve"] = body["code"]
    return {}


@web.app.post("/test/idle")
def expire():
    for e in web.sessions.values():
        e["idle"] = 0
    return {}


web.app.routes.insert(0, web.app.routes.pop())
web.app.routes.insert(0, web.app.routes.pop())
uvicorn.run(web.app, host="0.0.0.0", port=8183, access_log=False)
