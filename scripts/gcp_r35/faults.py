"""Use only with the disposable R33 writer database and mock object store."""

import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

sys.path.insert(0, "/tools")
from fixture_write import admin, call, png, store, text, HTTPException
from core import Slot
from probes import reject

key = dict(species_id="demo", role="GEAR")


def history():
    return call("history", key)


def intent(target=""):
    return dict(
        **key,
        expected=history()["expected"],
        reason="synthetic",
        target=target,
        request_id=str(uuid.uuid4()),
        mime="image/png" if not target else "",
    )


def committed(request):
    with admin.begin() as db:
        return db.execute(
            text("select count(*) from r33.events where id=:id"), dict(id=request)
        ).scalar()


before = history()
first = intent()
with patch.object(Slot, "activate", side_effect=RuntimeError("precommit")):
    draft = call("upload", first, png("purple"))
    publish = intent(draft["id"])
    try:
        call("publish", publish)
    except RuntimeError:
        pass
    else:
        raise AssertionError()
    assert not committed(publish["request_id"])
    assert history()["expected"] == before["expected"]
    reject(lambda: call("upload", intent(), png("pink")), 409)


def change(body):
    try:
        return call("publish", body)["state"]
    except HTTPException as err:
        return err.status_code


attempts = [publish, intent(draft["id"])]
with ThreadPoolExecutor(2) as pool:
    results = list(pool.map(change, attempts))
assert set(results) == {"ACTIVE", 409}
winner = attempts[results.index("ACTIVE")]
assert committed(winner["request_id"]) == 1
assert history()["description"] == before["description"]
# A caller that lost its response reuses the identical request.
assert call("publish", winner)["state"] == "ACTIVE"
assert committed(winner["request_id"]) == 1
reject(lambda: call("publish", dict(winner, reason="changed")), 409)
restore = intent(winner["request_id"])
obj = "fish-assets/demo/cards/gear.webp"
old = store.pop(obj)
try:
    call("restore", restore)
except Exception:
    assert not committed(restore["request_id"])
else:
    raise AssertionError()
store[obj] = old
with admin.begin() as db:
    db.execute(
        text(
            "update fish_cards set description='changed' where status='ACTIVE' and species_id='demo' and card_type='GEAR'"
        )
    )
reject(lambda: call("restore", intent(winner["request_id"])), 409)
with admin.begin() as db:
    db.execute(
        text(
            "update fish_cards set description=:d where status='ACTIVE' and species_id='demo' and card_type='GEAR'"
        ),
        dict(d=before["description"]),
    )
original = Slot.current


def fail_readback(self, *args):
    if committed(restore["request_id"]):
        raise TimeoutError("postcommit")
    return original(self, *args)


with patch.object(Slot, "current", fail_readback):
    assert call("restore", restore)["state"] == "FAILED_AFTER_COMMIT"
assert committed(restore["request_id"]) == 1
assert history()["locked"] and history()["current"] == before["current"]
reject(lambda: call("upload", intent(), png("orange")), 409)
print(
    "Precommit rollback, parallel publish, lost response replay, missing object, copy mismatch and readback lock passed"
)
