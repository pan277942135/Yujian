# Java 能力矩阵 · SPEC_PENDING
来源为合同 M1 观察记录。下表每行均仅观察路径。方法、必填参数与枚举、multipart 字段、认证和权限、响应包裹、错误码、ID 类型与版本均未知。未获 Java 源码或规范，无 Java 隔离验证或生产回查。路径占位符按原文保留。

能力 | 完整路径 | 本机独立协议验证目标
---|---|---
公众列表与详情 | `/api/v1/fish/species` | 列表、详情投影
公众列表与详情 | `/api/v1/fish/species/{speciesId}` | 列表、详情投影
公众列表与详情 | `/api/v1/fish/species/{speciesId}/detail` | 列表、详情投影
管理列表和单鱼种 | `/api/v1/fish/admin/species` | 独立单槽流程，无等价性推断
管理列表和单鱼种 | `/api/v1/fish/admin/species/{speciesId}` | 独立单槽流程，无等价性推断
图鉴封面与知识卡 | `/api/v1/fish/admin/species/{speciesId}/cover` | 独立单槽流程，无等价性推断
图鉴封面与知识卡 | `/api/v1/fish/admin/species/{speciesId}/cards` | 独立单槽流程，无等价性推断
图鉴封面与知识卡 | `/api/v1/fish/admin/cards/{cardId}` | 独立单槽流程，无等价性推断
资产上传与预览 | `/api/v1/fish/admin/species/{speciesId}/assets/upload` | 独立单槽流程，无等价性推断
资产上传与预览 | `/api/v1/fish/admin/species/{speciesId}/assets/{assetType}/{assetKey}/media` | 独立单槽流程，无等价性推断
发布、完整度、公开媒体 | `/api/v1/fish/admin/species/{speciesId}/publish` | 独立单槽流程，无等价性推断
发布、完整度、公开媒体 | `/api/v1/fish/admin/species/{speciesId}/completion` | 独立单槽流程，无等价性推断
发布、完整度、公开媒体 | `/api/v1/fish/knowledge-media/{speciesId}/{assetType}/{assetKey}` | 列表、详情投影

## V1.2 公开接口观察 · 2026-12-26 UTC

仅诊断。外网 443 自签，无 SAN。临时指定所见叶证书读取匿名响应，身份未独立验证。无可信 HTTPS、管理规范或实现依据，以下均不能证明部署版本及 Java 写能力。

路径（相对 /api/v1/fish） | 方法 | 公开结果
---|---|---
/species | GET | HTTP 200，code 字符串 00000，data 为 20 行数组。id、name_cn、cover_image。image 与封面不同
/species/{speciesId} | GET | 草鱼和鳙鱼均 200，data 含 species、gallery、profile、fishing、videos、similarity
/species/{speciesId}/detail | GET | 两种均 200。追加 cover、cards、knowledge、dynamic。cover.image_url 对应列表 cover_image 和 species.cover_image。cards 使用 card_type、type、species_id、image_url、status，ECO 实际指向 03_ecology.png。鳙鱼有封面、cards 为空
其余十条 | 未确认 | 未请求管理接口，knowledge-media 未从详情观察到，方法、身份、限制及语义仍未知

两个样本公开详情未提供可证明管理版本的 cover_hero_image、cover_hero_version_id、cover_assets、knowledge_assets 或 publication_conflicts。缺失不代表空值或版本 0。绑定 id 不当版本号。七个响应实际引用的 HTTP 公共对象均返回 PNG，已离线解码并计算 SHA-256。候选页面屏蔽明文对象，需 Java 输出受控同源 HTTPS 媒体路径。原始响应和图片只在仓外私有目录。
