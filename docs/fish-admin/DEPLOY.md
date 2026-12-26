# 静态站候选部署

本次只执行 `cd fish-admin-web && bash deploy/drill.sh`。使用当前 dist，随机回环端口、单 worker、临时测试口令及项目私有前缀。测试后只退出本次启动的 Nginx。演练配置由 drill.sh 生成，旧 API 为本地标记响应，未连接生产。accept.sh 默认 dry-run，--lab 只供此演练使用。

## 待授权操作清单

1. 校验 SHA256SUMS 后将静态包解压到独立工作目录 dist。确认 dist/index.html、dist/assets 和 version.txt。禁止把源码、测试图或 Node 运行时放入站点。
2. 运维核对现有 nginx-gateway 的只读绑定挂载、权限、server 与已有 location 优先级。挂载整个发布根以支持相对符号链接。宿主目录布局为 ROOT/releases/VERSION/fish-admin 和 ROOT/current → releases/VERSION。不能仅挂载 current 的解析结果。现场挂载尚未确认。
3. 从含 dist 的目录调用 `bash deploy/prepare.sh /absolute/ROOT VERSION` 与 `bash deploy/rollback.sh /absolute/ROOT VERSION` 预览准备和切换。只有将来独立审批后追加 --apply 才会在指定本机目录创建版本和原子切换。先记录旧 current 目标，保留旧版本。
4. fish.conf 放在现有 TLS server 内，@MOUNT@ 替换为容器内发布根，@ACCESS@ 替换为已审核的强制鉴权配置路径，未具备时使用含 deny all 的文件。禁止采用演练口令或信任外部请求头。确保正确 JS/CSS MIME、证书与缓存策略。管理 API 默认拒绝，若已有业务依赖必须先评审影响。不得覆盖现有 /api/、根路径或 App 公开读取。关闭直连绕过，验证 Java 授权和 CSRF 后另审开放。
5. 在同构隔离网关核对配置语法、匿名拒绝、深链、静态 404、指纹缓存、入口 no-store、写入限制、旧 API 与网关前后差异。正式配置启用及任何 reload 另行授权。本版本生产锁定，禁止作为已联调网站上线。
