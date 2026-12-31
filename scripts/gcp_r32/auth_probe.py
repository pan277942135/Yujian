"""Offline signed-token checks with fresh ephemeral test keys."""

import sys, time, os
from types import SimpleNamespace
from cryptography.hazmat.primitives.asymmetric import rsa

sys.path.insert(0, "/srv")
import reader, jwt

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
reader.keys = SimpleNamespace(
    get_signing_key_from_jwt=lambda token: SimpleNamespace(key=key.public_key())
)
os.environ.update(OWNER="fixture@example.invalid", OWNER_SUB="fixture")
claims = dict(
    email_verified=True,
    email=os.environ["OWNER"],
    sub="fixture",
    aud=reader.aud,
    iss="https://accounts.google.com",
    iat=int(time.time()),
    exp=int(time.time()) + 90,
)


def accepted(token):
    try:
        return reader.identity(
            SimpleNamespace(
                headers={
                    "x-r32-identity": token,
                    "x-goog-authenticated-user-email": os.environ["OWNER"],
                }
            )
        )
    except jwt.InvalidTokenError:
        return False


def sign(d):
    return jwt.encode(d, key, algorithm="RS256")


assert accepted(sign(claims))
for delta in [
    dict(exp=1),
    dict(aud="other"),
    dict(iss="other"),
    dict(sub="other"),
    dict(email_verified=False),
    dict(email="other"),
]:
    assert not accepted(sign(claims | delta))
assert not accepted("mobile")
assert not accepted(
    jwt.encode(
        claims,
        rsa.generate_private_key(public_exponent=65537, key_size=2048),
        algorithm="RS256",
    )
)
del os.environ["OWNER_SUB"]
try:
    accepted(sign(claims))
except KeyError:
    pass
else:
    raise AssertionError()
print("signed identity checks passed")
