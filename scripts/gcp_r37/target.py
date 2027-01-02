"""Shared deployment and container startup checks. No defaults for storage."""
import json
from pathlib import Path

file = Path(__file__).with_name('targets.json')
target = json.loads((file if file.exists() else Path('docs/backend/gcp-r37/targets.json')).read_text())
instance = ':'.join(target[k] for k in ('project','region','sql'))


def validate(role, env):
    expected = {
        'admin': dict(INSTANCE=instance, BUCKET=target['bucket'],
                      WRITER=f"https://{target['writer']}-{target['number']}.{target['region']}.run.app"),
        'upstream': dict(CLOUD_SQL_CONNECTION_NAME=instance, DB_NAME=target['database'],
                         R3_PROJECT=target['project'], GCS_BUCKET=target['bucket']),
        'writer': dict(INSTANCE=instance, BUCKET=target['bucket'], DB_NAME=target['database']),
    }[role]
    for key, value in expected.items():
        if env.get(key) != value:
            raise RuntimeError(f'{role}: {key} mismatch')
