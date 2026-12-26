# V1.2 变更单 · 禁止切换

基线为 68ee6c767f5aad02b5b8e2bed669356ac4fa3346。当前只有公开投影解析、身份接口边界和未配置时拒绝访问的独立入口。没有可上线的 Java 管理绑定。未执行生产部署、备份、签发、重载、容器及数据变更。

## 实测与准备

- HTTP 根、健康、鱼种列表、草鱼详情和后台均 301。HTTPS 正常信任失败。仅诊断时指定现场叶证书，根 200 / 1.322 s，健康 200 / 0.647 s，列表 200 / 0.635 s，草鱼详情 200 / 1.524 s。未验证其他域名、443 默认虚拟主机和 8080 调用方。
- 从 fish-admin-web 运行 `source .lab/env && npm ci && npm run verify:v12`。dist 为旧锁定产物，.lab/java-candidate 为 V1.2 未配置构建，.lab/isolated 只供独立预览。禁止三者替代正式站。JavaEntry.vue 仅提供未来身份适配入口和只读投影，未接入真实登录与管理工作台。
- `bash deploy/tls-check.sh` 从外部严格核验 IP。确认受限身份和服务名后才在现场使用 `bash deploy/preflight-v12.sh --inspect`。检查挂载、镜像、证书和路由，输出留存于受限目录。规范到位后在开发机运行 `(umask 077; python3 deploy/contract.py ../../private/Yujian_Fish_Server_OpenAPI.json > ../../private/operations.json)`。对照运行版本、控制器和隔离测试核实每条操作。
- 优先复用受控域名。若只能用 IP，先确认长期控制权、80 的 HTTP-01 挑战目录可达、443 默认无 SNI 兼容性以及其他 SNI 站点的基线。[CA 文档](https://letsencrypt.org/2026/03/11/shorter-certs-certbot) 指明 Certbot 5.4+ 支持 IP webroot，先用隔离 staging 和 shortlived 配置演练。证书持久目录只读挂载，保留上一有效链。每日至少两次检测，部署钩子校验 SAN、私钥匹配、证书链和 Nginx 配置，平滑重载后外部复核，异常还原上一有效链并告警。48 小时阈值由 tls-check.sh 检查，定时任务和告警接收方未配置。
- deploy/fish.conf 仅为隔离拒绝模板，不能直接覆盖线上管理路径。取得真实生效配置后生成最小补丁，固定 HTTP 跳转主机，限制上传路径，保留原公开 /api/、健康检查与媒体。先备份实际宿主配置、Compose、镜像、站点、旧 current 和业务快照，确认离线恢复与历史资源兼容窗口。未确认生产目录，故无现场备份地址。
- 计划先上线兼容 Java 并验证匿名拒绝，再按已审批清单核对哈希。stage-v12.sh 接受绝对发布根、包目录、完整 SHA，默认只校验。--apply 仅用于经复核的 java-verified 包，拒绝当前锁定候选。发布根的 releases 与 current 必须在容器可见的同一只读挂载内。切换前提交变更单和恢复路径。保留前版指纹资源供旧客户端读取。未经现场核实不执行切换。
