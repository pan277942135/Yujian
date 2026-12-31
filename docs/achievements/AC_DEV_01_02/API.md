# AC-V1.0-R2.2 隔离 API

仅适用于断外网且只有回环的 PG15 合成实例。默认不改变 app.entry 的 OpenAPI。实验需 AC_ISOLATED=1、AC_API=1、AC_WORKER=1 和 AC_LAB_DIRECTORY 核对临时 data_directory，数据库名称 ac_lab，仅允许 127.0.0.1 明确端口。由 scripts/ac_pg15.py 初始化、隔离执行、销毁。测试依赖替换存储、模拟已核验游客绑定，未部署认证或存储新服务。app.achievements.api.laboratory_router(engine) 挂入隔离 FastAPI 后以 app.openapi() 读取完整请求模式，现有鉴权不变。所有请求位于 /api/v1。保留原字段。先核 catches/capabilities 的 achievements.rules，未知版本停发扩展。

## 保存及修改

POST /catches 仍需原媒体和鱼种字段。以下为可追加的合成示例。

```json
{
  "op_id":"o5","origin":"LIVE","installation_id":"deviceA",
  "length_cm":"49.999999","weight_kg":"0.499999999",
  "evidence":{"species_key":"topmouth_culter","species_state":"CONFIRMED",
    "local_day":"2026-05-17","precision":"DAY","time_confirmed":true,
    "water_id":"w1","city_code":"c1","confirmed":["water_id","city_code"]}
}
```

正式字段有省略、显式 null 和实值三种状态。尺寸建议传十进制字符串，量化为厘米和克最多六位小数。全长最多 1000 cm，体重最多 1000 kg。MINUTE 与 SECOND 分别要求 HH:MM、HH:MM:SS，同日排序还需可比较的 offset_min。认证服务器保存日和手账开页日按 Asia/Shanghai，钓获日仅取确认值。BACKFILL、IMPORT、旧端均静默。IMPORT 必须有服务端已核验的 owner/import_id/source 绑定，source 即原 client_record_id。新建响应保留 catch_id、saved、catch 并增加 revision、commit_seq、group_id、achievement_state。

PATCH /catches/{id} 示例为 `{"op_id":"edit1","base_revision":1,"changed_fields":{"weight_kg":null}}`。换种同传 species_id 和 species_name。DELETE /catches/{id} 保持 204，旧端可无体，带版本时与 POST /catches/{id}/restore 共用 `{"op_id":"op2","base_revision":2}` 格式。实验撤销期 7 天，需原媒体仍匹配。所有操作键同档唯一，异载荷 409，版本冲突 409，未授权 401，跨档 404，游标或撤销过期 410，非法字段 422。

## 同步及消费

- GET /achievements/snapshot 可传 limit。续页用同一 snapshot_id 和 next_offset 指定 offset。complete=true 后保存 cursor。GET /achievements/changes 传 cursor、limit，按 batches 顺序将完整结果与 next_cursor 一起提交。410 换快照。删除尚未追平时返回 409 DELETION_PROCESSING，避免返回旧图来源。
- GET /achievements/groups/{id} 按保存回执查询。POST 同一路径加 /claim 传 `{"consumption_id":"play5","installation_id":"deviceA"}`，只有原会话原设备在 15 秒内首次授权的 granted=true 可播。/seen 独立 POST，无体。手账主动进入 POST /achievements/journal-open 传 `{"op_id":"open1"}`。
- PUT /achievements/representative 传 `{"op_id":"p1","slot_key":"E05","variant_key":"grass_carp","profile_revision":0}`。取消时 slot_key 和 variant_key 均为 null。未解锁外观、组合图和中性回退不准佩戴。
