# V1.2 验收 · 未部署

2026-12-26 08:47 UTC，GCP Ubuntu 24.04，Chromium 161.0.8219.4 单 worker，Node 22.22，Nginx 1.24。代码版本见交付目录 V12/commit.txt。证据均相对 ~/yujian-admin/delivery/V12。未获得已验证的受限部署身份。无生产后台、证书、数据库或对象写操作。

编号 | 状态 | 目标及实测 | 证据
---|---|---|---
A01 | FAIL | 固定入口在正常信任链下被 Chromium 拒绝，自签且无 IP SAN，未见登录页 | external.log、tls.log
A02 | NOT_RUN | 未进入公司或蜂窝网络，COMPANY_NETWORK_PENDING | 本表
A03 | BLOCKED | 无真实身份提供方，深链在未配置时拒绝 | regression.log
A04 | BLOCKED | 仅本地角色守卫、错误映射和旧隔离拒绝验证，无 Java 权限实测 | regression.log
A05 | BLOCKED | 公开诊断草鱼六槽与鳙鱼一槽，无法比较管理端与持久层 | readback.log、public-media.log
A06 | BLOCKED | 前端三格式、异常与静态 WebP 复验通过，完整 Java 文件检查未验 | first.log、regression.log
A07 | BLOCKED | 无真实 Java 隔离身份、独立数据或存储 | 本表
A08 | BLOCKED | 本地模拟冲突及回读故障通过，未测真实服务 | regression.log
A09 | NOT_RUN | Java 重启及跨会话缓存待测 | 本表
A10 | NOT_RUN | 缺专用生产验收记录和素材，禁止改真实草鱼 | 本表
A11 | NOT_RUN | APP_PENDING，未操作 Android | 本表
A12 | BLOCKED | 隔离路由通过，外网 TLS 未通过 | regression.log、tls.log
A13 | BLOCKED | 隔离 Nginx A/B/A 通过，真实签发、续签、重载及恢复未验 | regression.log、stage.log
A14 | BLOCKED | 本地 54 项通过，线上版本未部署 | regression.log、commit.txt

## 回归

npm ci 后运行 npm run verify:v12。旧矩阵 36，旧补充 2，新增 13 个 Node 测试与 3 个浏览器场景，共 54。首次 V09 暴露 WebP FourCC 偏移，修正后增加动画和静态 WebP 浏览器检查。附加离线解析、临时发布目录检查和外部连接诊断不计入自动化总数。未取得 Java 操作 ID 或生产发布后和恢复后摘要。公开媒体诊断基线不计入生产发布通过。

旧编号 | 本轮状态与日志摘录
---|---
T01 | PASS ok 1 - T01 empty
T02 | PASS ok 2 - T02 twenty
T03 | PASS ok 3 - T03 paging unique filter
T04 | PASS ok 4 - T04 no fallback
T05 | PASS ok 5 - T05 ecology
T06 | PASS ok 6 - T06 conflict and unknown
T07 | PASS ✓   4 tests/ui.spec.ts:94:3 › T07 cover only (3.2s)
T08 | PASS ✓   5 tests/ui.spec.ts:94:3 › T08 ecology only (1.1s)
T09 | PASS ✓   6 tests/ui.spec.ts:129:1 › T09 card sequence (1.3s)
T10 | PASS ✓   7 tests/ui.spec.ts:143:1 › T10 drop (495ms)
T11 | PASS ✓   8 tests/ui.spec.ts:158:1 › T11 cancel reselect (699ms)
T12 | PASS ✓   9 tests/ui.spec.ts:165:1 › T12 transparent portrait optimized (2.1s)
T13 | PASS ✓  10 tests/ui.spec.ts:192:3 › T13 invalid file (478ms)
T14 | PASS ✓  11 tests/ui.spec.ts:192:3 › T14 invalid file (1.2s)
T15 | PASS ✓  12 tests/ui.spec.ts:192:3 › T15 invalid file (2.4s)
T16 | PASS ✓  13 tests/ui.spec.ts:209:1 › T16 unauthorized (340ms)
T17 | PASS ✓  14 tests/ui.spec.ts:221:1 › T17 expired on write (514ms)
T18 | PASS ✓  15 tests/ui.spec.ts:228:1 › T18 missing grants (431ms)
T19 | PASS ✓  16 tests/ui.spec.ts:240:1 › T19 offline retry (1.1s)
T20 | PASS ✓  17 tests/ui.spec.ts:251:1 › T20 late media and switch (934ms)
T21 | PASS ✓  18 tests/ui.spec.ts:263:1 › T21 double click (722ms)
T22 | PASS ✓  19 tests/ui.spec.ts:283:3 › T22 版本冲突 (1.4s)
T23 | PASS ✓  20 tests/ui.spec.ts:283:3 › T23 结果未知 (9.0s)
T24 | PASS ✓  21 tests/ui.spec.ts:283:3 › T24 绑定待处理 (678ms)
T25 | PASS ✓  22 tests/ui.spec.ts:283:3 › T25 回读失败 (672ms)
T26 | PASS ✓  23 tests/ui.spec.ts:283:3 › T26 媒体摘要不一致 (806ms)
T27 | PASS ✓  24 tests/ui.spec.ts:314:1 › T27 restore (977ms)
T28 | PASS ✓  25 tests/ui.spec.ts:329:1 › T28 deep refresh (463ms)
T29 | PASS ✓  26 tests/ui.spec.ts:334:1 › T29 preserve filter focus (533ms)
T30 | PASS ✓  27 tests/ui.spec.ts:342:1 › T30 viewports keyboard (5.4s)
T31 | PASS ✓  28 tests/ui.spec.ts:385:1 › T31 dist scan (65ms)
T32 | PASS ✓  29 tests/ui.spec.ts:391:1 › T32 reject cross origin (69ms)
T33 | PASS ✓  30 tests/ui.spec.ts:400:1 › T33 resources errors (1.1s)
T34 | PASS T34 PASS
T35 | PASS T35 PASS
T36 | PASS T36 PASS
