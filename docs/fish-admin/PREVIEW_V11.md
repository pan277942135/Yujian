# V1.1 独立体验站

V1.0 源码与生产锁定入口保留。GCP 实例内从 fish-admin-web 运行 `bash preview/service.sh start`，用 status 查看，用 stop 停止。依赖项目局部 Node、npm ci 的依赖和 tmux。会话 fish-admin-v11 监听 127.0.0.1:4177，退出 SSH 不会停止，虚拟机重启后需手动启动。使用 .lab/isolated，禁止将其部署到生产。npm run build 仍只向 dist 输出锁定版。

## 访问

实例所有者在有权访问该实例的 Google Cloud Shell 中执行交付的 cloud-shell.sh 内容。交付目录为 ~/yujian-admin/delivery/V11，仅在 GCP 实例存在。脚本包含这台实例的公开主机密钥，用于严格核验。不要在 Cloud Shell 直接引用实例目录。登录身份须能通过 IAP 到达 SSH 并读取项目目录。环境需要允许 SSH 本地转发，Cloud Shell 8081 及实例 4178 须空闲。若 SSH 主机指纹改变，先通过可信管理面核验再更新。

前台 SSH 命令运行会话网关 preview/gateway.mjs，向终端输出基于 WEB_HOST 的 HTTPS 地址。一次仅一个网关会话，保持 Cloud Shell 开启。Ctrl+C 断开，重连时重跑。Google 账号保护外层 Web Preview。网关仅接受配置的精确 Host 或明确的本地代理 Host，浏览器写入同时要求对应 HTTPS Origin 和自定义请求头。网关只转发鱼鉴静态页和隔离 API 到固定回环服务，不转发 Cookie 或 Authorization。未开放公网端口。访问根路径会重定向到 /fish-admin/。

数据为该实例内单个进程共享的临时样例，重连仍保留，停止后清空。仅用非敏感测试文件，勿上传真实业务图片。点击草鱼、六槽、选择文件、勾选两项核对、发布、确认回读、恢复上一版本。

## 验证边界

- npm run verify 通过 V1.0 的全部 36 项隔离场景和两项额外检查。正式构建另以 Chromium 验证访问锁定且不请求 API。
- bash preview/ssh-check.sh 使用当前用户独立的短时本机 sshd、临时密钥、严格主机校验和本机 SSH 转发。仅在空闲的 22271、14178、18081 端口及专用空白演练数据上运行。会改变草鱼样例版本并恢复原图。上传、回读、恢复和深链刷新通过。验证期间未修改系统 SSH 配置。
- 测试 Host、Origin、写入请求头和路径拒绝规则通过。VM 未配置可用 gcloud 账号或服务账号，IAP 尝试在登录前被拒。上述回环演练无法证明 Google Cloud Shell Web Preview、IAP 权限或公司网络可用性。需在用户自己的 Cloud Shell 会话中验证完整链路。
