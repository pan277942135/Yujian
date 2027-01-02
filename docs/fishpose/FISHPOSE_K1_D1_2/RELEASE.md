# 渔见 AI｜FishPose K1 D1.2 单人审核生产发布与快速验收

接续 main 933828a 和 D1.1 SOLO。用户已授权将单人标注服务直接发布到现有生产环境。本项替代旧合同的仅预览、禁止上线和仅推功能分支要求。保留原数据准入、个人审核、不代签、旧系统保护、不训练、不发布模型、不新增计费资源等边界。不要改 Android 或替换现有后台。无需等待 20 张齐备或再次审批。快速开发、测试、修复、逐轮推 main 并核对后台 CI。部署与实际可审分别报告。

## 先发布服务，同时接入数据和运行包

1. 在现有持久化主机上使用独立非 root 账号、单进程、现有专库和受控 HTTPS 域名。若使用已有网关，核实该主机名只服务 FishPose，禁止覆盖共享控制台的登录、Cookie 或流量。此实现只对接同机反代，不能将回环监听改为公网监听，也不能将 SQLite 放在临时文件系统。复用既有守护进程，记录上一版启动参数和路由，备份专库。检查本机 Linux、Python 环境、Node、Playwright 和 Chromium。不要触发 Production Pipeline Deploy，那个工作流只检测 DET_FISH。
2. 在仓库外使用持久私有目录 PRIVATE，权限 0700，独立文件 0600。只在首次无账号时按 D1.1 reports/OPERATIONS.md 使用 --provision，已有账号请复用。HOST 为已配置证书的独立小写 DNS 主机名，不含协议与端口。同机网关仅在此 HTTPS 虚拟主机转发所有路径，覆盖 Host 为固定 HOST，覆盖 X-Forwarded-Proto 为 https，保留 Origin、Cookie 和 Set-Cookie，禁用缓存，禁止将口令和 Cookie 写入日志。原回环启动方式仍可独立使用。
3. 按 D1.1 reports/D02.md 私有绑定 FISHPOSE_AUDIT_READONLY_DSN、FISHPOSE_ACCESS_FILE、FISHPOSE_CATALOG_FILE、FISHPOSE_AUDIT_BUCKET、FISHPOSE_ALLOWED_BATCHES 和已有只读身份。只接本人已获准开发集，实时撤权生效。禁止猜测授权、写旧表或用示例清单放行。配置 FISHPOSE_MAGIC_DIR、FISHPOSE_MAGIC_MANIFEST_SHA256，按需提供绝对路径 CHROMIUM_BIN、FISHPOSE_NODE、PLAYWRIGHT_BROWSERS_PATH。私有配置通过服务环境注入，禁止入库。
4. 优先复用合规的已有运行包。如仅有私有 Yujian_FishPose_R31_Review.html，核对来源及授权后，可在仓库根执行以下导入。APPROVED_MANIFEST 必须来自独立已核验来源，摘要从私有配置读取。目标目录须新建且与 PRIVATE 分离。不能自行把未核验的许可设为 true。保留 NOTICE，严禁上传 HTML、照片、权重或明文配置。

~~~sh
umask 077
python -B -m scripts.fishpose.import_review_assets "$R31_HTML" "$FISHPOSE_MAGIC_DIR" "$APPROVED_MANIFEST"
~~~

## 正式进程和验证

从 main 对应提交的仓库根启动，复用已有服务监管方式，绑定同机反代的回环端口。配置变化后重启进程。启动后分别检查 /health、/login 和 /legacy/fishpose/review。证书及网关通过后立即给出外网可达的登录地址并注明实际队列数。若只有空页，标记“入口已发布，真图未就绪”，继续接通数据。未访问成功不得给出猜测地址。

~~~sh
python -B -m scripts.fishpose.private_review "$PRIVATE" --https-host "$HOST" --port "$PORT"
~~~

在同一账号、虚拟环境和私有配置中验证。以下两次探测只输出汇总，不写入任务或代签。合成探测不进入真实队列。真图探测会读取并推理一个当前授权对象，避开队列正在推理时重复占用资源。

~~~sh
python -B -m scripts.fishpose.private_review "$PRIVATE" --probe synthetic
python -B -m scripts.fishpose.private_review "$PRIVATE" --probe approved
python -m pytest -q tests/fishpose
~~~

- 验收未登录跳转、跨域拒绝、账号登录、真图与蒙版可见、R3.1 自动预标、首张优先可审。首批目标 20 张，其中优先 8 张鳜鱼，记录不足。对照同一张获准 Android 输出，模型相同不能代替蒙版与端到端一致。保留 K1 未训练、R3.1 可用及 FishBody 3D 九槽结构。
- 在隔离测试数据上检查确认、拖改、撤销、重启恢复。真实的确认与修正由本人执行，不强制第二人。核对退出、撤权、历史数据保护。失败时只回退本服务的入口与进程到前一版本，首次上线则撤下专用入口。保留专库及审计，禁止覆盖本人修正。
- 最终首行给出实测 URL、登录方式、真实可审数、自动分离数、预标数、本人确认数。随后给出运行版本、CI、实际未通过原因、回滚点。仅缺配置时列出缺项，不索取聊天明文凭据，继续完成其他项。
