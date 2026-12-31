"""Compare the shipped overview function against independent SQL in one PG snapshot."""

import json
import sys

sys.path.insert(0, "/srv")
import reader
from google.oauth2.credentials import Credentials
from google.cloud.sql.connector import Connector, IPTypes
from sqlalchemy import create_engine, text


def main():
    inputs = json.load(sys.stdin)
    with Connector(
        credentials=Credentials(inputs["access"]), refresh_strategy="LAZY"
    ) as connector:
        engine = create_engine(
            "postgresql+pg8000://",
            pool_size=1,
            max_overflow=0,
            creator=lambda: connector.connect(
                inputs["instance"],
                "pg8000",
                user="r32_reader",
                password=inputs["pw"],
                db="yujian_r3",
                ip_type=IPTypes.PRIVATE,
            ),
        )
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "set transaction isolation level repeatable read read only"
            )

            def query(sql, **kwargs):
                return [dict(r) for r in conn.execute(text(sql), kwargs).mappings()]

            reader.query = query
            result = reader.overview()
            sql = dict(
                users="select count(id) from users",
                catches="select count(id) from fish_catches where deleted_at is null",
                species="select count(id) from fish_species where status='ACTIVE' and id in (select species_key from species_catalog)",
            )
            expected = {k: conn.exec_driver_sql(v).scalar() for k, v in sql.items()}
            assert all(result[k] == v for k, v in expected.items())
            slots = sum(r["active_slots"] for r in reader.species(0, 100)["items"])
            assert slots == result["active_slots"]
            coverage = {"missing": 0, "unresolved": 0, "present": 0}
            for r in query(
                reader.effective
                + "select * from live where species_id in (select s.id "
                + reader.species_sql
                + ")"
            ):
                k = (
                    r["obj"]
                    if r["ref"].isdigit()
                    else reader.legacy_key(r["obj"], r["species_id"])
                )
                entry = inputs["objects"].get(reader.fingerprint(k)[:12]) if k else None
                coverage[
                    (
                        "present"
                        if entry in ("存在", "已恢复")
                        else "missing" if entry == "当前生效缺失" else "unresolved"
                    )
                ] += 1
            print(
                json.dumps(
                    dict(
                        expected,
                        coverage=coverage,
                        active_slots=slots,
                        connections=conn.exec_driver_sql(
                            "select count(*) from pg_stat_activity where usename=current_user"
                        ).scalar(),
                    )
                )
            )
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.exit(type(e).__name__)
