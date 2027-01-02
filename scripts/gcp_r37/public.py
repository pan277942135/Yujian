"""Reissue a delivery receipt only after live identity, traffic, boundary and source checks."""
from pathlib import Path
import json
import os
import sys
from scripts.gcp_r31 import ops
sys.path.insert(0,'docs/backend/gcp-r31')
from mobile_probe import Client, check

root=Path(os.environ['E'])
ops.s.update(json.loads((root.parent/'gcp-r31/20261231T085800Z/checkpoint.json').read_text()))
revision,url=ops.verify_service()
ops.require(ops.s['source']==ops.build_tag()[1],'source drift')
ops.require(ops.public(ops.policy(ops.SERVICE)),'gateway not public')
ops.require(not ops.public(ops.policy(ops.OLD)),'upstream public')
with Client(url) as client:
    check(client)
ops.record('mobile.json',dict(project=ops.P,service=ops.SERVICE,url=url,revision=revision,
           image_digest=ops.s['image'].split('@')[1],backend_sha=ops.s['backend_sha'],public_verified=True))
