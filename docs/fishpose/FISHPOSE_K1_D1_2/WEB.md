# FishPose D1.2 · 统一后台线上回执

2027-01-02 UTC，代码 [5ad80b1](https://github.com/pan277942135/Yujian/commit/5ad80b1bec4540eb41b89156dd7c63628041dc3e)。本次授权替代 RELEASE 和首份 DEPLOYMENT 中的独立域名、独立公网证书及同机反代要求。数据用途、撤权、本人独立审核和不训练等限制继续生效。

## 本人操作

1. 打开[姿态快审入口](https://yujian-r32-web-675975160410.asia-east1.run.app/fishpose/)，选择已绑定的后台通行密钥，或展开「使用个人审核口令」输入原 FishPose 口令。请勿向他人发送口令或配对码。也可从原后台页头进入。
2. [正式队列](https://yujian-r32-web-675975160410.asia-east1.run.app/legacy/fishpose/review)仅显示当前获准的开发鱼获。无样本时仍可点「合成练习」。练习页有独立标记，练习确认不计入正式数据。
3. [合成练习](https://yujian-r32-web-675975160410.asia-east1.run.app/practice/legacy/fishpose/review)中可切换标记原图与分离鱼体。点微调后拖动错位点，确认后继续下一条。保存后可立即撤销。点「返回正式审核」切回真实队列，离开时注销。

## 验收边界

- 公网 HTTPS 登录页和原首页均返回 200。原后台首页与切换前内容一致。未登录读正式 API 返回 401，跨域登录返回 403。真实个人口令登录、正式空队列、切换练习和注销均在公网连接上实测。仅持审核口令访问管理后台会被重定向登录。已验证原通行密钥登记存在、线上挑战返回且 RP 匹配。本人设备签名及凭此身份进入快审尚需本人实际操作。
- 合成练习库有 48 条样本及 48 条 R3.1 预标，蒙版为程序生成。390×844 浏览器视口实测页面显示、查看分离图、确认、撤销、微调、拖动、保存和接口回读。首次发现跨区域请求尚未结束时点击撤销无效，已在保存完成前禁用按钮，线上复验通过。三次练习写入均用正常撤销操作恢复，保留练习历史。最终 48 条均待审。未把浏览器移动视口计为线下实体手机。
- 正式库审核 0/20，鳜鱼 0/8，分离、预标、人工版本各 0。前轮 MagicTouch V2 INT8 和 MediaPipe 1.5.0 仅在隔离合成输入实跑，未通过真实同图 Android 对照。未借用应用凭据取图、签署或训练。
- 服务身份下启用浏览器回放，FishPose 与原管理读取合同共 83 项通过、15 个子测试通过、5 条弃用告警。后台 [ci](https://github.com/pan277942135/Yujian/actions/runs/53240456793)、[R3](https://github.com/pan277942135/Yujian/actions/runs/53240456984)、[R3.1](https://github.com/pan277942135/Yujian/actions/runs/53240457203) 独立跟踪。

## 部署与回退

复用现有 Cloud Run Web 服务和 VPC。分流前核对原容器入口代码，保留原运行身份、写入桥、通行密钥与访问策略。新镜像仅叠加 Web 适配器、入口、登录脚本与内网 TLS 公共证书。未新建云服务、负载均衡器或数据库。现有资源的运行、流量及存储仍按原计费规则。审核和练习依赖原云机在线。

- Web 修订 `yujian-r32-web-fp-f7c071ae38ce`。原修订 `yujian-r32-web-owner-227e743be021`。若需回退，先复核当前流量及有无后续修订，只在仍为本次修订时将原修订恢复至 100%。恢复原私有服务启动配置及版本，保留所有数据库和已提交记录。
- Web 接入点是 `app/admin_r32/web/fishpose.py`。后续后台整合保留稳定 URL，接入现有会话校验、撤销和独立本人授权映射。服务器保管通行密钥分支的审核票据，个人口令走独立受限 Cookie。内网 HTTPS 仅信任固定服务身份与指定 audience，后端再次验证审核账号。练习进程仅监听回环，无正式数据绑定。正式与练习使用不同数据库及请求前缀，持久化目录和证书均在仓外。
- 新版本必须保留 Web 到原主机的私网连通。更新证书或内部地址时同步修改固定 TLS 信任和私密连接配置，禁用任何跳过证书校验的方案。先验证未授权内网调用被拒绝，再通过真实 Web 域名核验登录和权限。

## 真实开发集还需提供的绑定

数据项目为 `gemini-api-project-503706`。仅需向运行方交付已授权的私有配置位置，无需传图。仓外绑定如下。

1. [Cloud SQL](https://console.cloud.google.com/sql/instances/yujian-registry/overview?project=gemini-api-project-503706) 的 `yujian-registry` 没有发现专用姿态只读连接。请数据库负责人为角色提供数据库 CONNECT、public USAGE 和 [审计查询](../../../scripts/fishpose/audit_registry.py) 所需的 image_assets、batch_crop_reviews 列级 SELECT。用安全连接方式私下绑定 FISHPOSE_AUDIT_READONLY_DSN。禁止写权、开放公网数据库端口或复用应用账户。
2. [数据桶](https://console.cloud.google.com/storage/browser/yujian-model-factory-571785698442?project=gemini-api-project-503706) 的三份来源清单代次已与私有目录核对。执行主机没有附加服务身份，需绑定可读取上述清单和获准对象的只读工作负载凭据，仅需限定范围的 storage.objects.get。管理后台的媒体读取权限不能替代此项。
3. 数据负责人按 [D0.2](../FISHPOSE_K1_D1_1/reports/D02.md) 提供 FISHPOSE_ACCESS_FILE 和 FISHPOSE_ALLOWED_BATCHES。须绑定本人、目标与用途、有效期、来源许可、历史分区与曝光、近重复及审核版本。先放行一张即可启动，随后按配额准备 20 张。历史 1,314 条候查目录仅用于核对，不自动放行。
