# R3.2 私有预览手册

## 所有者登录

需要安装 Python 3 和 Google Cloud CLI，在本人电脑的 Yujian 仓库根目录执行以下命令。选择已核验的项目所有者 Google 账号。请勿粘贴密码、浏览器授权码或令牌到聊天中。

```bash
gcloud auth login && python3 scripts/gcp_r32/preview.py
```

打开 http://127.0.0.1:8232/admin/ 。浏览器须支持 Fetch Metadata。程序只监听本机回环地址，只向固定项目后台的 HTTPS 地址传递 Google 签名身份，45 分钟后需重启代理。点击退出会清除页面并关闭本地代理，Google CLI 登录仍保留。要撤销本机 CLI 登录可执行 `gcloud auth revoke`，注意这会影响该账号的其他本地 CLI 任务。

当前为 PREVIEW。项目有组织，IAP API 未启用。组织域限制拒绝新增外部 Gmail 服务级 invoker 绑定。使用已有项目 Owner 继承的调用权限，服务 IAM 无直接绑定，后台再校验 Google 签名、签发方、时间、CLI 受众、已验证邮箱和固定 sub。管理账号与图片权限分开检查。公开入口和 IAP 登录均未启用。后续外部登录须由组织管理员确认外部 OAuth 客户端、访问策略及 IAP 服务代理权限，参见 [Cloud Run IAP 手册](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run)。不能通过放宽组织策略解决。

## 执行和验证

仅在独立 clone 根目录使用。不要与其他 R3.2 构建同时执行。所有命令均保留已有的 R3 和移动端资源。

```bash
bash scripts/gcp_r32/run.sh plan
bash scripts/gcp_r32/build.sh
bash scripts/gcp_r32/test.sh
bash scripts/gcp_r32/run.sh resume
bash scripts/gcp_r32/run.sh verify
```

plan 查询远端资源。resume 复用本次授权范围摘要、运行账号 UID 和镜像摘要。只读服务使用 Cloud SQL PRIVATE 连接器，连接上限由角色和进程池双重限制。迁移身份仅在独立授权检查进程中使用，密钥经标准输入传入。容器构建仅传 Dockerfile、依赖锁和四个只读文件。只有指定的四类对象前缀可用于预览，列表权限受对象名称条件限制。历史清单逐条查元数据，部署只传摘要、引用数和核验结果。未在数据库版本中出现的历史项显示最近部署核验值。

verify 对匿名、伪造头及所有者查询进行现场验证。验收需要人工身份和设备的项目保持未完成，汇总仍返回非零。原始证据在 VM 的 `~/yujian-backend/evidence/gcp-r32/`，不得入库。live.py 需要 Playwright、Chromium 和独占本机端口 8232，会以现有用户身份运行浏览器回归，仅保存遮盖身份的概览截图。browser.py 使用合成响应验证空态、重试与分页。两者要求 OUT 指向新的私有证据目录。

## 菜单对应

| 旧入口或数据 | 新菜单 | 边界 |
| --- | --- | --- |
| 平台统计 | 概览 | 真实用户、未删除鱼获、在册鱼种、可绑定槽位 |
| AppUser、UserPrivacySetting | 用户 | 昵称掩码、禁用状态、头像、关联鱼获、授权状态 |
| FishCatch | 鱼获 | 搜索、主图、B 面和业务测量值 |
| fish-knowledge、后台封面及卡片 | 鱼鉴 | 六槽、旧卡、版本、审核及图片预览 |
| 素材导入和历史差异 | 图片核查 | 对象指纹、引用数、当前及历史状态 |
| 发布、恢复、账号管理 | 独立演练 | 未对外提供写接口 |

仓库未发现可独立部署的 fish-admin-web。未挂载历史平台模板、训练及实验路由。历史版本可能缺少显式角色，无法验证绑定的卡片不计入生效覆盖。没有版本号的旧卡单列。主图和 B 面按用户前缀核验。缺图不补写。记录未按合成、历史和新增拆分。

## 回退与费用

`bash scripts/gcp_r32/run.sh rollback` 只回到本后台上个通过 HTTP 验证的修订。首次无前版时隔离后台运行身份。保留实例、桶、数据库、历史镜像与证据，不修改手机流量。回退前核对状态中的服务 UID 及修订。若权限漂移应先停止操作。

新增开销为 Cloud Run 请求、CPU、内存、跨区或外网流量、日志、镜像存储、Secret Manager 版本和读取、GCS 元数据及图片读取。最小实例 0、单修订最大 1、1 vCPU、512 MiB、并发 4。以每月一千次各一秒且互不重叠的请求估算，约消耗一千 vCPU 秒及五百 GiB 秒，另计启动及上述存储、网络和调用。未读取实际账单明细。未新建数据库、桶、负载均衡或常驻 VM。

## 写入和协调

rehearsal.py 仅使用本地 r32_rehearsal 临时数据库与内存模拟桶。测试限定合成鱼种和专用账号，验证状态机、图片解码、独立审核、条件创建、冲突、恢复和审计。未接入真实发布表、移动缓存或正式操作身份。真实写入须另行明确对象、时窗、授权人、回退版本和执行身份。不得为 reader 增加写权限。

通用 CI 的 tests/test_r3_private.py 导入 scripts/gcp_r3/deploy.py 时缺少 google.cloud.sql。由共享 CI 维护方协调安装匹配的连接器或沿用 R3 独立作业的锁定依赖。本次不改公共依赖、工作流或旧脚本。
