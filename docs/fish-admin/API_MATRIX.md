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
