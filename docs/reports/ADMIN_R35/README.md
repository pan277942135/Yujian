# R3.5 独立分支验证

## M1

- 远端与本地起点 818e239，main b91774f。baseline.json 全部 Git blob 一致。push 触发器无 codex/admin-r35。
- 在仓库根使用 python3 -B docs/backend/gcp-r35/ 下的 prepare.py、extract.py 和 replay.py。校验 229 图，离线 Chromium 三尺寸各 15 场景回放通过。仅作参考。
- bash scripts/gcp_r33/owner_test.sh 在回环 PG15 与合成桶完成虚拟通行密钥登录、上传、刷新、核对、发布、刷新、回退、刷新，返回 c1。浏览器请求在本地拦截。原 fixture 的媒体读取出现 KeyError，不能据此证明当前图可显示。
- 首版矩阵使用授权 slots，IAM 保留旧列表。仍需补批量、记录、扩展资产、业务联调和对图。未执行云端变更。
