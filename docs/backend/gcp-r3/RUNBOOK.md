# R3 执行说明

在 GCP 原后端 Codex 会话执行 START.txt。该会话负责定位或克隆仓库并实现合同要求。现有资源包提供只读预检、离线路由对照和测试，不包含已部署实例。scripts/gcp_r3/run.sh 是开发交付目标。

## 仅当 Codex 不能联网

在原 VM 的普通 SSH 终端、已同步 main 的 Yujian 仓库根目录运行下列一条命令。无需 Cloud Shell。若 CLI 缺权限，保留报告，勿将密码或 token 贴到聊天中。

    python3 docs/backend/gcp-r3/preflight.py

默认发现 gcloud 当前项目，不能推断它就是新项目。R3_PROJECT 可显式指定目标 ID。退出 3 表示需核对未指定目标、权限或缺失项，继续离线开发。退出 0 仅说明基础元数据可见。查看 ~/yujian-backend/evidence/gcp-r3/ 下本次 preflight.json。只查 gcloud 当前身份、项目、计费关联、已启用服务、备份元数据及七个前缀的首项；不证明可下载、赠金适用、运行身份可用或数据完整。读取对象列表可能产生少量请求费用。

- 旧项目 gemini-api-project-503706，原服务 yujian-model-factory-console，asia-east1。
- 备份候选 gs://yujian-db-export-gemini-api-project-503706-20261013125739/yujian_registry_20261013_125739.sql.gz。若不可见，核对实际对象和授权，不自动选最新文件。
- 旧资源 gs://yujian-model-factory-571785698442/。源账号仅授必要读取；目标运行服务只使用复制后的业务数据。
- 历史数据库实例 yujian-registry，库 yujian_registry。禁止将旧连接串、签名密钥直接复制到测试环境。
- 受限环境预先生成私有恢复计划，包含来源代次、目标项目编号、地域、资源规格、费用区间、授权范围及回滚版本。生成计划与执行时二次比对，变化即停止写入。

## 离线检查

    cd docs/backend/gcp-r3
    sha256sum -c SHA256SUMS
    python3 -B -m unittest -v test_kit
    python3 -B routes.py /path/to/openapi.json

routes.txt 为 23 条历史对照和 2 条媒体路径。以新客户端调用补充。路径参数名称归一，缺项退出 1；别名如无客户端依赖可记录依据后处理。字段、鉴权、响应语义另测，不以路径命中判通过。
