# 渔见 AI｜V2.1 完整产品与技术交接版

- 文档编号：`YUJIAN_AI_COMPLETE_PRODUCT_TECH_HANDOVER_V2_1`
- 版本：V2.1
- 冻结日期：2026-12-12
- 状态：`FROZEN_BASELINE`
- Android 主线：`pan277942135/Yujian_App_Aistudio`
- Backend / 产品生产平台：`pan277942135/Yujian`

> 本文冻结产品目标、用户旅程、26KF 视觉合同、模块职责、关键数据接口、时间合同、模型职责、FishRecord 业务语义和验收门禁。冻结不代表所有功能已经实现或通过真机验收。工程状态以当前 Main、精确 APK、模型 Manifest、自动化测试和真实设备证据为准。

## 文档控制

| 项目 | 规定 |
|---|---|
| 变更规则 | 后续变更通过 V2.2 或更高版本提出，不覆盖 V2.1 冻结内容 |
| 权威实现依据 | 当前仓库 Main、精确 APK、模型 Manifest、自动化测试和真机 Evidence |
| 冲突处理 | 建立 Gap Matrix，标明来源、影响和建议；产品行为变更须经产品负责人批准 |

事实状态：`FROZEN` 已冻结合同；`IMPLEMENTED` 已有实现但须核验；`VERIFIED` 有指定证据验证；`PENDING` 待实现或验收；`PLANNED` 规划项。

## PART 0｜项目定位与工程边界

### 0.1 最终目标

用户拍摄一条真实鱼获，渔见 AI 完成真实鱼种识别、鱼体分离、自然水体光效呈现、鱼种揭晓，并生成可保存、可编辑、可管理的个人渔获记录。

**真实照片 → 真实 AI → 真实鱼体 Mask → 高保真视觉 → 真实鱼种 → Result → 个人 FishRecord。**

渔见 AI 不是普通图片分类工具，也不是鱼类百科查询页面。

### 0.2 工程边界

| 工程 | 仓库 | 职责 |
|---|---|---|
| Android 主线 | `pan277942135/Yujian_App_Aistudio` | 生产识鱼、Recognition Scene、Result、FishRecord |
| Backend | `pan277942135/Yujian` | API、数据、Model Factory、知识服务、训练与评估 |
| iOS | `pan277942135/Yujian_App_iOS` | 原生客户端，复用产品与业务合同 |
| AI Orb Demo | `pan277942135/AI-Orb-Demo` | 独立视觉研发和参考，不自动等同于生产集成 |
| Water World | 独立视觉资源与 Renderer 研发体系 | 水体、光学、Orb、粒子和几何资源 |

Android 后续开发统一使用 `Yujian_App_Aistudio`；历史仓库保持独立，不擅自迁移或合并。独立 Demo 通过不代表生产主线完成集成，必须核验资源、Renderer、调用链和 APK。

### 0.3 核心原则

1. 每个视觉阶段必须有真实业务状态和数据输入。
2. 独立视觉模块分别实现，再统一编排。
3. 每个模块定义输入、输出、状态、接口、异常、性能和证据。
4. 本地优先；无网络时核心识别和本地记录仍可运行。
5. 照片、Attempt、模型、Mask、Geometry、Path、Glyph 和 Result 身份必须可追溯。
6. 禁止固定鱼种名称、固定 BBox、假 Mask、假进度和静态图冒充真实动画。

## PART 1｜产品设计与完整用户旅程

### 1.1 产品定位

面向国内淡水休闲钓、台钓及路亚用户的 AI 鱼获识别与记录工具。通过拍照或相册选图，完成照片有效性检测、鱼种识别、用户确认或修改、鱼获信息补充和记录保存。

核心价值：降低记录成本；提供可信识别；允许确认和纠错；保留真实照片；自动补充可获得的时间、地点和天气；形成个人可管理记录。

### 1.2 用户主流程

```text
APP 启动 → 首页 → 记录渔获 → 相机 / 相册
→ PhotoIdentity / RecognitionAttempt
→ PHOTO_STABLE → AI Orb 激活
→ Detector / Classifier / SlimSAM 并行识别
→ WaterLight 寻鱼 → 真实鱼体轮廓
→ Orb 能量回流 → Orb 液态解构
→ 中文鱼种名称凝字 → Result 连续接管
→ 用户确认/修改 → 补充长度、重量、地点、备注
→ 保存 → FishRecord 列表 / 详情
```

### 1.3 页面信息架构

| 页面 | 功能 | 输出 |
|---|---|---|
| P01 Home | 首页、识鱼入口、最近记录 | 用户操作入口 |
| P02 Capture | 相机取景、拍照 | 原始照片 |
| P03 Gallery | 系统相册选择 | 原始照片 |
| P04 Recognition Scene | AI 识别、Orb、WaterLight、Mask | RecognitionResult |
| P05 Result | 鱼种揭晓、信息编辑、保存 | FishRecordDraft |
| P06 Species Selector | 搜索、确认、修改鱼种 | 用户最终鱼种 |
| P07 FishRecord List | 鱼获列表 | FishRecord 集合 |
| P08 FishRecord Detail | 详情、编辑、删除 | 单条记录 |

页面数量与 KF 数量不是同一概念。26KF 是关键视觉检查点，不要求建立 26 个页面。

### 1.4 Capture 合同

- 用户主动拍照后才请求相机权限。
- Camera Provider 与 Preview 真正 READY 后才允许拍照。
- 拍摄后建立新的 PhotoIdentity；处理 EXIF 方向，保证照片与 Mask 不错位。
- 相册使用系统 Photo Picker；用户取消返回原页面，不启动推理、不创建 Attempt、不显示旧照片。
- 每张新照片或每次重新拍摄建立新的 `recognitionAttemptId`。
- 旧照片模型回调、Mask、Path、Glyph 和 Result 不得污染新 Attempt。

### 1.5 Result 产品合同

Result 是用户自己的渔获收藏记录，不是 AI 诊断报告或百科卡片。

视觉方向：清晨湖水、灰蓝绿色、自然水感、轻玻璃质感、真实鱼体分离与悬浮、保留鱼体纹理和湿润感、少量暖金色细线。原始照片保持身份，不得任意拉伸、重绘或替换。

主要内容：原始鱼获照片、真实鱼种名称、长度、重量、时间、地点、鱼获故事/备注、保存入口、修改鱼种。

禁止黑金科技风、赛博蓝、霓虹描边、HUD、游戏卡牌感、过度百科化信息和不必要的英文标签。

## PART 2｜26KF 全流程视觉合同

### 2.1 26KF 定义

每个 KF 绑定唯一 KF_ID、业务阶段、独立视觉模块、冻结参考图、资源来源、输入数据、输出结果、真实运行截图和验收状态。26KF 与 13 阶段状态机相互映射，但不能互相替代。

### 2.2 KF00–KF25 映射

| KF | 阶段 | 高保真目标 | 模块 |
|---|---|---|---|
| KF00 | HOME | 首页与鱼获入口 | Home |
| KF01 | IDENTIFY | 相机真实取景和拍摄控件 | Capture |
| KF02 | PHOTO_STABLE | 照片稳定呈现 | Photo Stage |
| KF03 | ORB_WAKE | Orb 苏醒、内核激活 | Orb Core |
| KF04 | RESIDENT_ACTIVE | 五条 Resident 激活 | Orb Resident |
| KF05 | ORB_RELEASE | 能量从 Orb 真实释放 | Orb Release |
| KF06 | PERIMETER_ARRIVAL | 水光首次抵达照片外围 | WaterLight |
| KF07 | PERIMETER_COVERAGE | 水光沿照片外围连续覆盖 | WaterLight |
| KF08 | TASK_ENERGY_SPLIT | 外围能量分流 | Task Energy |
| KF09 | PATH_TO_FISH | 能量沿真实路径抵达鱼体 | Fish Seek |
| KF10 | CONTOUR_A | 真实鱼体轮廓 A 初显 | Mask Renderer |
| KF11 | CONTOUR_B | 轮廓沿鱼身延展 | Contour Renderer |
| KF12 | CONTOUR_C | 鱼体轮廓完整闭合 | Contour Renderer |
| KF13 | FISH_GOLD_PEAK | 鱼体金光凝聚 | Fish Gold |
| KF14 | ORB_RETURN | 能量沿原路径回收 Orb | Orb Return |
| KF15 | WATER_CORE_STRETCH | 完整水核保持体积并准备形变 | Orb Glyph |
| KF16 | HORIZONTAL_STRETCH | 水核、草带、光丝横向舒展 | Orb Glyph |
| KF17 | WATERLIGHT_DECONSTRUCTION | 水光解构为液态笔势 | Orb Glyph |
| KF18 | STROKE_AGGREGATION | 中文笔势聚合 | Glyph |
| KF19 | SPECIES_NAME_FINAL | 真实中文鱼种名称定形 | Glyph |
| KF20 | RESIDUE_SETTLE | 余辉收束、照片归位准备 | Result Transition |
| KF21 | RESULT_TRANSITION | 识别场景向 Result 平滑转场 | Result Transition |
| KF22 | RESULT_HANDOFF | Result 页面首次接管 | Result Runtime |
| KF23 | INFO_ARRIVAL | 长度、重量、地点、手记进入 | Result Info |
| KF24 | RESULT_STABLE | Result 完整稳定 | Result Runtime |
| KF25 | SAVE_CURRENT_CATCH | 用户保存本次鱼获 | FishRecord |

特殊约束：KF25 是用户真实触发的保存动作，不属于自动 6000ms 动画；12.2 Glyph Emergence 是 KF19 内部子状态，不新增 KF27；13.1–13.5 是 Result 生命周期内部子阶段，不新增第二套状态机；21-frame matrix 属于另一层关键帧/子步骤映射，必须与 26KF 建立映射，不能混用编号。

### 2.3 KF 证据合同

状态：`CAPTURED`、`CAPTURE_FAILED`、`NOT_REACHED`、`NOT_APPLICABLE`。

每个 KF 记录：`kfId`、`stageId`、`attemptId`、`photoSha256`、`geometryVersion`、`eventSequence`、`monotonicTimestamp`、`stageProgress`、`rendererOwner`、`pixelCopyStatus`、`screenshotSha256`、`acceptanceStatus`、`failureReason`。

没有真实屏幕像素证据，不得标记视觉 PASS。Stage 进入、Renderer 调用或 Shader READY 均不能代替像素证据。

## PART 3｜统一视觉设计系统

### 3.1 母版与版本治理

高保真基准来自项目冻结的 26KF 母版和独立阶段参考图。历史资料记录过 `AI_26KF_HighRes_Overview.png`（2048×1327，RGBA）以及其他 V2 命名版本。必须重新核验当前冻结文件、SHA256 和版本关系，不能凭文件名认定唯一母版。

要求：审计所有母版；比对 SHA256；确认唯一生产母版；保存独立参考图 SHA；标明 EXACT / STRONG / CANDIDATE / MISSING；不得静默替换母版；测量必须基于原始图。

### 3.2 Design Tokens

从冻结母版测量并生成 `visual_tokens.json`：

| 分类 | 参数 |
|---|---|
| Color | waterPrimary、waterSecondary、lakeBlue、cyan、warmGold、background、highlight |
| Geometry | photoRect、photoRadius、orbCenter、orbRadius、glowBounds、contourBounds、resultCardBounds |
| Material | glassOpacity、waterOpacity、goldIntensity、blurRadius、refractionStrength、causticsIntensity |
| Motion | duration、easing、velocity、pathCurvature、flowDirection、revealProgress |

无法从原图可靠测量的值标记 `TBD_MEASURE_FROM_SOURCE`，禁止凭空填写。

### 3.3 统一视觉原则

自然水体质感、清透水青与浅湖蓝、青绿色环境、暖金色强调、真实光学折射、有机连续非线性运动、真实照片为主体。

禁止固定矩形光框、雷达线、HUD、霓虹描边、普通粒子爆炸替代水流、简单淡入淡出替代形态变换、随机曲线代替业务路径。

### 3.4 资源治理

每个资源登记 assetId、assetName、sha256、sourceType、targetKF、stageId、fidelityStatus、runtimeUsage、licenseStatus、measurementStatus。参考图不等于运行时素材；必须由生产 Renderer 生成运行效果。

## PART 4｜独立高保真模块

整体拆分为十个模块，统一接入一个 Recognition Scene。

| 模块 | KF | 职责与关键合同 |
|---|---|---|
| M00 Home & Capture | KF00–01 | 首页入口、相机权限/预览、快门、相册；输出 PhotoAsset、PhotoIdentity |
| M01 Photo Stage | KF02 | 原图稳定显示、EXIF 归一化、PhotoGeometry、Scene Clock 起点 |
| M02 Orb Core & Resident | KF03–05 | 水核、玻璃壳、水体、焦散、水草、水滴、五条独立 Resident、能量释放 |
| M03 WaterLight Perimeter | KF06–07 | Orb 能量抵达真实照片边缘、沿圆角边界连续覆盖 |
| M04 Task Energy & Fish Seek | KF08–09 | 外围能量分流，寻鱼路径从照片外围抵达真实 P* |
| M05 Fish Mask / Contour / Gold | KF10–13 | Trusted Mask、闭合轮廓、P*、Contour A/B/C、Fish Gold |
| M06 Orb Return | KF14 | 复用原路径身份、真实回流、同一 Orb 接收能量 |
| M07 Orb-to-Glyph | KF15–19 | 同一 Orb 连续舒展、解构、笔势聚合并凝成真实中文鱼名 |
| M08 Result Handoff | KF20–24 | 余辉收束、照片归位、Result 接管、信息进入、最终稳定 |
| M09 FishRecord | KF25 | 用户保存、成功反馈、失败恢复、详情/编辑/删除 |
| M10 Diagnostics & Evidence | 全 KF | 日志、模型耗时、Mask/Path 诊断、GPU 像素、PixelCopy、Evidence ZIP |

M02 五条 Resident：G01、G02、A01、A02、C01。每条独立保留 Path Geometry、Phase、Alpha、Stroke、前后景层级、可见长度和 GPU 像素贡献，不得合并成一条通用光线。

M04 三类路径职责严格分离：

| Path | 职责 |
|---|---|
| RELEASE | Orb → Photo Edge |
| ARRIVAL | Photo Edge → Perimeter |
| FISH SEEK | Perimeter → 真实鱼体 P* |

不得将 ARRIVAL 作为 FISH SEEK 替代。FULL_REVEAL 必须由真实 P* 生成目标路径。

M05 禁止 BBox、椭圆、固定鱼形路径、人工描边、静态截图 Mask 和历史照片 Mask 代替真实 Mask。只有可信 Mask 才能进入 FULL_REVEAL。

M06 不得每帧随机重建回流曲线；静态 Orb 显示不等于回流完成。

M07 子阶段：11.1 WATER_CORE_STRETCH；11.2 HORIZONTAL_STRETCH；11.3 WATERLIGHT_DECONSTRUCTION；12.1 STROKE_AGGREGATION；12.2 GLYPH_EMERGENCE；12.3 SPECIES_NAME_FINAL。禁止隐藏 Orb 后直接显示 Text、静态 PNG 替代凝字或固定鱼种名称。六帧分镜为主要视觉校准依据。

M08 Result 子阶段：13.1 RESULT_NAME_HOLD；13.2 PHOTO_REPOSITION；13.3 RESULT_HANDOFF；13.4 RESULT_INFO_ARRIVAL；13.5 RESULT_SCENE_STABLE。照片、名称、Geometry、Attempt 和 Result Identity 必须连续一致。

## PART 5｜AI 识别技术架构

### 5.1 Pipeline

```text
Original Photo → EXIF Correction → Input Quality Gate
→ DET_FISH → Detection Quality Gate → BBox Mapping / Validation
→ Fish Crop → Classifier 与 SlimSAM 并行
→ Species Top-K 与 True Mask
→ Recognition Decision Gate → FULL_REVEAL / ORB_ONLY
→ Glyph / Result / FishRecord
```

### 5.2 模型职责

| 模型 / 模块 | 输入 | 输出 | 职责 |
|---|---|---|---|
| DET_FISH | 完整照片 | BBox、检测分数 | 找到鱼 |
| Quality Gate | 图片、BBox | GOOD / WARNING / INVALID | 判断输入条件 |
| Crop Builder | 原图、有效 BBox | Fish Crop | 生成分类输入 |
| Classifier | Fish Crop | speciesKey、Top-K | 判断鱼种 |
| SlimSAM | 当前照片及模型输入 | Mask | 分离真实鱼体 |
| Result Fusion | 真实推理结果 | Result Decision | 汇合业务结果 |

Detector 不能决定鱼种；Classifier 不能生成真实 Mask；Mask 不能决定鱼种；动画不能代替推理。

### 5.3 并行与分支

Detector 找到有效目标后，Crop Builder、Classifier 和 SlimSAM 分支分别执行并记录真实状态，最终由 Decision Gate 汇合。Classifier READY 不代表 Mask 可信。

| Classifier | Mask | 业务分支 |
|---|---|---|
| READY | TRUSTED | FULL_REVEAL |
| READY | FAILED / UNTRUSTED 且已终态 | ORB_ONLY |
| READY | QUEUED / PROCESSING | WAITING |
| FAILED | 任意 | TECHNICAL_FAILURE / 恢复流程 |
| TIMEOUT | 任意 | TECHNICAL_TIMEOUT |
| 有效检测但无鱼 | 不适用 | NO_FISH |
| 输入质量 INVALID | 不适用 | IMAGE_QUALITY |

Mask 未结束时不能进入 ORB_ONLY。60 秒 Watchdog 超时不能伪装成 Mask FAILED。Classifier 失败不能显示虚构鱼种。旧 Attempt 的结果必须拒绝。

### 5.4 模型版本治理

历史资产记录包括 Detector v0.1、Classifier v0.2（15 类）、SlimSAM ViT-B 和 DET_FISH v0.3 独立冻结资产；这些记录不能直接作为当前 APK 集成证明。

正式 APK 必须输出 Runtime Manifest：detectorModelId/version/sha256、classifierModelId/version/sha256、classMapSha256、segmentationModelId/version/sha256、preprocessVersion、inputShape、runtimeProvider、quantization。必须从 APK 实际资源和真实推理入口核验。

## PART 6｜Runtime 与 Renderer 技术架构

### 6.1 分层

```text
Presentation: Home / Capture / Recognition Scene / Result
Application: Recognition Session / Attempt / Scene Controller / Scene Clock / Result Handoff
Domain: Recognition Pipeline / Quality Gates / Decision Gate / FishRecord / Result State
Model Runtime: Detector / Classifier / SlimSAM
Geometry: PhotoGeometry / Mask Adapter / Contour Extractor / P* Calculator / Path Ledger
Rendering: AIOrb / WaterLight / FishContour / FishGold / OrbGlyph / ResultTransition
Persistence & Backend: FishRecord Repository / Local Store / Sync / Model Factory
```

### 6.2 唯一 Scene Clock 与时间合同

Scene Clock 起点：`PHOTO_FIRST_STABLE_FRAME_PRESENTED`。不是用户点击快门、页面创建、模型开始或 Bitmap 解码。所有视觉组件消费同一个 SceneFrame；禁止各 Renderer 自行计时；使用单调时间源。

| 合同 | 目标 | 起点 | 定义 |
|---|---:|---|---|
| 前置预热 | ≤5s | App 启动 | 模型、Shader、纹理、场景资源准备 |
| 视觉时间线 | 6000ms | PHOTO_STABLE | 13 阶段视觉最小展示基线 |
| 模型 Watchdog | 60000ms | Attempt 启动 | 单次 Attempt 总模型等待安全上限 |

历史 MVP 目标：单次识别处理 ≤3s；完成一条渔获记录 ≤10s（不含用户输入）。上述指标互不替代。

预热内容：Detector Runtime、Classifier Runtime、SlimSAM Vision/Decoder Session、纹理、Shader、Glyph 字形资源、Orb/WaterLight 几何和 Renderer 初始化。目标是在用户点击前完成必要 READY；点击后冷启动不能称为已预热。失败必须记录原因，不得发布虚假 READY。

### 6.3 身份合同

```text
recognitionSessionId / recognitionAttemptId
imageId / photoSha256 / photoWidth / photoHeight
modelBundleVersion / preprocessVersion
geometryVersion / maskSha256 / maskVersion / maskStatus
fishPathId / returnPathId / pStarNormalizedSource
speciesKey / glyphPathIdentity
eventId / eventSequence / monotonicTimestampMs
```

所有跨模块事件绑定身份。禁止只传共享 Boolean 作为跨层合同。

### 6.4 坐标、Mask 与 P*

统一坐标空间：SOURCE_PIXELS、NORMALIZED_SOURCE、PHOTO_VIEWPORT、COMPOSE_ROOT、RENDER_TARGET。所有转换有明确矩阵。禁止屏幕坐标直接当照片坐标、Crop 坐标直接当原图坐标、复用旧 Geometry 或用宽松容差掩盖错误。

Trusted Mask 验证当前 Session/Attempt、Photo SHA、原图尺寸、Crop 变换、Mask 尺寸与 SHA、模型版本、Geometry Version、有效像素、连通域、轮廓点数、闭合状态、面积占比、边界和拓扑。文件存在不等于 Mask 可信；模型 READY 不等于 Mask 可信。

`P* = argmin(P ∈ C_trusted) ||P - O_orb||₂`

其中 C_trusted 为当前 Attempt 可信 Mask 外轮廓，O_orb 为 Orb 能量出射锚点。P* 必须来自真实 Mask 外轮廓，与 Orb 使用同一坐标系；不得使用固定鱼尾/尾柄/尾尖锚点、BBox 边缘或 Mask 内孔。Fish Seek、Contour A 和 Return 共用同一 P*。

### 6.5 FishPathSnapshot

```text
pathId / attemptId / photoSha256 / maskSha256
geometryVersion / pStar / pathSegments
coordinateSpace / pathVersion / createdAt / validityStatus
```

Snapshot 创建后冻结。Result 不得重新生成另一条路径，只能消费当前 Attempt 唯一有效 Snapshot。

### 6.6 Renderer 技术责任

可采用 Compose（页面结构与交互）、Canvas/Path（矢量路径）、AGSL/GPU Shader（水体、折射、光学与材质）、Mesh（真实几何变形）、Texture/Atlas（纹理资源）、PixelCopy（实际屏幕像素证据）。实现方式可由研发自主决策，但必须满足冻结输入、输出、身份和视觉合同。

## PART 7｜Backend 与 Model Factory

Backend 是数据与模型生产平台，负责用户与权限、图片资产、Inference 资产、Dataset、BBox 审核、Crop Dataset、Training、Evaluation、Model Registry、Model Release 和 Fish Knowledge。

数据链路：

```text
User Photo → ImageAsset → InferenceAsset → Dataset Batch
→ DatasetVersion → Frozen Dataset → Candidate BBox
→ DatasetCropReview → Accepted BBox → Crop Dataset
→ TrainingRun → ModelArtifact → Evaluation
→ Model Release → Android Runtime Manifest
```

核心对象：ImageAsset、InferenceAsset、DatasetVersion、DatasetCropReview、CropDataset、TrainingRun、ModelArtifact、ModelEvaluation、ModelRelease、FishSpecies、FishGallery、FishRecord。

Dataset 冻结原则：Frozen Dataset 不得随意修改 Ground Truth、train/val/test split 或 class index；candidate_bbox 不能直接进入训练，accepted_bbox 才能进入 Crop Dataset；每个 Crop 保留来源 Image、BBox、Dataset Version 和处理参数。

Fish Knowledge 独立负责 Species、Gallery、Profile、Fishing、Gear、Skill、Video。Result 先满足私人鱼获记录；用户主动进入知识页面后再展示扩展知识。

既有技术体系包含 FastAPI、Cloud Run、GCS、数据库、GitHub Actions 和模型版本管理，正式部署前核对当前 Backend Main 与环境配置。成本治理：端侧识鱼优先；离线核心可用；云端推理不得是唯一路径；云资源默认不主动开启付费计算；训练和批量任务必须有启动条件、预算和停止机制。

## PART 8｜FishRecord 业务与数据合同

### 8.1 数据结构

```text
id / userId / localUserId
imagePath / thumbnailPath
capturedAt / createdAt / updatedAt
finalSpeciesId / finalSpeciesName
predictionTop1Id / predictionTop1Confidence / modelVersion
userCorrected
lengthCm / weightKg / notes
latitude / longitude / locationName / locationAccuracy
weather / temperature / isReleased
isDraft / syncStatus / deletedAt
```

字段类型和表结构以当前代码及数据库 Schema 为准。

### 8.2 结果分支

| 状态 | 含义 | 用户操作 |
|---|---|---|
| RESULT_HIGH | Top1 为可靠默认推荐 | 可确认或修改 |
| RESULT_MEDIUM | Top-K 存在歧义 | 用户主动选择 |
| RESULT_LOW | 不能可靠确定鱼种 | 用户手动选择 |
| ERROR_NO_FISH | 有效照片中没有鱼 | 重拍或重新选图 |
| ERROR_IMAGE_QUALITY | 质量门判定 INVALID | 提示拍摄问题 |
| TECHNICAL_FAILURE | 模型、裁剪或运行时异常 | 中性提示、重试 |

用户界面不暴露模型内部调试状态。

### 8.3 确认与保存

分别保存 AI 预测鱼种、AI Top-K、模型版本、用户最终选择、是否修改和修改时间。AI 预测不能覆盖用户最终确认。

只有用户明确点击保存后才能创建 FishRecord。仅打开相机、选图、完成识别、未确认鱼种、识别失败或用户取消均不得创建正式记录。

保存支持唯一 `clientRecordId`、防重复点击、幂等提交、成功回执、失败保留草稿、超时先查询不盲目重复提交。一个 Session 最多创建一条正式 FishRecord。

离线时本地完成识鱼、保存、列表和详情；网络恢复后再同步。同步失败不能导致本地记录丢失。

## PART 9｜诊断、埋点与 Evidence

核心事件：

```text
APP_LAUNCH / APP_FIRST_FRAME
CAPTURE_START / PHOTO_SELECTED / PHOTO_DECODED / PHOTO_STABLE_PRESENTED
DETECTOR_START / DETECTOR_READY / QUALITY_GATE_RESULT / CROP_READY
CLASSIFIER_START / CLASSIFIER_READY
SLIMSAM_START / SLIMSAM_READY / MASK_TRUSTED / MASK_UNTRUSTED
CONTOUR_READY / PSTAR_BOUND / FISH_PATH_READY
ORB_WAKE / ORB_RELEASE / PERIMETER_ARRIVAL / PERIMETER_COVERAGE / ORB_RETURN
ORB_TO_NAME_STARTED / GLYPH_FORMED / SPECIES_NAME_REVEAL_STARTED / NAME_STABLE
RESULT_HANDOFF / RESULT_INFO_ARRIVAL / RESULT_SCENE_STABLE
SAVE_START / SAVE_SUCCESS / SAVE_FAILED
```

每个事件记录 Session ID、Attempt ID、Photo SHA、Model Version、Geometry Version、KF ID、Stage ID、Event Sequence、Monotonic Timestamp、Duration、Status 和 Error Code。

SlimSAM 性能拆分：Asset Verify、Runtime Init、Vision Session Create、Decoder Session Create、Preprocess、Embedding、Embedding Cache、Decoder Inference、Mask Postprocess、Contour Extraction、Path Build、Geometry Bind、Renderer Draw、Result Handoff。必须定位初始化、推理、锁竞争、预处理、内存、几何、GPU 或页面交接耗时。

Evidence ZIP 至少包含：

```text
manifest.json
source/{source_sha.txt,branch.txt,commit.txt}
apk/{app.apk,apk_sha256.txt,build_manifest.json}
models/{model_manifest.json,model_sha256.json}
input/{original_photo,photo_metadata.json}
recognition/{detector.json,classifier.json,mask.png,mask_metadata.json,contour.json,pstar.json,fish_path.json}
runtime/{stage_timeline.json,recognition_events.jsonl,geometry.json,renderer_trace.json,performance.json}
frames/{KF00...KF25,frame_index.json}
video/complete_recording.mp4
result/{handoff.json,save_receipt.json}
summary/{acceptance_report.md,failure_matrix.json}
```

所有文件关联同一 Attempt。Mask 原始文件不得因导出重新编码改变 SHA。截图必须对应真实呈现帧；Stage 进入、Renderer 调用、Shader READY 或 Canvas Draw Submission 均不能代替像素证据。

## PART 10｜性能与质量指标

### 10.1 既有 MVP 目标

| 指标 | 历史目标 |
|---|---:|
| 首次拍照/上传完成率 | ≥70% |
| 完成识别后保存率 | ≥60% |
| 首批鱼种 Top1 准确率 | ≥85% |
| 单次识别处理时间 | ≤3s |
| 单条记录平均完成时间 | ≤10s（不含用户输入） |
| 核心流程崩溃率 | <0.5% |
| 用户纠正识别结果比例 | <15% |
| 有效照片识别失败率 | <10% |

以上是既有 MVP 目标，不代表当前已经达到。评估必须注明数据集、鱼种类别、样本量、设备、模型版本、P50/P95、失败样本和评估时间。

### 10.2 视觉与设备指标

视觉检查 Orb 比例/中心、Orb 材质、Resident 可见性、WaterLight 覆盖和速度、真实 Mask、P*、Fish Gold、Orb 解体连续性、Glyph 可读性、Result 接管和照片身份。不能只看全屏平均 SSIM，必须分区域对比边缘、轮廓、颜色和动态连续性。

设备报告 Android 版本、API Level、型号、分辨率、DPI、GPU、渲染后端、FPS、掉帧、PSS、Native Heap、GC、OOM/LMK、温度和持续运行状态。模拟器 SwiftShader 不能冒充真实 GPU 验收。

## PART 11｜测试策略与验收门禁

A 轨 Golden Visual Test：固定冻结母版照片，验收 26KF 布局、颜色、Orb、WaterLight、轮廓、Glyph 和 Result；同一输入、设备和渲染环境。

B 轨真实 AI Functional Test：真实钓友照片，验收 Detector、Classifier、SlimSAM、Mask Trust、P*、FishPath、Result 和 Save。两轨不能混用验收标准。

必测场景：清晰单鱼、清晰无鱼、模糊照片、远距离小鱼、多鱼、鱼体触边、竖拍/横拍、Mask TRUSTED/FAILED/PROCESSING、Classifier FAILED、60s Timeout、用户重拍、页面退出、保存失败和保存超时。

| Gate | 验收内容 |
|---|---|
| G0 | 产品需求与冻结合同 |
| G1 | 26KF 资源与设计 Token |
| G2 | AI 模型真实集成 |
| G3 | Mask、Contour、P* 与 Path |
| G4 | Orb、WaterLight、Fish Gold Renderer |
| G5 | Orb-to-Glyph 高保真 |
| G6 | Result Handoff 与 FishRecord |
| G7 | API36 自动化和 GPU 证据 |
| G8 | 华为真实设备验收 |

每层独立记录 PASS / FAIL / BLOCKED。不能因为 G2 通过就宣布 G8 通过。

## PART 12｜当前工程基线与历史风险

历史记录显示：Android 主线指定为 Yujian_App_Aistudio；Backend 仓库为 Yujian；已有 Detector、Classifier、SlimSAM 模型资产；R2.5 推进真实 Mask、简化闭合 FishPath、Result 编辑保存读回和 Evidence ZIP；Evidence 导出修复有 Main 与 CI 记录。以上均为历史记录，不代替本轮精确 HEAD 核验。

必须重新核验：当前 Main/工作树、APK 模型版本、Detector v0.3 生产接入、Classifier 类别映射、SlimSAM 真机性能、Mask→Contour→P*、五条 Resident GPU 像素贡献、WaterLight 高保真、Orb Return、Orb→Glyph、Result 13.1–13.5、FishRecord 真实写入读回。

历史风险回归项：Mask 文件存在但轮廓提取失败；P* 无效；Release/Arrival/Fish Seek 路径混用；Orb 与照片能量连接错误；WaterLight 固定矩形；Result Geometry 无效；Result 未稳定接管；26KF 截图未关联真实 Presented Frame。以上须对当前 Main 重新回归，不得未经复测就认定为当前版本失败。

## PART 13｜分阶段研发执行路线

| 阶段 | 工作 | 交付 / Gate |
|---|---|---|
| Phase 0 | 全量审计；不修改生产代码；核对 Main、APK、模型、26KF、母版 SHA、模块现状 | `V2_1_BASELINE_AUDIT.md`；产品/技术负责人确认 |
| Phase 1 | 26KF 独立参考、资源 SHA、Token、组件映射、Overlay、Glyph 六帧映射 | 视觉合同、JSON Manifest；资产完整无冲突 |
| Phase 2 | Session/Attempt、PhotoIdentity、Scene Clock、模型并行、Decision Gate、超时取消、迟到回调拒绝 | 真实 AI 结果可追溯 |
| Phase 3 | Mask Trust、Contour、P*、FishPathSnapshot、坐标映射、FULL_REVEAL/ORB_ONLY | 真实照片自动化测试通过 |
| Phase 4 | Orb、Resident、Release、WaterLight、Task Energy、Fish Seek、Contour、Gold、Return Renderer | 模块独立视觉验收通过 |
| Phase 5 | 11.1–12.3 Orb-to-Glyph 连续形变 | 真实 Classifier 名称驱动，六帧验收 |
| Phase 6 | Result Handoff、13.1–13.5、鱼种编辑、保存幂等、本地读回、Evidence | 真实业务闭环通过 |
| Phase 7 | 26KF 自动截图、PixelCopy、GPU、录屏、真实照片回归、性能、Evidence ZIP、华为 API36 | 产品负责人最终验收 |

## PART 14｜团队职责与交接标准

| 角色 | 职责 | 交付 |
|---|---|---|
| 产品负责人 | 需求、业务语义、视觉冻结 | PRD、决策记录、最终验收 |
| UI/UX | 26KF、独立视觉模块、设计系统 | 母版、Token、Overlay |
| Android | Runtime、模型接入、Renderer、保存 | APK、源码、自动化证据 |
| AI 算法 | Detector、Classifier、SlimSAM | 模型、指标、版本与 SHA |
| Backend | 数据、审核、训练、发布 | API、Schema、Model Factory |
| QA | 功能、性能、视觉、真机测试 | 测试报告、Evidence ZIP |
| WorkBuddy / CodeX | 代码审计、实现、自动化验证 | PR、CI、APK、差异与根因报告 |
| 用户设备验收 | 华为真机和实际视觉确认 | 录屏、截图、验收结论 |

WorkBuddy / CodeX 可自主选择合理实现方式，但不得擅自改变用户旅程、冻结视觉、模型职责、Mask Trust、13 阶段语义、6000ms 时间合同、60s Watchdog 和 Result 保存语义。

## PART 15｜最终交付定义

**产品**
- [ ] Home → Capture → Recognition → Result → FishRecord 完整。
- [ ] 用户可确认和修改鱼种。
- [ ] 失败、重试、取消和返回正确。
- [ ] 保存成功后可真实读回。

**视觉**
- [ ] 26KF 全部有状态，参考资产与 SHA 完整，统一设计 Token。
- [ ] Orb 激活/释放、WaterLight 传播、真实 Mask、Contour A/B/C、Fish Gold、Orb Return。
- [ ] Orb 液态解构、中文 Glyph 凝字、Result 连续接管。

**AI**
- [ ] Detector、Crop、Classifier、SlimSAM 真实推理。
- [ ] FULL_REVEAL、ORB_ONLY、Timeout 和 Failure 分支正确。

**技术与验收**
- [ ] 单一 Scene Clock、身份链、坐标变换正确。
- [ ] GPU 像素证据、性能/内存报告、APK/Source/Model SHA 对应。
- [ ] 自动化、API36 模拟器、真实设备、26KF 逐帧对照通过。
- [ ] Evidence ZIP 完整导出，产品负责人最终确认。

**最终标准：** 用户拍摄真实鱼获后，AI 能真实识鱼、真实分离鱼体、真实绘制轮廓；AI Orb 以冻结的高保真视觉连续释放、回收和解构，凝聚成正确中文鱼种名称；无缝进入 Result，并可靠保存为真实个人鱼获记录。

## 附录 A｜权威参考资料

1. `Yujian_Recognition_End_to_End_Product_Requirements_V2.0`
2. `AI_26KF_P0_Visual_Contract_V1`
3. `Yujian_AI_End_to_End_Frontend_Handover`
4. `Yujian_AI_Production_Technical_Specification_V5`
5. `Yujian_AI_Production_Technical_Architecture_Handbook`
6. `AI鱼种识别_iOS_App_MVP功能需求文档_V1.1`
7. `26KF_HIGHRES_SOURCE_MAPPING_PROPOSAL_V1`
8. `YuJian_26KF_真机逐帧对照审计_V1`

正式执行前，必须从当前仓库读取上述合同最新版本，不能把历史文件当成当前代码事实。

## 附录 B｜建议交付目录

```text
YUJIAN_AI_V2_1_HANDOVER/
├── 00_PRODUCT/
├── 01_VISUAL_SYSTEM/
├── 02_AI_PIPELINE/
├── 03_ANDROID_RUNTIME/
├── 04_RENDERERS/
├── 05_BACKEND/
├── 06_FISH_RECORD/
├── 07_QA/
└── 08_RELEASE/
```

**冻结原则：产品需求统一、视觉资产统一、业务合同统一、技术接口统一、验收证据统一。**
