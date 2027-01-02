# D1.1 分轮记录

2027-01-02 UTC。初始 7caaed0，merge-base 与 Yujian main 均为 8656ae7，Android main a2fdcea。两期包校验通过，D1.1 自检 51 项、SOLO 及服务端冻结路径无差异。独立 worktree，Python 3.12、清空继承配置、SQLite，FISHPOSE_PARITY=1，合同第八节 pytest 基线 58 passed、5 warnings，57.67s。服务端增量首次回归 58 passed、5 warnings，51.60s。旧版审核与导出保持合成隔离，新增单人修订、独立会话、准入及持久任务。未测真实图，不计签署。

## 01:06–01:12 UTC 增量验证

- [1f3a8d1](https://github.com/pan277942135/Yujian/actions/runs/53227162085) success，单人审核、授权与作业。
- [90685e8](https://github.com/pan277942135/Yujian/actions/runs/53227313856) success，个人登录、隔离进程和 Android 适配。
- [54d6e04](https://github.com/pan277942135/Yujian/actions/runs/53227487269) success，D0.2 和单人前端。合同 pytest 103 passed，5 warnings，65.04s。浏览器用 scripts/fishpose/browser.py，切换 100 次 P95 158.1 ms，草稿 30 次 P95 137.1 ms，54 张旧表摘要不变。
- 检查发现作业恢复、人工框与生产得分混淆、缺媒体回执与任务准备中误列失败等问题。新增租约及输入漂移恢复、个人口令轮换校验和限次回归。无分数的人工框仅在真实几何、实例及规则安全判定全部通过时允许单图审核，禁止批量。不能视作生产评分通过。
- 首次 2× 拖动检查因刷新后浏览器已释放旧响应而失败，改为刷新前提取回执，不改变几何阈值。隔离复测通过。脚本使用合成测试目录，禁止针对真实审核目录执行。
