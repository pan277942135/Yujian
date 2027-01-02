# 单人审核服务交接

## 访问与凭据

仅限既有私有主机，回环地址经已授权 SSH 转发。没有现成获准的私有 HTTPS 路由，普通手机直达为 BLOCKED。端口与本次目录仅在私有回执给出。不要更改防火墙或把进程直接暴露给公网。

服务路径 /legacy/fishpose/review。无会话跳至 /login，输入私下保管的个人口令后固定返回本人快审。也可经 /legacy 顶部唯一入口。使用独立浏览器配置以免同主机不同端口共用 Legacy cookie。校验服务 /health 的 mode 为 approved_readonly，并检查页面为真实开发图。真实空队列不会回落合成。登录有效期 1 小时，5 分钟内 6 次失败后限流。顶部注销清除会话。账号文件停用或更换凭据后原会话失效。口令文件为一次私下交接用途，接收后由本人安全保管。

## 进程及配置

在仓库根、隔离 Python 环境执行。PRIVATE 必须是原有持久私有盘上的独立绝对路径，目录权限 0700，文件 0600。首次由受控服务管理员预置唯一个人凭据，已配置时不要再次执行 provision。SUBJECT 是授权登记绑定的同一主体。不得使用生产环境文件。

~~~sh
umask 077
python -B -m scripts.fishpose.private_review "$PRIVATE" --provision "$SUBJECT"
python -B -m scripts.fishpose.private_review "$PRIVATE" --port "$PORT"
~~~

本次预置身份为单用户服务本地账号，尚无该身份的真实数据授权。服务端核验个人会话及 Legacy cookie，禁用代理头，Origin 和会话 CSRF 校验写操作。独立进程仅初始化私有 Legacy 空库表结构，停用原 startup 中的池请求 worker、物种初始化和模型加载。仅本地单实例运行。预览限制其他旧业务页面，旧业务兼容测试在另一套隔离预览执行。

按 [D02](D02.md) 设置专用只读登记连接、受控投影、桶和批次。可使用已有只读 ADC，进程仅保留显式 GOOGLE_APPLICATION_CREDENTIALS 等白名单配置。按 [PARITY](PARITY.md) 补齐已授权运行包和 FISHPOSE_MAGIC_DIR、FISHPOSE_MAGIC_MANIFEST_SHA256。安装匹配的 Chromium 和 Node，重启时必须带入批准的配置。当前运行进程未配置真实来源与模型。不要传递密钥到聊天、浏览器脚本或 Git。

## 恢复与停用

服务循环在没有待办时每 60 秒查询一次。独立 fp_work 持有作业，租期 180 秒，30 秒续租，进程重启后回收过期租约。失败项单独重试，旧人工版本受保护。撤权时先在授权源撤销并更新私有投影；投影不可用则拒绝读取。停止服务用前台 Ctrl+C 或对应 tmux 会话发送 C-c。停止后保管专库及审计，不覆盖旧注册库。只读复查用同一命令加 --readonly。

停写后在独立维护 shell 指定 FISHPOSE_SOURCE_MODE=approved_readonly、FISHPOSE_DB_URL=sqlite:///$PRIVATE/fishpose.sqlite3 和隔离的 REGISTRY_DB_URL=sqlite:///$PRIVATE/legacy.sqlite3。运行 python -B -m app.fishpose.storage offline --isolated 生成独立备份并归档，restore --isolated 从离线归档恢复且验完整性。备份账号与配置采用私有保管策略，禁止复制活动会话到其他环境。老版专库只允许在 fixture 模式显式升级，真实模式必须用独立新库。停用后不将生产服务指向预览库。
