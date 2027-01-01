# D1 预标核及分离适配验证

## 测试范围

仅在本地合成夹具与包内离线 Demo 上运行。未打开历史测试图、真实照片或九项保留样本。未启动训练、取得新模型或改动原有服务。自动产生的候选不是人工标注。

- 已核对两份 SHA256SUMS。包内 38 个摘要、29 项定义、传递闭包、额外点及固定观测的六例三版回放均通过。快审 Demo 在 360、390、1280 宽访问、撤销与键盘检查通过。实际挂载页面另见集成回执。
- P01 通过。取 Chromium 渲染的六个合成画布的原始 RGBA，在 Python 中原样恢复后送入服务端规则核。6/6 紧框及保留率与 Demo 一致。R036、R2、R3、R3.1 共 24/24 的 route、why、h、d 相同，最大角差 0°，最大前三点投影偏差 0 工作像素。双端相似样本保持 REVIEW。无角度的样本核验双方均为空。
- P03 的内核部分通过。EXIF 1–8 用非正方形夹具核验，原图 1601×608 缩到 1280×486 或转置尺寸，两个轴分别还原。PNG 往返 6/6 字节一致。编辑器缩放、拖动与标注导出另测。
- 六幅服务端程序绘制的合成练习图包含横向、竖提、斜置、倒置、截尾、双端相似。该绘制器与浏览器的曲线栅格化有差异，不能把两套不同像素直接算成同图误差。追加一次编解码诊断，将这六张的 RGB 按 Pillow JPEG 质量 92 编码再解码，保留原 alpha。24/24 路线、方向与原因一致，20 项有角度输出，最大差 0°。此结论只针对这六合成实例。
- P05 的截尾夹具即使返回 TURN 仍有 EDGE 和 INCOMPLETE 风险，尾点为空，不可批审。对称图无候选。独立伪影令保留率低于 0.92 时不提供额外点。四个常规方向夹具分别提供 1、2、3 原生候选和 4、7、9 额外建议，5、6、8 留空。未授信实例屏蔽额外点。候选接口没有人工已核标志。
- P02 真实输入为 BLOCKED_ASSET，同时缺经本轮确认可供开发的授权实例。P04、P05 私有历史案例未见可用的受控原图，均为 BLOCKED。P06 的多目标选择参数、P07 缺运行时的拒绝路径已测。没有把传输测试当作分离质量验证。
- 仅合成练习 6 个独立几何实例，自动处理 6，失败 0，TURN 5，HEAD_ONLY 0，REVIEW 1。场景顺序与上文相同，前四项允许进行后续安全检查，截尾单独拒绝批审。练习配色或物种别名不增加独立分母。未对真实鱼种、人工辅助或真实照片做效果评估。人工纠正、头尾反、背腹反、误差中位数与 P90、人工时长均未评估。
- 一轮本机 Python 3.12、Node 26.15.1 测得单实例纯内核耗时含每次冷启子进程 164–286 ms，中位约 232 ms，6 次，子进程峰值约 88 MiB。该数值不包含图像获取、蒙版分离、存储与 HTTP 时延。

## 可复现方法

在仓库外解包并令 KIT 指向含 checks 的目录。在既有虚拟环境中提供 Pillow、pytest、Playwright、Node 和本机 Chromium。FISHPOSE_NODE 可指定服务端可执行文件，未指定时优先 PATH，再探测 Playwright 内置 Node。运行包内 checks/verify.py 前把 Node 所在目录放入 PATH，确认输出没有 NOT_RUN。

```sh
(cd "$KIT" && python3 -B checks/verify.py && python3 -B checks/ui_smoke.py)
FISHPOSE_PARITY=1 python3 -m pytest -q -s tests/fishpose/test_engine.py
```

首轮环境未发现 Node，包内脚本两项 NOT_RUN。使用隔离环境的 Playwright Node 后复测全部通过。上述 pytest 共 14 通过，含真实浏览器的两个合成测试。未指定 FISHPOSE_PARITY 时仅跳过浏览器项目；没有 Node 时程序化预标验证也会跳过。测试不改原 Demo。

## 核与协议追溯

- app/fishpose/kernel/kernel.cjs 为包内 R31_BEGIN 与 R31_END 间原始 Kotlin 编译产物，末尾仅增加 CommonJS 导出，原 Apache 2.0 许可、版权和 NOTICE 在同目录。rules.cjs 从 review.js 抽取 classify、candidate、frozenPose、recheck、largest、truthFrom、projection。测试逐段比对，并验证 extra.cjs 与原件一致。
- predict.cjs 只保留 processMask 的像素、观测、选点及风险路径，剔除 DOM、绘图、浏览器存储。工作图须为选定目标的正向 RGBA。输出 f、z、mask、参数、四版投票和逐点来源。versions.r036 对应 Demo 的 r1。turn 顺时针度数，turnRadians 保留原始值。风险、审核权限与当前版本由服务端复验。无 Node 或蒙版不可用时不生成候选。
- 本轮规则代码摘要为 2956a3bc9dc65903d496c45c205cc847de04f5b25e5eb515193df2f929e4fcc9。由 kernel.cjs、rules.cjs、extra.cjs、predict.cjs 各自摘要按序串联再计算。测试及预览均复用该实现。

## 分离资源与权限

本机已有的四个私有分片按 00–03 顺序流式校验，合计 30,525,312 字节，SHA-256 与合同 38431bc6…a7309b03 一致。没有复制到公开仓库。未找到授权的 @mediapipe/tasks-vision 1.5.0 浏览器 JS、WASM 和加载器组合，未确认其用途许可。现有 SAM 在此次环境中没有配置检查点，未加载或下载，不计为 MagicTouch。

app/fishpose/engine_magic.py 是可选的离线分离入口。需由受控服务器将 FISHPOSE_MAGIC_DIR 指向私有目录，四个原始分片与 vision_bundle.js、vision_wasm_internal.js、vision_wasm_internal.wasm 仅在已核授权时提供。manifest.json 包含 runtime（@mediapipe/tasks-vision@1.5.0）、licensed（布尔真）、sha256（以上三个运行时文件名到实际 SHA-256 的映射）。FISHPOSE_MAGIC_MANIFEST_SHA256 用于独立锁定该清单。缺件或校验失败拒绝使用。没有在预览中配置上述真实运行时。

segment 接受预先授权的工作图、已核正向归一化框列表与 sel。Worker 参照包内 src/infer.js，仅保留 manual=true 的 CPU 路径。目标长轴 32%、50%、68% 三点提示不依赖 score。载入后核对目标、尺寸及重叠，目标含混要求复核。浏览器离线且请求仅由内存映射应答。协议测试用合成帧的已知 alpha 原样回送，证明 Worker 往返与大小校验；没有执行真实 MagicTouch 模型。
