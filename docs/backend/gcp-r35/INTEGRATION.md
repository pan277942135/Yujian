# 接入差量与边界

## 已有路径，先跑通再扩展

|基线文件|事实与增量|
|---|---|
|app/admin_r32/index.html、style.css、ui.js|现有 overview/users/catches/species/gaps、editor、preflight、hash、scroll 与分页。保留旧 #species/{id}、#gaps、明细和查询参数。推荐 #species 为矩阵、#assets 为资产、#events 为记录。保留旧 gaps 历史清单与无绑定预检。|
|app/admin_r32/web/main.py、web/session.js|dashboard 用字符串注入 data-preflight、data-writes 和 session.js，session.js 依赖 header、logout。改模板同时改注入并验证一次加载。WRITES 关闭仍可读，独立 IAM 预览无新增写入口。保留 RP/Origin、会话到期、设备管理、登出广播和后台锁屏。|
|app/admin_r32/reader.py|前端白名单仅 ui.js/style.css。若拆模块需显式白名单与打包，禁止泛化静态文件服务。使用事件绑定、textContent 和受控 DOM，不照搬原型内联脚本、onclick、全局变量、模拟 ID 或 base64 大包。|
|scripts/gcp_r33/write_build.sh、Web.Dockerfile、Writer.Dockerfile、build.sh|既有固定本地镜像和 tar 文件集，Web 只复制 ui.js、style.css、web/main.py、web/bridge.py，改 reader、index 或 session 可能未入镜像。新增隔离 R35 构建入口，显式打包全部变更和依赖，核对实际容器文件摘要；独立镜像名/端口/数据库/桶。build.sh 含云端密钥和盘点调用，不作离线测试命令。禁用 owner.sh、pilot.sh、write_release.py 等真实变更入口。|
|scripts/gcp_r33/fixture_write.py、owner_test.sh、write_test.sh、scripts/gcp_r32/web/browser_check.py|沿用真实 WebAuthn 测试链和断网 PG15，保留原有断言，适配依赖旧文本和 .preflight/.editor 的选择器。回环与测试 RP 只存在于测试装配。保持旧版测试可独立运行。|

浏览器同域 GET 前缀 /admin/api/v1/。保留 me、overview、species、species/{id}、gaps、slots?species=、users、users/{id}、catches、catches/{id}。有分页的接口使用 items/next 与 cursor/limit，默认20，最大100，不能只统计第一页。users 的 q 查昵称，status=enabled|disabled，返回首字加掩码。catches 使用 user_id、species_id、from、to（上海自然日，含末日），排除 deleted_at 非空。补足精确 ID、日期排序、最近记录和聚合查询，参数白名单和稳定第二排序键，避免逐用户查询。现有投影没有地点，不申请精确位置权限，获准粗粒度地点缺失时隐藏搜索项并说明。前端只导出当前获准页，不从原始行对象展开。

slots 含 items 与 historical。按 id + role 显式排序，区分 ref、generation、reference、claimed 和 state。当前逐对象 reload 的状态不能代表解码或手机可读，考虑把元数据与可见区域核查分阶段返回。media/{kind}/{id} 的 avatar、catch、bside、asset 需 owner 范围复核，asset 使用 ref（含 c 前缀旧卡）。现有返回最长边640 JPEG，输入限制12,000,000字节/16MP。R33 写入上限与读端不同，预检、转码结果和回读要分别验证。新增受控缩略尺寸和放大预览（建议192/640/1600），保持原缺省行为。若图过大，安全降采样或提示限制，禁止盲目放大内存门限。不得对任意对象键或 URL 开放读取。ADMIN 可见不推出网关可读。核对 app/fish_knowledge/api.py 的 get_knowledge_media 当前有效绑定限制。

## 写链路必须复用

app/admin_r32/web/bridge.py → 私有 app/admin_r33/writer.py /execute → app/admin_r33/core.py。保留 IAM、摘要签名、身份/撤权、CSRF、Origin、同源检查、挑战和服务端审核。上传和核对分别取最新状态。

1. GET asset-history/{sid}/{role} 得 csrf、expected 与可操作记录，追加 /{key} 取受权预览。按服务端 action 判定可发布或回退，不按顺序猜版本。无权限或旧指针失效时停止，不能把未绑定当可回退。
2. 对每个意图生成 UUID，headers 为 X-R323=1、X-CSRF、Idempotency-Key。body 为 species_id, role, request_id, expected, reason, target, mime。原因去空白1–150字符。POST /admin/write/v1/upload 使用 FormData 的 meta JSON 和 image 文件 upload.jpg/png/webp，target 为空。JPEG/PNG/WebP 静图≤10MiB、≤24MP，核验实际格式、尺寸、方向、动画，服务端重验、去元数据、转 WebP。前端解码成功不能替代服务端检查。
3. 对 publish/restore 用记录 ID 作 target、mime 为空。先回读审核图与文案，再 POST /auth/write-options 提交 {action,body}，复用 ui.js 的 navigator.credentials.get 和凭据编码，POST /admin/write/v1/{action} 发送 {body,credential}。挑战绑定不可变意图，取消不写。复用事务、请求幂等、旧版保留、审计与读回。409 提示刷新比较，401 清空并重登，403 禁止，413/415/422 标明字段，网络中断或 5xx 先查历史、当前指针及 r33.events/readback。未知结果不换 key 重发。明确已提交但回读异常时锁定该槽等待核对。
4. 刷新当前槽、关联资产、记录、统计及列表/详情投影。分别记录后台指针、媒体摘要、网关返回和同 APK 观察。只在隔离数据上验发布、断连、并发、跨刷新与恢复。不得重放真实试点。

## 新增接口建议，当前 main 未提供为一体的 R3.5 能力

在同域 /admin/api/v1/r35/ 下加受权 GET capabilities、assets、assets/{kind}/{key}/versions、events、reviews。响应含可用操作及禁用原因，列表统一 items/next/sampled_at。未知能力默认关闭。草稿和事件从已有审计投影批量读取，授权缺失标未知。禁止遍历120个槽的写接口生成首屏。鱼鉴始终委托原 writer。

- 标准鱼体与徽章新增独立版本库。稳定键见 assets.csv，按 kind+key 唯一，版本不可变，记录内容摘要、尺寸、对象代次、用途、引用、状态和前版。动态配置只存标准鱼体版本与数值，服务端复核范围。徽章保留透明度、系列及关联关系。独立私有前缀，禁止借用 ECO、用户媒体路径或成就规则。暂无合规原图的资产可在隔离库用预览，源标 preview_only，服务端拒绝正式发布。
- 新增写操作使用单独 /admin/write/r35/ 白名单及独立受限适配器，覆盖资产草稿、发布、回退、参数、备注、标记、账号控制。与原 bridge 的路径守卫同步设计，未知路径默认拒绝。沿用登录、同源校验、CSRF、请求幂等、预期版本、受控内部签名，发布/回退/账号变更强制绑定动作与对象的通行密钥二验。新增账号动作须走权威认证服务，缺失安全接口时在合成环境实现并记录线上阻塞。禁止直接改 disabled 冒充会话失效。只读账号无写权，禁止管理员自锁。
- 建议独立 r35 schema，asset、version、binding、review、event、request 表或等价结构。唯一当前指针、请求键与载荷摘要、乐观并发、事务内追加审计。备注按 user/catch 加对象 ID 和修订，限制长度、转义、禁止写回用户文案；已删除鱼获不可返回。新建对象按代次条件写，冲突不覆盖；失败对象登记待核，不自动删旧图。提供可重复迁移、只读预检、停用和保数据回退 SQL。不得扩 r32_reader、r33_writer 或共享 schema 权限。docs/achievements/AC_DEV_01_02/API.md 是隔离协议，不能当生产资产源。
- 部署候选仅在本机验证真实镜像，记录构建摘要、旧界面与新界面开关、旧修订、受影响服务、最小权限差异、费用与观察项。故障先关新能力、恢复旧 UI/修订，核对老登录/读/写/回退，保留草稿和事件。界面回退与图片版本回退分开。禁止向公共仓提交业务截图、密钥、私有日志、精确位置、会话或真实用户名。
