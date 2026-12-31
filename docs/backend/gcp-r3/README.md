# 渔见 AI｜Backend GCP R3.0 原生后端恢复与统一部署

开发合同 · 2026-12-31 · 交付仓库 pan277942135/Yujian · main

## 01 执行入口与完成标准

收到启动指令即实施。工作目录为本仓最新 main，先读 docs/PROJECT_GUIDE.md、仓库适用指令、本合同、RUNBOOK.md、acceptance.csv。运行 python3 docs/backend/gcp-r3/preflight.py，读取本机私有报告。每次先核对远端与本地变更，保留未提交工作，冲突用独立工作树。记录实际后端及两个客户端 SHA。直接提交 main，禁强推。开发、测试、迁移、部署、真机分别标记 PASS / FAIL / BLOCKED / NOT_RUN。提交、CI 触发、HTTP 200 或模拟测试均不能代替业务验收。

目标为新账号管理的 GCP 项目、Python FastAPI、Cloud Run、Cloud SQL PostgreSQL 15、私有 GCS。恢复用户身份和历史资源，修通昵称、头像、隐私、游客登录同步、跨设备恢复及鱼鉴更新。Android 和 iOS 使用同一版本化 API。保留腾讯云现有服务作为对照与退路，暂停 R2.4 上传及 Java 上线。旧 GCP 只读，禁止重开其结算。此次不删除两端数据，不启用训练、GPU、付费模型、定时生成或扩大公共访问。

## 02 已核基线与差异

- 后端 84f875ab77c097409e5c4b33fc1dba382d775600。读 app/entry.py、auth_api.py、catches_api.py、fish_knowledge/api.py、models.py、Dockerfile、scripts/deploy_console_gcp.sh 和 deploy_console_runtime.sh。原脚本带旧项目、旧桶及默认 DEPLOY_TRAINER=1。禁止直接执行。原服务聚合管理、训练和实验路由，须分离移动端入口与内部管理入口。
- Android 761c791865158b46995153f10749e10e39204245 的 app/build.gradle.kts 默认 https://81.71.1.11。重新扫描 pan277942135/Yujian_App_Aistudio 与 Yujian_App_iOS 最新 main 的真实调用、缓存及构建覆盖值。输出方法、路径、鉴权、请求媒体、字段类型/空值、错误码、分页、响应封装、媒体 URL 和客户端解析器对照表。保留 R2 对照的 23 项及新增调用。不可见的仓库列为阻塞。
- 腾讯云登录后 /api/v1/users/me 为 200，/api/v1/me、/me/privacy 和 /catches/capabilities 曾返回 404。旧 Python 已有对应 me 和 catches 路由。CatchCapabilitiesOut 当前默认声明 metadata_version、idempotency_keys、lookup_by_client_record_id。按客户端真实判定检查，不能凭旧报告臆加 migration_ready 或恒返回 true。按需提供 users/me 同身份别名。
- 复用 ~/yujian-backend 下 R2.1–R2.4 脱敏审计、测试案例及回滚思路。不得把原始 SQL、日志、密钥、用户内容或 Java 镜像复制进 Git。旧库备份和业务桶已获浏览器访问，CLI 身份、可下载性、完整性与可恢复性均须实证。

## 03 自动化交付约定

在 scripts/gcp_r3/ 实现统一入口 run.sh，支持 plan、prepare、apply、verify、resume、rollback，默认 plan。先完成本地开发和隔离验证，无需等待云权限。plan 发现目标、清点已有资源、生成差异和费用清单。prepare 构建隔离环境、生成恢复和迁移计划。apply 仅对获授权的目标资源执行。verify 输出业务断言。resume 按输入摘要和真实资源状态跳过已成功步骤。rollback 按第 08 节执行。每阶段可独立运行，有互斥锁、日志脱敏、超时、进度、有限退避及可定位退出码。失败允许继续无依赖步骤。

使用现有 gcloud/ADC 和专用运行身份，区分个人授权、VM 身份、构建身份与运行身份。禁止打印 token、数据库 URL、密码、用户对象路径，禁下载长期服务账号密钥。授权不足或沙箱拒绝时，生成一条可审阅的普通 GCP SSH 命令，复用现有凭据、保存脱敏结果、可续跑。一次列齐缺少的权限和人工项。不可自行绕过沙箱。无须 Cloud Shell、腾讯云 root 或 RustFS 密钥来恢复旧 GCP 基线。

## 04 数据恢复与合并

1. 从 RUNBOOK 中的备份候选读取对象 generation、大小和可用摘要。固定版本，分段续传，校验源端校验值和本地 SHA256、gzip 完整性及真实格式。检查角色、扩展、所有者、外部连接、触发器与可执行内容。先在无外网、无生产凭据的临时 PostgreSQL 15 恢复。按格式选 psql -X 并开启 ON_ERROR_STOP 或 pg_restore --exit-on-error。检查失败不得把部分恢复判通过。
2. 对照当前 ORM、迁移历史和恢复库，生成有版本、可重跑的增量迁移。先空库再历史副本，核对表数、关键行数、唯一键、外键、序列、时区、空值、图片关联、账号状态、密码算法兼容、隐私授权。仅新建隔离目标库，禁止覆盖已有库。旧测试默认口令与本地签名回退在云端必须拒绝启动。
3. 以旧 PostgreSQL 为历史基线。腾讯云 fish 的 73 项表/视图属于另一数据源，禁止直接导入 MySQL DDL 或按同号 ID 合并。生成 source_system + source_id 到 target_id 的唯一映射，按已验证身份匹配，歧义隔离，禁止仅凭昵称合并。处理密码不兼容、注销、撤回授权、删除标记、照片归属、UTC 时间、重复鱼获与失效地址。未核实腾讯云增量去留时只做差异报告，不丢弃，允许 GCP 测试版继续。无法读取腾讯云对象时列出缺口，禁止声称完整迁移。
4. 盘点 user_avatars/、user_catches/、fish-assets/、fish-bside/、bside-assets/。backup/、models/ 仅盘点，按已验证依赖选择；datasets/、raw/、experiments/ 等默认不复制。按数据库引用生成私有清单，校验对象代次、大小、CRC32C 或可比摘要，保留对象键或建立确定映射。跨桶复制支持续传、跳过一致对象、冲突不覆盖、失败重试。改写旧桶 URI、绝对地址及缓存键，避免用户媒体公开。逐类汇总源数、已复制、跳过、缺失、冲突和孤儿。增量复核后方可切换。

## 05 业务修复

- BE01 账号。注册、登录、token 过期、禁用用户、改密、本人资料、昵称持久化和并发保护。PATCH /api/v1/me/profile 后重新登录并经兼容入口回读。POST /api/v1/me/avatar 按客户端实际 multipart 字段收取，验证真实图片格式、大小、像素和方向，清除定位元数据。新对象可读且数据库提交后才更新缓存，失败保留原头像，清理未引用临时对象。GET /api/v1/me/privacy 与 PUT /api/v1/me/privacy/ai-model-improvement 完成授权、撤回、重登回读。
- BE02 同步。能力与真实表、对象权限、可用路由一致。游客记录保留本地直至服务端确认。按账号加 client_record_id 唯一约束，重复请求返回同一记录，冲突载荷明确报错，丢响应可按键回查。照片上传、记录创建、媒体绑定和清理需处理重试、断网、分页、换号、跨设备恢复与删除冲突。核对 location、story、record_days、统计时区、B 面状态及上传大小。不得以空列表掩盖读取失败。
- BE03 鱼鉴。核实鱼种映射及 COVER_HERO、HERO、IDENTIFICATION、ECO、GEAR、SKILL 六槽。复用现有管理能力，验证上传、独立审核、发布、单槽替换、撤回、版本恢复、列表详情一致、cover_hero_image、cover_hero_version_id、cover_hero_status、knowledge_assets 及客户端缓存失效。仅在测试鱼种发布合成素材，真实图片发布另行确认。缺图沿用旧版兜底。
- 保留反馈、推理上传和现有端侧识鱼能力，禁止为通过测试伪造推理或启用收费调用。同步验证 JSON 错误结构、401/403/404、重试与兼容客户端。不动 Android 动效、识别模型和本地用户记录。

## 06 云部署

新项目 ID 必须明确且与旧项目不同。校验项目编号、结算关联、区域可用性、跨区成本和运行配额。默认候选 asia-east1，数据库、服务、对象存储尽量同区。逐项列明 Cloud SQL、Cloud Run、GCS、镜像、日志、网络、备份与 VM 增量费用。赠金范围、余额和到期日未证实时按自费估算。预算告警不能封顶。未获得目标及付费范围授权前只做计划和本地准备，合并成一次确认，不自动开通计费或创建付费资源。

新建或复用明确归属 R3 的独立资源。Cloud Run 最小实例 0，初始最大 2，按实测调整并发、内存和数据库连接池。Cloud SQL 通过连接器或受控私网，迁移角色与应用角色分离。GCS 私有桶禁止公共访问，用户媒体走鉴权网关。Secret Manager 保存签名和数据库凭据，按密钥授权。公网仅开放经审计的移动 API，管理后台单独受控，禁止实验、训练及内部路由暴露。校验 HTTPS、跨域、限流和日志脱敏。

## 07 发布与客户端

提交 main 后自动执行单测、PostgreSQL 集成、接口差异、镜像构建、依赖与密钥检查。使用短期联合身份，限制仓库、分支和环境。不信任 PR 凭据。以提交 SHA 固定镜像摘要，部署测试修订，先禁流量或隔离服务再冒烟。生产流量、数据迁移与付费变更不得随普通 push 自动触发。部署后核对修订、镜像和实际 API。CI 未返回时记录待验收。

为 Android 生成 YUJIAN_API_BASE_URL、YUJIAN_FISH_KNOWLEDGE_BASE_URL、YUJIAN_FEEDBACK_BASE_URL 三项测试配置，核验构建产物实际指向。iOS 对照真实配置生成测试切换示例。旧 token 不跨环境复用，保留本地未同步记录，隔离环境缓存。仅本仓提交，跨仓变更输出可应用补丁和测试步骤。中国大陆 Wi-Fi、移动网络分别测试登录、图片上传下载、同步、鱼鉴首屏，记录成功率、P50/P95、超时及错误。真机无法访问时不得将模拟器结果代替真机。

## 08 切换、回滚和交付

切换前记录旧服务、客户端地址、数据库迁移版本、对象代次、最后同步水位及目标修订。先测试账号，再灰度。禁止两端无协调双写。验证失败即停止扩大流量，撤回新修订或恢复原客户端测试地址。切换后如已有新增写入，先冻结写入、对账和补偿，禁止直接切回导致丢失。保留新增数据及源环境，不执行破坏性降级。

交付可复建代码、依赖锁、部署入口、CI、脱敏 OpenAPI、客户端配置、迁移对账、成本预估、运行手册、验收 CSV、回滚演练及提交链接。按 acceptance.csv 逐行附环境、证据路径、实际结果。私有证据放 ~/yujian-backend/evidence/gcp-r3/，目录 0700 文件 0600。最终只汇报已达成业务、未完成风险和至多一条下一步人工命令。不得把候选包或检查通过写成上线成功。
