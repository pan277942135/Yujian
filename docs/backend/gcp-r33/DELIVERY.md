> 本文记录首轮只读交付。最新写入修订、实际操作、试点结果和回退见 [OWNER.md](OWNER.md)。

# R3.3 只读交付 · 2026-12-31 UTC

[登录后台](https://yujian-r32-web-675975160410.asia-east1.run.app/) 后打开 [图片核查](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#gaps)。修订切换会结束旧会话，用原设备通行密钥重新登录。只读复核显示正式登记表有一把密钥。未变更注册表、域名、网络、运行身份、权限或数据库。

## 操作

选择当前缺失、旧链接冲突、未绑定、未知、存在或历史。进入鱼鉴详情可查看六槽，选中目标槽再选择本地文件。批量选择素材根目录，目录下按鱼种编号分文件夹，文件用角色名，例如 grass_carp/HERO.webp。支持 JPEG、PNG、WebP，每张最多 10 MiB、2400 万像素。查看 360 × 240 居中裁切示意、实际尺寸和 SHA256。预览仅在本机，重新选择会替换上次预览。浏览器预检不作为可信上传校验，动画检测依赖浏览器 ImageDecoder。未开放上传、审核、发布或业务回退。

## 盘点与协作

后端从合同 8b80240 前进至 5a168de，新增本合同。提交前纳入 c2450a9 的 R3.1 脚本及 CI 依赖调整，共享服务和鱼鉴代码无变动。Android 从 2553d46 到 7b5bca4，仅并行任务状态文件变化。使用 r32_reader 在 PG15 可重复读事务中取绑定，之后核对对象代次、解码、摘要及 IAM 网关 GET。首次证据在 VM 的 ~/yujian-backend/evidence/gcp-r33/20261231T091439Z-mg94，first 保留原报告。对象与 HTTP 两个口径分别计数。

- 20 种 120 槽，98 生效。81 个对象可解码，17 个缺失。历史指纹 45 个与当前交集 17，另 28 个只在历史。22 个无有效绑定包括 19 个未绑定及草鱼 HERO、IDENTIFICATION、ECO 三个绑定异常。未把异常强行改成未绑定。
- 13 个媒体通过 IAM 网关返回 200、image/webp、private, no-store，字节摘要与对象一致。其余 85 个请求返回 404，其中下表每个鱼种的 HERO、IDENTIFICATION、GEAR、SKILL 共 68 槽有可解码对象，旧卡 v 路径与非生效版本冲突。api.py 的旧卡分支排除已被版本声明的 URL。请 R3.1 协作核查上游绑定和文案，不放宽网关、不公开草稿。另 17 个 ECO 绑定缺对象。
- 目标 fish-assets/、旧桶 fish-assets/ 和 backup/ 分别列出 245、841、4 项（含版本），未找到对应路径。缺失旧卡没有原始 SHA256，无法凭同名或其它图片内容推定原图。未获运营素材包。上述 17 槽均未变更、无可用前版证明、无手机验证，需核实来源后人工替代，尺寸上限见操作说明，原图尺寸未知。

| 鱼鉴详情（登录后打开） | 缺图角色 | 批量预检示例 |
| --- | --- | --- |
| [鳙鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/bighead_carp) | ECO | bighead_carp/ECO.webp |
| [青鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/black_carp) | ECO | black_carp/ECO.webp |
| [鳊鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/blunt_snout_bream) | ECO | blunt_snout_bream/ECO.webp |
| [鲶鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/chinese_catfish) | ECO | chinese_catfish/ECO.webp |
| [马口鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/chinese_hooksnout_carp) | ECO | chinese_hooksnout_carp/ECO.webp |
| [鲤鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/common_carp) | ECO | common_carp/ECO.webp |
| [加州鲈](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/largemouth_bass) | ECO | largemouth_bass/ECO.webp |
| [鳜鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/mandarin_fish) | ECO | mandarin_fish/ECO.webp |
| [鲮鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/mud_carp) | ECO | mud_carp/ECO.webp |
| [红眼鳟](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/redfin_culter) | ECO | redfin_culter/ECO.webp |
| [白鲢](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/silver_carp) | ECO | silver_carp/ECO.webp |
| [黑鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/snakehead) | ECO | snakehead/ECO.webp |
| [罗非鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/tilapia) | ECO | tilapia/ECO.webp |
| [翘嘴鲌](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/topmouth_culter) | ECO | topmouth_culter/ECO.webp |
| [黄骨鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/yellow_catfish) | ECO | yellow_catfish/ECO.webp |
| [鳡鱼](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/yellowcheek) | ECO | yellowcheek/ECO.webp |
| [黄尾鲴](https://yujian-r32-web-675975160410.asia-east1.run.app/admin/#species/yellowfin_culter) | ECO | yellowfin_culter/ECO.webp |

## 手机与权限

R3.1 私有网关 yujian-r31-mobile-00001-n8n 未改，匿名列表 403。Android 的 FISH_KNOWLEDGE_BASE_URL 回落到 feedback 配置，再回落至腾讯云默认值。不能据此判定实装地址。emulator-5584 上 com.yujian.ai.uiv2 初见 versionCode 6、2.3.3-orb-wake-v1.1-20261103，APK SHA256 从 73c0c4adb1e53fba5a7324dad2785b8bc1e8c5661d701ebe7e69dcc7ebe6d617 变为 681c91ea8c9f500a9be93fedca3d9bc9941c1efa52080ee7b41f60ff5c0e8be6。需 R3.1 提供可访问 GCP 的固定包和空闲设备，再核验缓存、前台、离线恢复和回退。未操作该设备界面。

授权仅限同域只读修订和隔离演练。生产写服务、服务间证明、二次认证和真实发布适配未交付。R3.2.3 添加设备仍属于同一个主人。正式开放前应由项目所有者核验独立自然人，分别在独立主体下审批配对，绑定唯一编辑、审核和发布权限，复核撤权与禁止自审，再确认物种、槽位、成本、维护窗口及补偿范围。当前单主体注册表不能承载独立审批。

## 运行手册

修订 yujian-r32-web-r33-daaf062d8113 占 100%，镜像 sha256:daaf062d8113ce32a9e27cb5d4b4efe6b2767f3c4d7ab2bf18c2dac0bc2b6bb7。原私有后台 00004-fal 和上游 00001-25p 未变。沿用现有按需实例，新增镜像存储、请求、日志和对象读取费用，无实际账单。只在本 VM 独立 clone 运行。

- 用 `bash scripts/gcp_r33/run.sh plan` 新建只读证据，resume 重新采样并比较 first，写入关闭时退出 2。原始报告仅保存在 VM。delta 的 before/after 按对象解码计算，media 独立记录网关结果。原 check.py 仅作离线核对。
- 用 `PYTHONPATH=/tmp/r32-tools bash scripts/gcp_r33/run.sh verify` 验证流量和外网拒绝。用 `bash scripts/gcp_r33/run.sh rollback` 仅从本次新修订切回 yujian-r32-web-00001-5wf，遇到其他修订停止。未实际切回。deploy 仅适用于首次部署，已存在状态时拒绝重复发布。
- 用 `PYTHONPATH=/tmp/r32-tools bash scripts/gcp_r33/test.sh` 跑虚拟通行密钥、375/1440 浏览器和原 PG15 回归。用 `bash scripts/gcp_r33/lab.sh` 运行独立 PG15、内存对象和合成身份演练。lab 的 verified 是测试输入，不能用于生产，未接入真实发布函数。FAILED_AFTER_COMMIT 保留结果，须核对指针和审计，禁止盲重试。

逐项范围见 [RESULTS.csv](RESULTS.csv)。线上登录后人工确认待完成。
