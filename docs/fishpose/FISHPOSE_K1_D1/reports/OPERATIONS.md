# D1 隔离预览与交接

仅供单人合成练习。线上未发布。使用独立浏览器配置，避免同主机不同端口共享登录 cookie。当前工作机端口 8417 仅监听回环，使用原有私有 SSH 通道转发，不打开防火墙。密钥仅在主机本地读取，禁止发送到对话、提交或转给其他审核者。临时工作目录在主机清理后需要重建。

在本机执行 `ssh -N -L 8417:127.0.0.1:8417 <既有工作机别名>`。主机上在私有终端读取此次预览密钥 `cat "$(cat /tmp/fpk1path)/preview/console.key"`。访问 http://127.0.0.1:8417/login ，登录后打开 /legacy 顶栏「鱼体姿态实验室」，或直达 /legacy/fishpose/review 。确认显示「合成练习」。切勿输入生产密钥。

1. 进入快审，每页 24 条。点击图片微调，H 切头尾，B 切背侧，1–9 选点，方向键调整。保存草稿后刷新检查续审。核准前逐点检查可见性。方向已审与六点完整分开计数。
2. 本页选择安全项，二次确认只提交方向，检查跳过项及原因。撤销也写入新修订。签名过期需刷新重选。按问题筛选仅作用于已加载页，其他人更改排序期间建议刷新核对实例。
3. 姿态集合内预检，人工确认合成版本后才能导出。训练仅说明。预览没有第二个人员身份。真实队列未放行。

## 在仓库根重建

使用安装项目依赖、Pillow、Playwright 与 Node 的独立 Python 环境。当前主机可使用 /tmp/fpenv/bin/python。首次启动仅初始化新目录中的两个 SQLite 文件。复用时先检查目录路径和权限。加 --readonly 可只读访问已建姿态库。

~~~sh
umask 077
PRIVATE=$(mktemp -d)
export PRIVATE
python -B -m scripts.fishpose.preview "$PRIVATE" --port 8417
~~~

前台 Ctrl+C 关停，本次后台通过 `tmux send-keys -t '=fishpose-k1-d1:' C-c`。重启时将 PRIVATE 指向原来的预览目录。正常应用默认关闭模块，FISHPOSE_ENABLED=1 才开启，FISHPOSE_READONLY 默认只读。预览脚本清空继承配置，仅开启 FISHPOSE_ISOLATED=1 和 fixture，拦截外部 Python 套接字连接及非登录、非实验室修改请求。切换真实来源直接拒绝。不得将此单身份方案当作多人授权。

## 专库迁移和回滚

停服务后，在独立 shell 设置以下环境。首次可用 upgrade 创建专库，已由预览脚本执行。正常停用将 FISHPOSE_ENABLED 设为 0。以下后两条是分别执行的离线归档和恢复操作。归档前须妥善保管上次 .backup 和 .offline，工具拒绝覆盖。恢复从 .offline 改名并检查完整性。附件和导出目录保留原私有权限，随专库同步备份。绝不将路径指向旧库。

~~~sh
export REGISTRY_DB_URL="sqlite:///$PRIVATE/legacy.sqlite3"
export FISHPOSE_DB_URL="sqlite:///$PRIVATE/fishpose.sqlite3"
python -B -m app.fishpose.storage upgrade --isolated
python -B -m app.fishpose.storage offline --isolated
python -B -m app.fishpose.storage restore --isolated
~~~

## 真实放行前

- 数据方在私有环境配置只读登记投影和撤权记录，核对用途、留出、旧调参曝光、连拍及近重复闭包，先在独立权限下复核非测试图。见 D01.md。
- 工程方补齐真实身份映射、逐请求撤权校验、真实图只读适配及任务接线。核实本地运行时许可并锁定清单，或核对已有授权蒙版。见 ENGINE.md。单改开关无法启用真图。
- 审核负责人指定两名独立审核人和裁决人，冻结前逐项复核。20 张共需 40 次独立签署，未获授权不得分发。验证集独立保管，测试集不得打开。无人工真值的成功率、角误差和时长均未评估。
