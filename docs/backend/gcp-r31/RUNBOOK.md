# R3.1 资源使用

当前交付是开发合同与辅助工具。实际网关、两仓改动和 scripts/gcp_r31/run.sh 由接单 Codex 开发。禁止用 R3 的 resume-private.sh 发布手机入口。建议在原 GCP VM 上打开后端 Codex，会话收到 START.txt 后自行定位 Android 仓库并确认远端。不要切换其他任务运行中的工作树。

1. 从后端仓根目录调用 python3 docs/backend/gcp-r31/inspect_r31.py . "$ANDROID_ROOT" 获取两仓实际 SHA、配置位置、工作流和接口快照差异。仅本地读取，输出到私有证据目录。对照实际运行路由和最终 APK，不能仅凭静态扫描判通过。
2. routes.csv 的 R31_policy 是网关策略，原响应列描述 R3 上游。PUBLIC_LIMITED 的媒体仅允许已发布资源。DENY 默认404，DISABLED 按客户端协商返回可理解的禁用结果。负面探测要求禁用路由先匹配白名单再校验用户身份，管理员路径统一404。
3. 在专用虚拟环境使用后端已有 scripts/gcp_r3/tools.lock。新入口通过独立 IAM、部署摘要与真实 URL 验证后，由部署程序生成 mobile.json。禁止手填已验证标记。用 python3 docs/backend/gcp-r31/mobile_probe.py "$CONFIG" 运行只读探测。显式增加 --synthetic-write 才会调用仓库业务回归并创建测试用户、媒体和鱼获；仅限授权测试入口。脚本默认校验 Cloud Run 标准域名和服务前缀，自定义域名必须经过独立核验后再调整。探测未使用 Google 管理凭据；模拟测试仅验证脚本逻辑。
4. 构建前生成单次 Gradle 属性，三个地址显式相同。检查现有 CI secrets、Gradle 属性优先级和生成的两个 BuildConfig。执行安装及两轮验收，保留失败原始记录与修复后的对照，按每个设备复制 acceptance.csv。测试数据和原始报告不推送。
5. 解压资源包后运行 sha256sum -c SHA256SUMS 和 python3 -m unittest -v test_kit。仓库内同目录文件可直接使用。仅在用户授权范围内执行云端动作。
