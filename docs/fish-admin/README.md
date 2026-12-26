# 渔见 AI 鱼鉴资源管理中心 V1.0

**SPEC_PENDING · JAVA_E2E_PENDING · PRODUCTION_NOT_DEPLOYED**

本地运营演练和静态站部署验证可用。正式构建只显示访问锁定说明，不请求 Java。生产主机严格指纹检查下非交互 SCP 退出 255，既有身份未获授权。私有目录与已挂载交付位置未见有效文件。没有读取或写入现网数据。

## 运行

在 fish-admin-web 下使用 Node 22.22、npm 10、匹配 Playwright 的 Chromium、Nginx、Bash、Python 3、curl 与 OpenSSL。当前 GCP 目录先运行 `source .lab/env` 使用项目局部工具链。新机器准备上述依赖并在 npm ci 后运行 `npx playwright install chromium`。

- `npm ci && npm run dev` 后使用命令输出的 127.0.0.1 地址和 /fish-admin/ 路径。只监听回环，关闭该进程即结束。服务重启会重建数据。不要上传私人或真实业务图片。
- 搜索草鱼，打开工作台检查 00 封面和 01–05 卡序，点击槽位查看大图。样例图由 AI 生成并跨行复用，仅验证操作，不能用于物种鉴定。点击图像放大，可滚动查看局部。
- 选文件或拖放，可选本地优化。原文件不变。核对画面和知识内容后确认单槽发布。看到回读一致后才能判定隔离成功。恢复仅切换到上一对象，再次恢复可切回。待处理时先记录操作 ID 并刷新核对，禁止盲重试。
- `npm run verify` 依次执行格式、类型、单测、契约、构建、浏览器、Nginx。浏览器证据在 .lab/evidence，使用 `npx playwright show-trace .lab/evidence/flow.zip` 查看。开发服务与单测均使用独立样例协议。
- 生产接入工作见 API_MATRIX.md 及 BACKEND_GAPS.md。公司电脑需有批准的入口、可信 TLS、网络可达性、登录与角色授权。当前没有可访问的生产网站。

## 规格

隔离白名单为 PNG、JPEG、静态 WebP，12 MiB、单边 8192、1600 万像素。保留原件或按选择等比缩小，环图限制 720×960、知识卡限宽 1080，提示线 200/400 KiB。PNG 优化仍为 PNG，其他优化输出 WebP。模拟服务按需生成环图 240×320 以内、知识卡宽 180 以内的 WebP。约 50/30 KiB 为目标。没有 Java 多规格证据，未向生产发布派生图。前端识别异常仅作提示，服务端仍须重新解码验证。
