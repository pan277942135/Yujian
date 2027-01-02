# Android 分离对照及 FishBody 结构

## 边界与实测

Android 仓库 Yujian_App_Aistudio 远端 main 在核查时为 `a2fdcea86b221b8e0cde4341595caca3c98e7027`。只读 ls-remote 后按 kit 的 spec/sources.json 逐一 rev-parse，10/10 Git blob 一致。工作区未修改 Android、未启动设备。实际证据止于模型 ASSET_MATCH。

|链路|结果|可验证范围|
|---|---|---|
|模型|ASSET_MATCH|私有 00 至 03 顺序拼接流，30,525,312 字节，SHA-256 38431bc66b883404e8397f74c3579404315b9b52b04a46c6346fe906a7309b03。Android 清单标注 Apache-2.0、V2 INT8、无回退。|
|Android|BLOCKED_ANDROID|Gradle 及清单均指定 com.google.mediapipe:tasks-vision:1.3.0，本地同版本 AAR SHA-256 b2a24af618bb8794ff8e0327ace72bf3cbd576a7c127e27a12d51e707c44d2b9。当前无 /dev/kvm，无已授权同图运行回执或有效原生对照。缓存依赖无法证明实际加载版本。|
|离线 Worker|BLOCKED_ASSET|D1 锁定 @mediapipe/tasks-vision@1.5.0。查本地项目与缓存未见完整 vision_bundle.js、vision_wasm_internal.js、vision_wasm_internal.wasm 和获准独立摘要。未下载，未调用远端推理。|
|特例及场景|BLOCKED_CASE|无已授权同图原件及 Android 证据。ROOT_EYE 真眼与尾斑、TIP_ATTACHMENT、CLIPPED_HEAD、双端相似、竖提、斜置、多鱼、近景手持、低对比和倒置均未签收。|

本线获准实图输入 0，原生自动、浏览器自动、复用缓存、人工和替代分割均 0。合成概率测试独立计数，不计入实图。无 MASK_MATCH 或 END_TO_END_MATCH，无法测实图 IoU、对称差、边界误差、姿态误差、冷/热延迟或峰值内存。

## 调用链与差异

1. 相机和选图经 RecognitionImageStore 读 bounds、inSampleSize 解码及八种 EXIF 正向处理，生成 SelectedImage。YujianApp 绑定 MagicTouchProductionSegmenter。需在私域独立登记原文件、方向、解码后 RGB、DET_FISH 实际版本、实例顺序、框与分数。后端入口只接正向 PIL，不能反推 Android 解码结果。
2. MagicTouchPromptMapper 检查正向原尺寸截断后各至少 35 px，生产分数至少 0.45，沿归一化长轴用 32%、50%、68% 正笔画。审核框无真实分数时为 confirmed_box / UNSCORED，几何单列，不补分。分割输入按 768 长边、Float 分轴取整，PIL 双线性与 Android 过滤采样仍需逐像素对照。姿态图由 D1 独立生成。
3. MagicTouchSegmentationEngine 到 MagicTouchMaskAdapter 取原生单通道概率。本次独立 Worker 显式传小端 Float32，保留实际网格。适配在原网格按 ≥0.5 取 0/255、四连通扫描首个最大分量，计算规范 SHA-256。Moore 有向边闭合后，FishMaskQualityGate 在原图与网格分别 floor/ceil 限界，按全分量计覆盖率、实际检测长轴计跨度。几何通过后复算三轮平滑、RDP、两轮平滑、闭合 Bézier 和归一化内容摘要。NumPy 浮点实现仍需原生逐项验证。目标内不足 90%、其他框交叠、边缘或多鱼标复核，属于额外审核约束。
4. Android 保存白色前景与透明背景 PNG。RecognitionSubjectAttemptRunner 核验可信轮廓、尺寸、元数据和蒙版摘要，经 WaterLightMaskAdapter 等进入消费路径。后端将规范二值 mask 最近邻映回正向图并附原 RGB，单列 RGBA 摘要。真实消费阶段、抗锯齿和 PNG 字节差异待核。冻结 R3.1 未修改。
5. structure 输出九槽及来源、规则证据、独立空 K1、决策和可见锚点。轴与法向按正向像素推导，弯曲中线、隐藏表面与厚度为空。未训练、不输出训练资格、不镜像。旧盲态无预测。

## 复跑

在隔离环境执行下列命令。第二条仅在获准同图及两端原始单通道小端 Float32 已留存在受控区后执行，变量只在私域设置。

~~~sh
REGISTRY_DB_URL=sqlite:///:memory: python -B -m pytest -q tests/fishpose/test_android.py
python "$KIT/tools/mask_compare.py" "$GRID_W" "$GRID_H" "$ANDROID_F32" "$BACKEND_F32"
~~~

首条 9 项通过，覆盖矩形合成 Float32 网格、阈值、对角与平局、异常概率及通道、空与开轮廓、质量、伪造分数防护、模拟离线协议和结构降级。第二条只对照规范分量。同图需先锁正向像素、实际同框和实例，再独立复跑检测。逐图保留拒绝和失败，核对网格、规范字节、质量、消费图及 engine.predict 四版；同 RGBA 的路线、h、d、why 需相同，最短角差 ≤0.1°，可见点误差 ≤1 工作像素，缺失对缺失。相近结果单列 NEAR，私域留差异图和最大偏差，禁止据此放行。

另用本地 Chromium 实际启动离线 Worker，注入只返回四个合成概率的测试对象。输入 100 × 100，输出 2 × 2，经 Worker、页面和 Python 回读为 [0, 0.49999997, 0.5, 1]，验证传输未按输入尺寸重塑或预量化。这项检查未加载真实模型。
