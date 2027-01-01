# 现场只读作业卡

在本分支仓库根运行。先读 README.md。保留冻结文件，新适配放入 scripts/gcp_r36。若工作区缺依赖，无需装软件、启用 API 或做云变更，先覆盖可读范围。

```bash
bash docs/backend/gcp-r36/start.sh offline
bash docs/backend/gcp-r36/start.sh observe
```

第一条为离线自测与空白工作表。第二条复测后用当前已授权 gcloud 会话核实项目编号、Cloud SQL 实例元数据、asia-east1 Cloud Run 服务和可见 SQL 挂载。只读 GET，令牌只在进程内，拒绝跳转。不会修改 gcloud 配置、启用 API、读取服务密钥、下载镜像或请求业务写入口。只在已有明确授权的 libpq 只读服务别名 R36_OLD_SERVICE 和 R36_NEW_SERVICE 指定时分别执行对应数据库查询，未提供则跳过该库。不得把连接串、密码或令牌写入命令行、仓库或报告。

- 先检查既有访问配置是否提供可信只读服务名称与项目实例映射。服务须经原 VM 已获准的安全连接，禁止为审计创建角色、开放端口、复制密钥、改网络或伪造凭据。无 psql 服务时若现有应用已提供获准只读查询通道，可实现兼容查询适配；不得借用生产写密钥、调用 Secret Manager 取值、导入会执行启动迁移的应用。不得因实例与数据库同名而认定归属。
- SQL 只执行 queries.json 已列的 SELECT。事务 REPEATABLE READ READ ONLY，验证库名，语句上限12秒，锁等待800毫秒，每组单独连接，超过10000行按不完整处理。不得放宽限制扫大表，遇高负载或锁超时暂停该项。catalog 失败停止该库。估算 -1 表示未知；RLS、缺表、权限、口径及分区都可能影响结果。不存在同一时点保证。active 按 reader.effective 提取绑定候选，extra_roles 只算显式角色。设备读取、图片解码和语义正确性另验。
- prior.py 只读取 ~/yujian-backend/evidence/gcp-r3/新项目ID/ 下的 manifest.json、inventory.json，汇总历史前缀、代次记录规模和清单指纹。禁止读取 history.jsonl、备份、对象内容和生产用户记录。历史命中不能充当当前可读性。
- 默认不执行 buckets.list、objects.list、不创建库存报告、不发媒体 GET。先复用已经导出的完整库存、授权的已有审计数据和账单摘要。没有现成清单时说明覆盖缺口，集中估算增量请求、费用与页数。只有本人另行明确批准计量范围后才可用 audit.py --cloud --db --buckets 或 --pages N（附带 --cloud，1至50页/白名单桶，最多1000项/页）。桶归属不符即跳过。不能用循环绕过预算。前者只查桶清单，后者仅列当前对象元数据，不含历史版本和软删除；新增桶、更多区域、超页、权限不足明确标为未覆盖。达到页限且仍有 nextPageToken 则丢弃该桶不完整清单，不能累计为全量。Google Cloud 将桶列表和对象列表列作 [计量操作](https://cloud.google.com/storage/pricing)，零新资源不等于绝对零账单。
- 结果在 ~/yujian-backend/evidence/gcp-r36/audit-随机值/。认准最后的 LOCAL_OUTPUT，前面的临时目录仅测试。inventory.json、r3-historical.json 及 sheets-* 私有，包含内部资源标识，严禁上传。对象名按单次随机 HMAC 标记，跨次不可拼接。join.py 可从同份 inventory.json 重做表。roles.csv、tables.csv、lineage.csv、coverage.csv 是工作底表。NO_ROW_IN_SCOPE 代表查询范围内无行，UNVERIFIED 代表没有可靠匹配；LISTED 仅代表列表命中。不可从零行推断实际无数据。
- 退出0仅表示所选步骤完成。3表示部分证据缺失或暂缓（包括默认禁用计量列表），继续独立项，不要自动反复运行。其他异常先修本地工具。所有云端证据必须按来源分开验证；GitHub 只发已脱敏、已复核的聚合结论和工作成果。不得回传未经审核的文件。不得启用 yj-power hold、常驻容器、训练作业或改变机器策略。
