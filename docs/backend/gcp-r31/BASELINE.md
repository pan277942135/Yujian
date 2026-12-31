# 双仓源码审计

后端 pan277942135/Yujian @ 1fcd2930c14a263911d3e08d9a7e7713a3220d43
Android pan277942135/Yujian_App_Aistudio @ 6c33d8cc8565d5c83e572d3fc37c062888c64ec1

| 证据 | 当前行为与接入风险 |
|---|---|
| scripts/gcp_r3/deploy.py | --no-allow-unauthenticated，Client 使用 X-Serverless-Authorization，客户端配置示例指向私有服务。仅供上游调用，不能直接用于手机。 |
| app/mobile.py | 路由含 auth、me、users/me、catches 和鱼鉴；反馈及推理另外要求 X-YuJian-Ingest-Key。应用层 JWT 与运行身份必须分离。 |
| app/auth_api.py | PATCH 支持 profile_version 和冲突，头像地址为鉴权媒体路径。 |
| app/catches_api.py | list_catches 支持 limit 1–100 与 offset；能力依赖表结构、权限、对象读写，R3_MOBILE 关闭 B 面新生成。 |
| scripts/gcp_r3/business.py | 复用真实合成账号业务断言；对新入口不要使用 deploy.Client。 |
| app/build.gradle.kts 与 application-core/build.gradle.kts | 两处均存在默认 https://81.71.1.11 及三项 URL 回退链，另有 YUJIAN_FEEDBACK_INGEST_KEY。 |
| application-core/src/main/java/com/yujian/ai/auth/AuthRepository.kt | 更新仅发 nickname，未传 profile_version，私有头像加载链需独立验收。 |
| 同目录 catches/CatchRepository.kt | 已有能力检查、按键回查及媒体核验；listCatches 单次仅带 limit，必须追踪调用方并覆盖第 101 条。 |
| 同目录 knowledge/FishKnowledgeRepository.kt | 使用 FISH_KNOWLEDGE_BASE_URL，列表与详情分开解析，需验证相对图片路径和缓存。 |

routes.csv 基于后端 docs/backend/gcp-r3/delivery/clients.csv 提取，新增 R3.1 策略。来自 R3 的客户端备注仅作历史参考。启动时重新生成实时接口并逐项比对。R3.0.2 私有验收结果由所有者提供，未证明公开入口或 Android 真机可用。
