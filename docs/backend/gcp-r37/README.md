# 渔见 AI · R3.7 快速交付包

统一后台、鱼鉴、注册登录、跨设备同步共用一个执行任务。只运行下方一条命令。它从原 VM 的后端检出目录启动，在独立目录准备双仓、校验并导出完整 ZIP、初始化可续跑台账，然后进入 GCP Codex。无需下载和重新上传图片。

~~~bash
(
  set -e
  cd ~/yujian-gcp-r3
  git fetch origin codex/unified-admin
  f=$(mktemp)
  trap 'rm -f "$f"' EXIT
  git cat-file blob FETCH_HEAD:docs/backend/gcp-r37/start.sh >"$f"
  test -s "$f"
  bash "$f"
)
echo "R37 退出码=$?"
~~~

- [开发合同](CONTRACT.md) 定义唯一业务存储、工作顺序、账号迁移及发布一致性。执行入口为 [START.md](START.md)，部署和回退见 [RUNBOOK.md](RUNBOOK.md)。
- [目标](targets.json)、[源码基线](source.tsv)、[存储归属](storage.csv)、[31 条接口](routes.csv) 与 [角色映射](role-map.csv) 将工作限定到已有实现。31 条含两条保持拒绝的路由。
- [120 个槽位](slots.csv) 是开发起点。13 项历史可读，68 项定位到旧链接冲突。17 项 ECO 缺失、19 项封面无绑定、3 项草鱼卡待确定。来源对照覆盖 100 张知识卡和 19 张封面。草鱼已有生效封面，mud_carp 缺封面原件。
- [38 张候选图](candidates/) 保留源宽高，WebP 质量 90。包括 17 张 ECO、18 张封面及 3 张草鱼待核卡。original_sha256 是原件比对值，candidate_sha256 校验包内衍生物，源缺失行保留历史期望值。不能用二者替代线上版本校验。已有可读对象优先复用，候选需经核图与授权发布。不要把开发包直接作为 App 图床或整体同步到云。
- [42 项验收](acceptance.csv) 与 120 槽进度单独保存在私有证据目录，默认 NOT_RUN。重入保留结果，回归只更新受影响行。验收证据为该目录内相对路径，build 填入可追溯的实际修订或构建摘要。不得把凭据和用户信息写进公开文件。

## 启动器续跑

本地克隆会从种子仓库的本地分支生成 origin 跟踪记录。若本地 main 领先或分叉，启动器仅在独立工作区校正对应的远端跟踪记录。首次创建 Android 任务分支时优先采用已有的远端任务分支，否则从 GitHub main 开始。已有工作分支只在干净且可快进时更新。保留种子目录、本地提交和未提交改动，无远端强推。失败时保留原始 Git 提示和阶段信息。

本地回归命令为 bash test_launcher.sh，使用临时 Git 仓库和 file 协议，模拟本地 main 分叉及带未提交改动的断点续跑，不访问云端。

## 配套工具

在本目录运行，Python 3.10 以上。媒体解码使用项目环境的 Pillow。启动器将本目录的已提交版本导出至证据目录的 Yujian_R37_Kit-短提交号.zip。ZIP 供离线交付，GitHub 仅保留一套源文件。

~~~bash
E="$HOME/yujian-backend/evidence/gcp-r37"
sha256sum --quiet -c SHA256SUMS
python3 -B kit.py check
python3 -B -m unittest -q test_kit
python3 -B kit.py init "$E"
python3 -B kit.py report "$E"
~~~

report 对缺少证据的通过项报错。对未完成项返回 3，仅用于汇总，不阻止其他开发。文件存在性不替代业务断言。

## 手机媒体验证

只有核验当前活动修订和公开回执后才运行。CFG 指向实际的 0600 mobile.json。config 只查文件与字段格式，不能证明部署。probe 只发匿名 GET，禁止跳转，核对同源路径、当前角色、绑定及可解码字节。先测青鱼和草鱼，最后一轮才加 --all。输出文件必须尚不存在。

~~~bash
python3 -B kit.py config "$CFG"
python3 -B probe.py "$CFG" "$E/media-$(date +%s).csv"
~~~

READ 仅代表该路径可读。需另对照真实发布摘要、当前生效版本、App 已渲染画面及同一 APK 的发布回退演示。出现缺口返回 3，修复后可用 --species black_carp 指定单鱼复验。工具本身不做任何业务写入。
