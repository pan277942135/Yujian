"""Read-only smoke test inside the candidate image without creating a browser session."""

import sys, json
from collections import Counter

sys.path.insert(0, "/srv")
from web import main
from google.cloud import storage
from google.oauth2.credentials import Credentials
from google.cloud.sql.connector import Connector, IPTypes
from sqlalchemy import create_engine

data = json.load(sys.stdin)
creds = Credentials(data["access"])
p = "project-9ed80efd-dc7c-4960-b6b"
bucket = storage.Client(project=p, credentials=creds).bucket(p + "-r3-media")
main.reader.bucket = lambda: bucket
with Connector(credentials=creds, refresh_strategy="LAZY") as c:
    db = create_engine(
        "postgresql+pg8000://",
        creator=lambda: c.connect(
            p + ":asia-east1:yujian-r3",
            "pg8000",
            user="r32_reader",
            password=data["pw"],
            db="yujian_r3",
            ip_type=IPTypes.PRIVATE,
        ),
    )
    main.reader.db = lambda: db
    rows = main.slot_inventory()["items"]
    print(Counter(x["state"] for x in rows))
    assert len(rows) == len({(x["id"], x["role"]) for x in rows}) == 120
    assert len(main.slot_inventory("grass_carp")["items"]) == 6
    db.dispose()
