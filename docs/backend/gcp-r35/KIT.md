# 冻结资源与复现实验

在仓库根执行。无需重新上传 HTML、安装云工具或重新授权。

```bash
D=docs/backend/gcp-r35
python3 -B "$D/prepare.py"
python3 -B "$D/replay.py"
```

首条只需 Python 3 标准库，按 SHA256SUMS 核对资源，拼合 frozen/ 下35个 gzip 分片、解压并逐项核对图像与键，在独立临时目录打印 HTML 路径。不要改写分片、把它们送进 Docker 或作为站点静态文件。第二条需 Python Playwright 与 Chromium，可用 R35_CHROME 指向已安装的浏览器。回放仅访问离线文件，创建三种尺寸各15张参考图，测试了替换、模拟发布、模拟回退、缩放、17行筛选、90徽章、游动暂停和保存。1440×930、1024×768、390×844 均已通过原型回放。该脚本使用原型内部函数切场景，产品另写面向用户可见控件的端到端测试。

- baseline.json 是核对文件及 Git blob ID。git diff b91774f..origin/main -- app/admin_r32 app/admin_r33 app/fish_knowledge scripts/gcp_r32 scripts/gcp_r33 用于识别并行变动。
- slots.csv 的 original_sha256 指两份恢复 ZIP 的 PNG，demo_sha256 指原型压缩预览。assets.csv 是20标准鱼体、20动态依赖、90徽章。连同119个鱼鉴预览共229份嵌入图像。extract.py 可按稳定键生成隔离测试文件。原件包未随本公开分支复制，避免误作发布源。需要原件时按 archive/member/摘要匹配，不以预览替代。
- acceptance.tsv 复制至单独回执目录再填写。截图与日志留在私有证据目录，只提交脱敏摘要。沿用原 R3.3 OWNER.md，核对 docs/reports/MAIN_CLOSURE_09/R015.md、R021.md、Slots.tsv。
