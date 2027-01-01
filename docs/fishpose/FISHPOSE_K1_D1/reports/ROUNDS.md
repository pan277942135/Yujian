# 开发验证记录

## B1 专库与坐标

起点 ece2642，origin/main 与 merge-base 均为 b91774f。当前树原有工作已提交且无在途变更。校验 SHA256SUMS、仓外 verify.py 的 38 项哈希、六组合成观测和 29 条定义。初次缺 Node 未执行，后用 Playwright 自带运行时复测通过。工作流触发检查仅 ci.yml 匹配本分支。原合同所列九个旧测试文件在隔离 SQLite 基线 34 passed。专库拒绝旧路径，显式迁移、归档恢复及几何单元测试见 tests/fishpose/test_storage.py。尚未验收路由与人审。

## A 与 B2

[c6dcceb CI](https://github.com/pan277942135/Yujian/actions/runs/53217945181) success。D0.1 完整同口径重算两次，见 D01.md。规则与合成浏览器比对见 ENGINE.md。尚无真实授权任务或人工结果。
