"""Materialise only explicit synthetic acceptance records. Never write Legacy datasets."""

import csv, io, json, os, tempfile
from PIL import Image
from .domain import QUERY, public, one, uid
from .storage import sha, dump, target
from .geometry import SLOTS, require


def preflight(db, actor, b):
    name = b.get("name")
    kind = b.get("kind")
    batch = b.get("batch_id")
    require(
        type(name) == str
        and 1 <= len(name.strip()) <= 80
        and kind in ("partial", "complete"),
        "请填写版本和集合类型",
    )
    records = []
    issues = []
    if db.execute(
        """select 1 from fp_assignment a join fp_batch b on b.id=a.batch
        where b.owner=? and b.mode='blind' and (?='' or b.id=?)
        and not exists(select 1 from fp_case c where c.batch=b.id and c.instance=a.instance and c.state='adjudicated') limit 1""",
        (actor, batch or "", batch or ""),
    ).fetchone():
        issues.append("双标未完成裁决")
    groups = set()
    for r in db.execute(
        QUERY
        + " and (a.actor=? or c.state='adjudicated') and (?='' or a.batch=?) order by i.id,a.id",
        (actor, batch or "", batch or ""),
    ):
        item = public(r)
        if r["batch_mode"] == "blind" and r["chosen"] != r["assignment_id"]:
            if not r["chosen"]:
                issues.append("双标未完成裁决")
            continue
        if item["stale"] or r["status"] != (
            "six_reviewed" if kind == "complete" else "partial"
        ):
            continue
        if r["group_key"] in groups:
            issues.append("重复组")
            continue
        groups.add(r["group_key"])
        data = json.loads(r["data"])
        if kind == "complete" and not data["complete"]:
            issues.append("六点不完整")
            continue
        image = one(db, "select media from fp_source where id=?", r["source_id"])[
            "media"
        ]
        try:
            Image.open(io.BytesIO(image)).verify()
        except (OSError, ValueError):
            issues.append("图像不可读")
            continue
        pts = [p if p and p["reviewed"] else None for p in data["points"]]
        if not any(p and p["v"] for p in pts):
            issues.append("缺少有效点")
            continue
        record = dict(
            schema="fishpose.k1.d1.review.v1",
            synthetic=True,
            frame="upright_normalized_xy",
            order=SLOTS,
            points=pts,
            unreviewed=[p is None for p in pts],
            missing=[bool(p and not p["v"]) for p in pts],
            assistance=r["origin"],
            decision=r["case_state"],
            actor=r["actor"],
            sha256=sha(image),
            kind=kind,
        )
        for k in [
            "id",
            "assignment_id",
            "source",
            "revision",
            "instance_version",
            "mask_version",
            "prediction_id",
            "split",
            "species",
            "group_key",
            "permission",
            "bbox",
            "width",
            "height",
        ]:
            record[k] = item[k]
        records.append(record)
    if not records:
        issues.append("没有符合要求的人工版本")
    return dict(
        count=len(records),
        issues=sorted(set(issues)),
        digest=sha(dump([name, kind, batch, records]).encode()),
    ), records


def freeze(db, actor, b):
    view, records = preflight(db, actor, b)
    require(
        b.get("confirm") is True
        and view["digest"] == b.get("digest")
        and not view["issues"],
        "预检已变化或有阻塞项",
        409,
    )
    did = uid()
    db.execute(
        "insert into fp_dataset(id,name,kind,actor,digest) values(?,?,?,?,?)",
        (did, b["name"], b["kind"], actor, view["digest"]),
    )
    for r in records:
        db.execute(
            "insert into fp_member(dataset,instance,assignment,revision,record) values(?,?,?,?,?)",
            (did, r["id"], r["assignment_id"], r["revision"], dump(r)),
        )
    return dict(id=did, **view)


def records(db, actor, did):
    one(db, "select id from fp_dataset where id=? and actor=?", did, actor)
    rows = []
    for x in db.execute(
        "select * from fp_member where dataset=? order by instance", (did,)
    ):
        rec = json.loads(x["record"])
        r = one(db, QUERY + " and a.id=?", x["assignment"])
        require(
            r["instance_version"] == rec["instance_version"]
            and r["mask_version"] == rec["mask_version"]
            and r["group_key"] == rec["group_key"]
            and r["split"] == rec["split"],
            "来源已变化",
            409,
        )
        rows.append(rec)
    require(rows, "无有效版本", 409)
    return rows


def encode(rows, fmt):
    if fmt == "jsonl":
        return "".join(dump(r) + "\n" for r in rows).encode()
    if fmt == "csv":
        stream = io.StringIO()
        w = csv.writer(stream)
        w.writerow(
            [
                "synthetic",
                "split",
                "kind",
                "species",
                "revision",
                "reviewed",
                "visible",
                "missing",
            ]
        )
        for r in rows:
            w.writerow(
                [
                    True,
                    r["split"],
                    r["kind"],
                    r["species"],
                    r["revision"],
                    9 - sum(r["unreviewed"]),
                    sum(bool(p and p["v"] == 2) for p in r["points"]),
                    sum(r["missing"]),
                ]
            )
        return stream.getvalue().encode("utf-8-sig")
    require(fmt == "coco", "未知格式")
    out = dict(
        images=[],
        annotations=[],
        categories=[dict(id=1, name="fish", keypoints=SLOTS, skeleton=[])],
    )
    for i, r in enumerate(rows, 1):
        w, h = r["width"], r["height"]
        out["images"].append(dict(id=i, width=w, height=h, file_name=r["id"] + ".png"))
        k = []
        for p in r["points"]:
            k.extend([p["x"] * w, p["y"] * h, p["v"]] if p and p["v"] else [0, 0, 0])
        box = [a * b for a, b in zip(r["bbox"], [w, h, w, h])]
        out["annotations"].append(
            dict(
                id=i,
                image_id=i,
                category_id=1,
                bbox=box,
                area=box[2] * box[3],
                iscrowd=0,
                keypoints=k,
                num_keypoints=sum(v > 0 for v in k[2::3]),
                fishpose=r,
            )
        )
    return dump(out).encode()


def export(db, actor, b):
    did = b.get("dataset_id")
    fmt = b.get("format")
    data = encode(records(db, actor, did), fmt)
    folder = target().parent / "exports"
    folder.mkdir(mode=0o700, exist_ok=True)
    require(not folder.is_symlink(), "不允许外部引用")
    eid = uid()
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            db.execute(
                "insert into fp_export(id,dataset,actor,format,digest) values(?,?,?,?,?)",
                (eid, did, actor, fmt, sha(data)),
            )
            os.replace(tmp.name, folder / eid)
        finally:
            if os.path.exists(tmp.name):
                os.unlink(tmp.name)
    return dict(id=eid, sha256=sha(data))
