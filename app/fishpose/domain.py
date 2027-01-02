"""Review operations with immutable predictions and per-assignment revisions."""

import io, json, uuid, time
from PIL import Image, ImageDraw
from . import engine, solo
from .storage import dump, sha
from .geometry import require, points, geometry, classify, disagreements, unit


def uid():
    return uuid.uuid4().hex


def one(db, sql, *args):
    row = db.execute(sql, args).fetchone()
    require(row is not None, "记录不存在或无权访问", 404)
    return dict(row)


def png(im, thumb=False):
    out = io.BytesIO()
    if thumb:
        im = im.copy()
        im.thumbnail((384, 320))
    im.save(out, "PNG")
    return out.getvalue()


def prediction(db, i, v, m, result, elapsed):
    db.execute(
        "insert into fp_prediction(id,instance,version,mask,build,result,elapsed) values(?,?,?,?,?,?,?)",
        (uid(), i, v, m, engine.build_digest(), dump(result), elapsed),
    )


def seed(db, n=48, actor="local"):
    require(1 <= n <= 60, "夹具数量越界")
    if db.execute("select 1 from fp_snapshot").fetchone():
        return
    db.execute("insert into fp_snapshot(id,mode) values('synthetic-v1','fixture')")
    db.execute(
        "insert into fp_batch(id,name,mode,owner,seed) values('demo','合成练习','review',?,'k1')",
        (actor,),
    )
    cache = {}
    for j in range(n):
        raw, body = engine.fixture(j)
        # Individual colour backgrounds keep the source distinct without altering the mask.
        bg = Image.new(
            "RGB",
            raw.size,
            ((j * 13) % 56 + 185, (j * 19) % 39 + 200, (j * 31) % 46 + 200),
        )
        if j // 6 % 4 == 1:
            bg = Image.new("RGB", raw.size, (20 + j, 50 + j, 70))
        bg.paste(body, (0, 0), body.getchannel("A"))
        multi = j % 12 == 11
        if multi:
            small = engine.fixture(0)[1].resize((256, 220))
            bg.paste(small, (0, -20), small.getchannel("A"))
        i = "demo-%03d" % (j + 1)
        scene = (
            "多鱼"
            if multi
            else ["横持", "竖提", "斜置", "倒置", "截尾", "低证据"][j % 6]
        )
        db.execute(
            "insert into fp_source(id,snapshot,group_key,split,species,scene,permission,withdrawn,width,height,media,thumb) values(?, 'synthetic-v1',?, 'train',?,?,'fixture',0,?,?,?,?)",
            (
                i,
                i,
                ["鳜鱼", "鲫鱼", "草鱼", "鲤鱼"][(j + j // 6) % 4],
                scene,
                *bg.size,
                png(bg),
                png(bg, True),
            ),
        )
        l, t, r, b = body.getchannel("A").getbbox()
        box = [l / bg.width, t / bg.height, (r - l) / bg.width, (b - t) / bg.height]
        db.execute(
            "insert into fp_instance(id,source,bbox,version,edge,multi,target) values(?,?,?,1,?,?,?)",
            (i, i, dump(box), int(j % 6 == 4), int(multi), "primary"),
        )
        db.execute(
            "insert into fp_mask(instance,version,parent,actor,strokes,data,thumb,origin) values(?,1,NULL,'fixture','[]',?,?,'synthetic')",
            (i, png(body), png(body, True)),
        )
        db.execute(
            "insert into fp_assignment(id,batch,instance,actor) values(?,'demo',?,?)",
            ("a-" + i, i, actor),
        )
        if j % 6 not in cache:
            start = time.monotonic()
            try:
                cache[j % 6] = (engine.predict(body), time.monotonic() - start)
            except (RuntimeError, ValueError):
                cache[j % 6] = None
        if cache[j % 6]:
            prediction(db, i, 1, 1, *cache[j % 6])


QUERY = """select i.id,i.source as source_id,i.bbox,i.version instance_version,i.edge,i.multi,
 s.snapshot source,s.species,s.scene,s.split,s.width,s.height,s.group_key,s.permission,
 a.id assignment_id,a.batch,a.actor,a.status,a.revision,b.mode batch_mode,
 w.state job_state,w.reason job_reason,m.version mask_version,m.origin,p.id prediction_id,p.result,p.build,r.data,r.reason,
 r.mask old_mask,r.instance_version old_version,r.prediction old_prediction,
 c.state case_state,c.diffs,c.chosen
 from fp_assignment a join fp_instance i on a.instance=i.id join fp_source s on s.id=i.source
 join fp_snapshot z on z.id=s.snapshot join fp_batch b on b.id=a.batch
 left join fp_work w on w.instance=i.id
 left join fp_case c on c.batch=b.id and c.instance=i.id
 left join fp_mask m on m.instance=i.id and m.version=(select max(version) from fp_mask where instance=i.id)
 left join fp_prediction p on p.rowid=(select max(rowid) from fp_prediction where instance=i.id and version=i.version and mask=m.version)
 left join fp_revision r on r.assignment=a.id and r.rev=a.revision
 where s.withdrawn=0 and s.split='train' and ((s.permission='fixture' and z.mode='fixture' and fp_real()=0)
 or (s.permission='pose' and z.mode='approved_readonly' and fp_real()=1 and b.mode='review' and b.id='pilot'
 and exists(select 1 from fp_grant g where g.source=s.id and fp_allowed(g.ref,g.version,a.actor)=1))) """


def lookup(db, actor, aid):
    return one(db, QUERY + " and a.id=? and a.actor=?", aid, actor)


def side(row):
    x, y, w, h = json.loads(row["bbox"])
    return max(w * row["width"], h * row["height"])


def safe(row, pred):
    return bool(
        row["batch_mode"] == "review"
        and row["status"] == "pending"
        and not row["multi"]
        and not row["edge"]
        and (
            (row["permission"] == "fixture" and row["origin"] == "synthetic")
            or (row["permission"] == "pose" and row["origin"] == "magictouch")
        )
        and row["scene"]
        in ("横持", "竖提", "斜置", "倒置", "横持或平放", "斜置弯体透视")
        and pred
        and pred["route"] == "TURN"
        and pred["turn"] is not None
        and not pred["risks"]
        and not pred["edges"]
        and pred["retention"] >= 0.92
        and geometry(pred["points"], row["width"], row["height"], side(row))["turn"]
        is not None
    )


def public(row):
    item = dict(row)
    blind = item["batch_mode"] == "blind" and not item["case_state"]
    pred = (
        json.loads(item["result"])
        if item["result"] and not blind and item["build"] == engine.build_digest()
        else None
    )
    if not pred:
        item["prediction_id"] = None
    data = json.loads(item["data"] or "{}")
    stale = bool(
        data
        and (
            item["old_version"] != item["instance_version"]
            or item["old_mask"] != item["mask_version"]
            or (
                item["old_prediction"]
                and item["old_prediction"] != item["prediction_id"]
            )
        )
    )
    base = "/api/legacy/fishpose/media/" + item["assignment_id"]
    item.update(
        thumb=base + "?variant=thumb",
        media=base,
        mask=base + "?variant=mask" if not blind else None,
        mask_thumb=base + "?variant=mask_thumb" if not blind else None,
        points=data.get("points", [None] * 9),
        complete=bool(data.get("complete")) and not stale,
        mode=data.get("mode", "three"),
        prediction=pred,
        safe=safe(item, pred),
        blind=blind,
        bbox=json.loads(item["bbox"]),
        stale=stale,
        status="stale" if stale else item["case_state"] or item["status"],
        diffs=json.loads(item["diffs"] or "[]"),
        reason=item["reason"] or "",
    )
    if item["origin"] == "confirmed_box":
        item["confirmed_box_only"] = True
        item["individual_ready"] = safe(dict(row, origin="magictouch"), pred)
    solo.decorate(item, data)
    for k in (
        "data",
        "result",
        "build",
        "old_mask",
        "old_version",
        "old_prediction",
        "actor",
        "chosen",
        "source_id",
        "origin",
    ):
        item.pop(k)
    return item


def check(row, body):
    item = public(row)
    for k in ("instance_version", "mask_version", "prediction_id", "base_revision"):
        expect = item["revision" if k == "base_revision" else k]
        require(
            k in body and type(body[k]) == type(expect) and body[k] == expect,
            "版本已更新，请刷新核对",
            409,
        )
    require(not row["case_state"], "已封存，仅可裁决", 409)
    return item


def revise(db, actor, aid, body, key, undo=None):
    row = lookup(db, actor, aid)
    item = check(row, body)
    if row["batch_mode"] == "blind":
        require(row["status"] in ("pending", "draft", "hold"), "盲标已封存", 409)
    action = body.get("action")
    reason = body.get("reason") or ""
    require(isinstance(reason, str) and len(reason) <= 500, "原因过长")
    previous = None
    if item.get("solo") and action == "undo_last":
        require(
            row["status"]
            in ("direction_reviewed", "six_reviewed", "partial", "excluded", "hold")
            and not item["stale"],
            "没有可撤销的版本",
            409,
        )
        previous = (
            one(
                db,
                "select * from fp_revision where assignment=? and rev=?",
                aid,
                row["revision"] - 1,
            )
            if row["revision"] > 1
            else {}
        )
        undo = True
        body = dict(body, points=[None] * 9, mode="three")
    ps = points(body.get("points"))
    mode = body.get("mode")
    if item.get("solo") and action in ("confirm_direction", "confirm_six"):
        ps, mode = solo.confirm(item, body, ps)
        action = "submit"
    if undo:
        status, complete, geom = "pending", False, {}
    else:
        status, complete, geom = classify(
            action, mode, ps, reason, row["width"], row["height"], side(row)
        )
    if (
        item.get("solo")
        and mode == "three"
        and not undo
        and status == "direction_reviewed"
    ):
        ps[3:] = item["points"][3:]
    rev = row["revision"] + 1
    data = dict(mode=mode, action=action, points=ps, complete=complete, geometry=geom)
    if item.get("solo"):
        solo.receipt(data, item, body)
        data["action"] = body.get("action")
        if previous:
            require(
                previous["mask"] == row["mask_version"]
                and previous["prediction"] == item["prediction_id"],
                "旧版本失效",
                409,
            )
            data = json.loads(previous["data"])
            data["action"] = "undo_last"
            status = previous["status"]
    db.execute(
        "insert into fp_revision(assignment,rev,instance_version,mask,prediction,status,data,actor,reason,request,created) values(?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",
        (
            aid,
            rev,
            row["instance_version"],
            row["mask_version"],
            item["prediction_id"],
            status,
            dump(data),
            actor,
            reason,
            key,
        ),
    )
    db.execute(
        "update fp_assignment set status=?, revision=? where id=?", (status, rev, aid)
    )
    if row["batch_mode"] == "blind":
        sealed = db.execute(
            """select r.data from fp_assignment a join fp_revision r on r.assignment=a.id and r.rev=a.revision
   where batch=? and instance=? and a.status in ('direction_reviewed','partial','six_reviewed','excluded')""",
            (row["batch"], row["id"]),
        ).fetchall()
        if len(sealed) == 2:
            a, b = [json.loads(x[0]) for x in sealed]
            diffs = disagreements(a, b, row["width"], row["height"], side(row))
            if a["action"] != b["action"]:
                diffs.append("结论不一致")
            db.execute(
                "insert into fp_case(batch,instance,state,diffs) values(?,?,'disputed',?)",
                (row["batch"], row["id"], dump(diffs)),
            )
    return public(lookup(db, actor, aid))


def mask_edit(db, actor, row, body):
    require(row["batch_mode"] == "review", "盲态不能修改分离", 403)
    require(row["mask_version"] == body.get("mask_version"), "蒙版已更新", 409)
    strokes = body.get("strokes")
    require(isinstance(strokes, list) and 0 < len(strokes) <= 2000, "需要修正笔迹")
    if solo.real():
        from .pilot import original

        base = original(db, row).convert("RGBA")
    else:
        raw = one(db, "select media from fp_source where id=?", row["source_id"])
        base = Image.open(io.BytesIO(raw["media"])).convert("RGBA")
    parent = (
        one(
            db,
            "select data from fp_mask where instance=? and version=?",
            row["id"],
            row["mask_version"],
        )
        if row["mask_version"]
        else None
    )
    alpha = (
        Image.open(io.BytesIO(parent["data"])).getchannel("A")
        if parent
        else Image.new("L", base.size)
    )
    draw = ImageDraw.Draw(alpha)
    for s in strokes:
        require(
            type(s) == dict
            and all(unit(s.get(k)) for k in ("x", "y", "radius"))
            and 0 < s["radius"] <= 0.25
            and type(s["erase"]) == bool,
            "无效笔迹",
        )
        x, y, r = (
            s["x"] * alpha.width,
            s["y"] * alpha.height,
            s["radius"] * max(alpha.size),
        )
        draw.ellipse([x - r, y - r, x + r, y + r], fill=0 if s["erase"] else 255)
    base.putalpha(alpha)
    db.execute(
        "insert into fp_mask(instance,version,parent,actor,strokes,data,thumb,origin) values(?,?,?,?,?,?,?,'assisted')",
        (
            row["id"],
            (row["mask_version"] or 0) + 1,
            row["mask_version"],
            actor,
            dump(strokes),
            png(base),
            png(base, True),
        ),
    )
    return public(lookup(db, actor, row["assignment_id"]))
