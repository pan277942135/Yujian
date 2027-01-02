# R3.7 执行与恢复

## 只启动一个任务

在原 GCP VM 运行启动器。使用独立目录，不切换现有工程。默认目录 ~/yujian-r37 下有 backend 和 android，证据在 ~/yujian-backend/evidence/gcp-r37。启动器仅准备工作区、校验资源和启动交互式 Codex。它本身不配置云权限、不发布图片。重入同一命令复用本地修改和结果。若 Codex 已在运行，继续原会话，不再开第二个写任务。仅做准备可在执行启动器前 export R37_PREPARE_ONLY=1。

## 执行器要实现的最短路径

1. 读取 targets.json 和 evidence 内已有进度，仅核对目标账号项目、服务当前流量、API 地址、数据库及桶指向、可用设备与签名、旧授权实际覆盖。用 git diff 与 source.tsv 定位变更。禁止再跑 R3.0 导入与 R3.6 盘点。把这一步封成 scripts/gcp_r37/run.sh resume，支持 status、verify、rollback、按案例重跑。工作区锁、单任务串行执行写、独立只读检查可并行。以“源文件和构建配置摘要、数据版本、目标修订、APK SHA、测试场景版本”判定单项缓存。只对仍匹配的 PASS 复用，登录和外部可用性按本次确认。中断时先查远端实际状态再续跑。R31/R33 原状态文件只读，不冒签、不清除、不补写成功值。
2. 基础测试同时跑。后端调用 python3 -m pytest -q scripts/gcp_r31/test_gateway.py、原 R3 business.exercise 的隔离夹具和鱼鉴投影用例。R3_ISOLATED_TEST 只在确认临时 PG15 数据库后开启，真实云库禁止运行初始化脚本。后台 python3 scripts/gcp_r33/unified_ui_test.py 配合 Chromium，再在 Docker 隔离夹具跑 bash scripts/gcp_r33/owner_test.sh。Android 复用 :application-core:testDebugUnitTest --tests '*MobileR31Test'、FishKnowledgeContractTest、原 UI 测试及新增案例。网络、Docker、Google 凭据、模拟器互不阻塞。只把受阻动作汇成一次最短的宿主机命令，禁止通过改变沙箱策略绕过。
3. 复用同一个部署项目。先保存原活动修订、流量比例、部署配置指纹和回退命令。只更新有代码差量的现有服务。先用临时测试夹具验证，再推按摘要固定的镜像和无默认流量的候选版本。私有上游 app.mobile 与 Writer 优先，接着 Web、移动网关，最后以验证回执构建 Android。新旧版本向后兼容。不得把 latestReady 当作流量目标。使用当前安全配置，不从零创建服务。若标记 URL 会扩大公开面则使用现有受控调用路径。写前复查期望修订，其他任务已更新则保留其变更并重新定向验证。旧服务进程名称不是额外存储。
4. scripts/gcp_r33/write_build.sh 已带新版 index.html 和 reader.py，保留原 test 镜像校验。write_release.py 是首发脚本，有固定 old、owner.json 和服务创建前提。R31 ops.py 的 preflight、owner_scope、业务回执、org_restricted 及旧上游修订绑定同理。实现小型增量更新路径，不要直接重复 owner.sh deploy 或在无授权状态调用 ops.resume。保持 web 主域名、通行密钥 RP、原私网和服务身份。增量 SQL 仅在确需且获准时执行。无需全库重建或大备份，写入前保留本次绑定、版本、来源代次、审核流水及可回退指针。
5. 写入与部署授权一次处理。沿用已获批的有效范围，新增公网、IAM、收费资源、未获授权的真实写入、服务流量切换或关闭旧入口，同一条消息列出精确对象、改动、风险、费用和回退并一次申请。未批准时先完成其余代码及隔离联调。所有者通行密钥需本人操作，准备好一个页面和待核清单。不得代签。禁止删除旧服务、旧桶、旧库、真实用户、对象版本和私钥。组织策略如拒绝公网，不得改策略、伪造 public_verified 或把 Cloud 凭据放在手机里。私有预演可以完成，真实交付需明确标记 BLOCKED。
6. 云端验证只用随机合成测试账号、无隐私图片与有界夹具。先 GET /health 和 /api/v1/fish/species 确认可匿名读取，匿名 /me 与用户媒体应拒绝，未列入白名单的管理及文档路由拒绝。验证公网网关调用私有上游，受控 IAM 测试不能冒充普通手机网络。保存测试账号引用到 0600 私有状态，重跑复用，同名冲突不覆写。凭据、bucket 全路径清单、原用户信息、发布票据、授权码不得进入仓库或 CI 日志。私有图不得匿名访问。合成数据清理由已授权且按本次运行标识限定的工具处理，禁止删库。
7. 真机包仅接受实际公网验证后的 0600 mobile.json。复核 project、service、url、revision、image_digest、backend_sha、public_verified 与实时服务及所部署源码一致。APP、application-core 的三处 URL 同源，MOBILE_BACKEND_SHA 非空。禁止混用旧环境变量。R31 的 r31-mobile.yml 目前只执行单测和 generateDebugBuildConfig，且限制 main。需要补可在受信分支执行的正式构建流程或直接使用 VM 已有签名构建，不能把配置检查当 APK 成功。示例命令在 Android 工作树执行，CFG 为绝对路径，REV 从受验回执取得。

~~~bash
SOURCE_SHA="$(git rev-parse HEAD)" ./gradlew --max-workers=2 -Pyujian.mobileConfig="$CFG" -Pyujian.backendSha="$REV" :application-core:testDebugUnitTest :app:assembleDebug :app:assembleDebugAndroidTest
~~~

使用满足签名、包名 com.yujian.ai.uiv2、API36、ABI 的同一产物，优先单一通用 APK。验证签名和安装兼容，保留数据升级，禁止卸载用户主应用。记录实际包名、版本、证书摘要、APK SHA 和运行端点。复用 MobileR31RuntimeTest.business，synthetic 必须匹配 r31_ 后跟 16 位小写十六进制，公网验收不能传 privatePort。检查假设跳过与实际执行数。它使用 Sandbox，必须额外用正式页面进行 UI 测试。没有第二台设备可用时独立 AVD 或独立 Android 用户验证，注明设备类型。R3.7 独占测试数据与设备锁，避开 MAIN_CLOSURE_11。保留首次安装后登录、断网重试、同 APK 热更新画面。
8. 发布后按 acceptance.csv 回填。若外部入口不可用、账号串号、异常写入、历史丢失、回读错误，停止受影响域写入，逆序恢复本次修改的路由、服务修订及配置。只在当前指针仍等于本次写入时通过原审计链回退内容。回滚服务不等于回滚数据库或图片。回读不明先查记录。其他独立项继续。CI 只跟踪本轮实际提交，失败只重跑受影响项，最终区分代码、模拟、私有、真实网关、同包 Android 和本人验收。
