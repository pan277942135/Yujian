"""Private Cloud Run adapter. Forward only the app's bearer to the unmodified R31 gateway."""
from scripts.gcp_r31.gateway import app as gateway


async def app(scope, receive, send):
    if scope['type']=='http':
        headers = [(b'authorization' if k == b'x-r37-app' else k, v)
                   for k, v in scope['headers'] if k != b'authorization']
        scope = dict(scope, headers=headers)
    return await gateway(scope,receive,send)
