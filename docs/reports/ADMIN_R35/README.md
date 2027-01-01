# R3.5 独立分支验证

## M1

- 远端与本地起点 818e239，main b91774f。baseline.json 全部 Git blob 一致。push 触发器无 codex/admin-r35。
- 在仓库根使用 python3 -B docs/backend/gcp-r35/ 下的 prepare.py、extract.py 和 replay.py。校验 229 图，离线 Chromium 三尺寸各 15 场景回放通过。仅作参考。
- bash scripts/gcp_r33/owner_test.sh 在回环 PG15 与合成桶完成虚拟通行密钥登录、上传、刷新、核对、发布、刷新、回退、刷新，返回 c1。浏览器请求在本地拦截。原 fixture 的媒体读取出现 KeyError，不能据此证明当前图可显示。
- 首版矩阵使用授权 slots，IAM 保留旧列表。仍需补批量、记录、扩展资产、业务联调和对图。未执行云端变更。

## M2

- M1 af0fbba 的 gh run list 为空，NOT_TRIGGERED。
- 本地预览命令为 bash scripts/gcp_r35/preview.sh，需 Docker、PG15 bookworm、指定 R33 read 本地镜像与 Python Playwright Chromium。仅回环 8395，浏览器拦截转送，虚拟密钥，退出关闭容器，私有临时目录保存截图。不要将测试装配部署到云端。
- 新增 PG15 r35_lab 隔离库。迁移两次、停用、恢复顺序执行。原角色无新增授权。使用不可变 bytea 版本，不调用云桶，部署需另审存储成本及容量。生产未配置 engine，扩展操作默认拒绝。合成预览仅为 v0，禁止作为发布或回退目标。
- 首轮浏览器确认 120 格、17 行缺原图、图片解码、缩放，20 鱼体和 90 徽章，动态参数 1.7 刷新保留。透明合成 PNG 分别对鱼体、徽章两次存草稿、通行密钥发布、刷新与回退通过。首轮修正品牌折行、导航与四卡图标。
- bash scripts/gcp_r35/build.sh 固定本地基镜像，Web 和 Writer 文件逐一 sha256sum -c 通过。没有上传或运行生产镜像。首轮 Web 9b61994c0d82，Writer 62298e40d301。

## M3

- M2 41a0abf 无匹配 Actions，NOT_TRIGGERED。
- 隔离浏览器复测 45 个截图点，用户跨页列表首屏 20 行导出、档案备注刷新、合成账号停用与恢复二验、关联鱼获、复核标记刷新、批量平铺选图与错误文件、草稿核对和记录入口通过。首次 CSP 阻止测试 eval，已改为控件等待。修复编辑器文件输入顺序后 R33 owner_test.sh 再通过。
- scripts/gcp_r35/mobile.sh 将断网 PG15 的两次封面发布、一次回退快照送至独立 SQLite ORM，实际列表、完整详情和媒体函数使用模拟桶。按转码后 derived_sha256 对照字节，原件 sha256 另列。首次检查混用了两类摘要，修正后快照回放通过。未接入任何真实设备。
- conflicts.tsv 按 R015 生成 68 行。candidate_sha256_prefix 是原件候选摘要，R015 没有线上对象指纹，明确留空标识。没有向线上请求补取。
- 待验视觉边界、安全负例、异常恢复与完整 CI。独立库仅在合成环境启用，账号操作只触达隔离身份表。
