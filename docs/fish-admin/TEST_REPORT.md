# 隔离测试报告 · 2026-12-26

基线 84f875ab77c097409e5c4b33fc1dba382d775600，受测源码 03d976b78b1d322aa8eb67d0bf7396bfc647baf3。交付提交只追加此报告。Ubuntu 24.04，Node 22.22.0，npm 10.9.4，Playwright 1.66.1，Chromium headless 161.0.8219.4，单 worker，Nginx 1.24.0。未调用 Android 或生产服务。

## 证据与口径

在 fish-admin-web 运行 npm ci，再运行 npm run verify。每行实际结果取自 evidence/regression.log，汇总命令串联执行，任一失败即停止。T01–06 单元，T07–33 Playwright 套件（含构建扫描与 HTTP 检查），T34–36 独立 Nginx。另有动画和 SVG 拒绝、服务端绑定与并发重放两项，不重复计入 36。T16–19、T23–26 包含浏览器故障注入，T22 使用隔离服务两页真实版本竞争。测试期望中的发布和恢复均指本地内存状态。无 Java 测试地址，生产导出权限不足，Java、生产只读和 App 回查均为 NOT_RUN。

- 首轮 26/27，T31 发现生产包存在隔离文字。将标识移到编译期分支、路径限制在开发请求函数，增加路由扫描。专项 T07、08、30、31 通过。见 round1.log、target.log。
- 依赖重装后的格式检查发现 Vue 标签换行差异，重新格式化后通过。见 lint-failure.log。
- 人工复查发现整页截图偶发仅占位，解码等待后仍有一次 1920 截图异常。保留本页已完成缩略图、按实际视口截图、断言首图像素变化。见 before-1920.png 和 overview-*.png。
- workbench.png、compare.png、verified.png、error.png、flow.zip 对应工作台、对照、回读、错误和 T07 操作。production-locked.png 记录静态入口锁定。
- Nginx 日志中的拒绝与超限为预期负向断言。A/B 使用相同站点和不同版本文件。只证明指针切换与 HTTP 版本回读。

最终 npm run verify 退出 0，36/36 隔离场景通过。管理端 T33 开发页面 Resource Timing 采样 23 条、transferSize 共 867576 B，其中缩略图 9 次、编码合计 100268 B，原图 0 次。样例复用且包含开发模块，不外推线上性能。Android 未测。

编号 | 预期 | 实测（见 regression.log，分组退出码均为 0） | 重跑
---|---|---|---
T01 | 空库总数零 | PASS · ok 1 - T01 empty | `npm run test:unit`
T02 | 20 种共 120 槽 | PASS · ok 2 - T02 twenty | `npm run test:unit`
T03 | 去重排序及缺图筛选分页 | PASS · ok 3 - T03 paging unique filter | `npm run test:unit`
T04 | 00 缺失不使用 01 | PASS · ok 4 - T04 no fallback | `npm run test:unit`
T05 | 03_ecology 对应 ECO | PASS · ok 5 - T05 ecology | `npm run test:unit`
T06 | 重复禁绑并保留未知角色 | PASS · ok 6 - T06 conflict and unknown | `npm run test:unit`
T07 | 草鱼仅 00 改变，六图摘要一致 | PASS · ✓   1 tests/ui.spec.ts:94:3 › T07 cover only (3.9s) | `npm run test:e2e -- -g T07`
T08 | 草鱼仅 03 改变，其他槽及顺序一致 | PASS · ✓   2 tests/ui.spec.ts:94:3 › T08 ecology only (1.2s) | `npm run test:e2e -- -g T08`
T09 | 五卡连续切换 URL 对应 | PASS · ✓   3 tests/ui.spec.ts:129:1 › T09 card sequence (1.5s) | `npm run test:e2e -- -g T09`
T10 | 拖入后进入人工核对 | PASS · ✓   4 tests/ui.spec.ts:143:1 › T10 drop (506ms) | `npm run test:e2e -- -g T10`
T11 | 取消后重选有两图 | PASS · ✓   5 tests/ui.spec.ts:158:1 › T11 cancel reselect (932ms) | `npm run test:e2e -- -g T11`
T12 | 透明竖图优化后发布摘要一致 | PASS · ✓   6 tests/ui.spec.ts:165:1 › T12 transparent portrait optimized (2.8s) | `npm run test:e2e -- -g T12`
T13 | 伪扩展拒绝且无写入 | PASS · ✓   7 tests/ui.spec.ts:192:3 › T13 invalid file (660ms) | `npm run test:e2e -- -g T13`
T14 | 损坏 PNG 拒绝后可恢复 | PASS · ✓   8 tests/ui.spec.ts:192:3 › T14 invalid file (1.3s) | `npm run test:e2e -- -g T14`
T15 | 超过 12 MiB 拒绝 | PASS · ✓   9 tests/ui.spec.ts:192:3 › T15 invalid file (2.6s) | `npm run test:e2e -- -g T15`
T16 | 401/403 隐藏错误正文 | PASS · ✓  10 tests/ui.spec.ts:209:1 › T16 unauthorized (537ms) | `npm run test:e2e -- -g T16`
T17 | 写入时失效锁定 | PASS · ✓  11 tests/ui.spec.ts:221:1 › T17 expired on write (717ms) | `npm run test:e2e -- -g T17`
T18 | 缺少审核或发布权限不显示上传 | PASS · ✓  12 tests/ui.spec.ts:228:1 › T18 missing grants (578ms) | `npm run test:e2e -- -g T18`
T19 | 离线后慢请求重试恢复 | PASS · ✓  13 tests/ui.spec.ts:240:1 › T19 offline retry (1.2s) | `npm run test:e2e -- -g T19`
T20 | 切鱼后旧响应与候选不回填 | PASS · ✓  14 tests/ui.spec.ts:251:1 › T20 late media and switch (1.1s) | `npm run test:e2e -- -g T20`
T21 | 双击仅一次上传 | PASS · ✓  15 tests/ui.spec.ts:263:1 › T21 double click (871ms) | `npm run test:e2e -- -g T21`
T22 | 第二页提交后旧版本被拒绝 | PASS · ✓  16 tests/ui.spec.ts:283:3 › T22 版本冲突 (1.6s) | `npm run test:e2e -- -g T22`
T23 | 超时查状态并显示未知，不重发 | PASS · ✓  17 tests/ui.spec.ts:283:3 › T23 结果未知 (9.2s) | `npm run test:e2e -- -g T23`
T24 | 绑定失败保留待处理 | PASS · ✓  18 tests/ui.spec.ts:283:3 › T24 绑定待处理 (777ms) | `npm run test:e2e -- -g T24`
T25 | 已发布而详情回读失败不报完成 | PASS · ✓  19 tests/ui.spec.ts:283:3 › T25 回读失败 (895ms) | `npm run test:e2e -- -g T25`
T26 | 固定 URL 返回旧字节检出摘要不符 | PASS · ✓  20 tests/ui.spec.ts:283:3 › T26 媒体摘要不一致 (917ms) | `npm run test:e2e -- -g T26`
T27 | 历史恢复 SHA 并递增版本 | PASS · ✓  21 tests/ui.spec.ts:314:1 › T27 restore (988ms) | `npm run test:e2e -- -g T27`
T28 | 深链刷新仍为替换页 | PASS · ✓  22 tests/ui.spec.ts:329:1 › T28 deep refresh (505ms) | `npm run test:e2e -- -g T28`
T29 | 返回保留搜索和焦点 | PASS · ✓  23 tests/ui.spec.ts:334:1 › T29 preserve filter focus (567ms) | `npm run test:e2e -- -g T29`
T30 | 五宽度键盘可达无页面横向溢出 | PASS · ✓  1 tests/ui.spec.ts:342:1 › T30 viewports keyboard (6.8s) | `npm run test:e2e -- -g T30`
T31 | 构建无隔离路由及已列敏感标记 | PASS · ✓  25 tests/ui.spec.ts:385:1 › T31 dist scan (79ms) | `npm run test:e2e -- -g T31`
T32 | 跨源写被拒 | PASS · ✓  26 tests/ui.spec.ts:391:1 › T32 reject cross origin (95ms) | `npm run test:e2e -- -g T32`
T33 | 总览无原图请求，错误页无控制台报错 | PASS · ✓  27 tests/ui.spec.ts:400:1 › T33 resources errors (1.2s) | `npm run test:e2e -- -g T33`
T34 | Nginx 鉴权、深链、缓存、404、403 和 413 | PASS · T34 PASS | `bash deploy/drill.sh`
T35 | 根路径及公开 API 标记保留，管理入口拒绝 | PASS · T35 PASS | `bash deploy/drill.sh`
T36 | 回读 A → B → A | PASS · T36 PASS | `bash deploy/drill.sh`
