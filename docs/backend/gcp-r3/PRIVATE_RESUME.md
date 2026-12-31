# R3.0.2 断点升级与私网交付

适用于 5b522f4 已授权、已复制媒体、创建数据库前被 sql.restrictPublicIp 拦截的同一台 VM。普通 SSH 在本仓运行 `sg docker -c 'bash scripts/gcp_r3/resume-private.sh --private-vpc'`。需要原 VM 用户、工作目录、Docker 镜像和私有证据。更新 main 后首次执行会构建新镜像。不要提前清理 Docker、重新初始化目录、注销旧桶或解除旧结算。

## 变更边界

- 保留原始授权记录 state-before-private.json。项目编号、结算指纹、身份、源代次、费用参数、数据库文件摘要、299 项清单和延期列表由原授权摘要约束。校验旧镜像 ID 和迁移脚本后才允许一次升级，使用新提交及镜像记录新摘要。已进入 SQL 阶段的其他旧版本、摘要漂移、未知同名实例均停止。原费用估计并非费用上限；跨区传输及运行时长可能另计。
- 明确选择 --private-vpc 后允许启用 servicenetworking.googleapis.com，并在 VM 所在同项目 VPC 缺少 PSA 时保留一个自动分配的内部 /16 地址范围以及建立服务连接。已有 PSA 不扩容、不替换。默认复用同区唯一合格子网或 default。多个自定义子网使用 R3_SUBNET 明确选择。没有可用的 asia-east1 普通 IPv4 /26 或更大子网、Shared VPC、配额不足、网络 IAM 受限时停止，不自动创建额外网络、放开防火墙或变更组织策略。连接器需能访问 Google API 和 SQL 私网 TCP 3307。VM 与 SQL 跨区，避免长期用 VM 代理业务。
- SQL 使用 beta 标签、无公网 IP、强制连接器、保留最小规格及删除保护。实例归属、私网、规格、密钥角色和备份复核后，通过 PRIVATE 连接器使用迁移身份创建其拥有的 PG15 数据库，应用身份只获得必要权限。导入摘要防止重复。源图片保持不变，目标对象按代次及校验值批量复核，待补清单存放在 fish-assets-review.json。
- 镜像沿用现有 tools.lock 中的连接器及 pg8000。原 Python 服务的非移动端数据库配置不变。Artifact Registry 使用不可变标签和摘要。Cloud Run 使用 Direct VPC egress 和 IAM，私网流量走子网，不创建常驻 Serverless VPC Access 连接器。保留 HTTPS 调用地址，不允许匿名访问。
- 验收覆盖匿名拒绝、服务身份和镜像、数据库健康、双账号隔离、昵称、头像、隐私、密码、鱼获上传/幂等/分页/删除、所有返回鱼种的详情封面字段一致性。合成测试可能保留测试账号和图片。45 个待补对象不视为已恢复。失败尝试冻结新写入并区分实际冻结响应和普通 503；冻结不会停止 SQL 和存储费用。不会自动切换手机端、部署管理后台或开放生产流量。

## 证据

根目录 ~/yujian-backend/evidence/gcp-r3/。失败时读取根目录 blocked.json 的阶段、异常类型、位置及可用的脱敏原因。成功以目标项目子目录 verified.json 和当前验证成功输出为准。只共享脱敏摘要。涉及新资源操作被组织策略拒绝时由管理员复核，禁止删除 state.json 绕过归属校验。真实部署和账单以 GCP 现场为准。
