# 连接证据

实线表示现场元数据，虚线表示代码或待核路径。修订关联按两个时间点的同一资源名匹配，未核镜像和提交。流量百分比不涵盖带标签的直达请求。

```mermaid
flowchart LR
 old[旧项目] --> factory[工厂默认流量修订]
 old --> labs[补全和分割服务]
 factory -->|SQL 卷| instance[旧实例]
 instance -.-> registry[旧库待核]
 factory -.->|审核与冻结| registry
 factory -.->|条件入口| pose[D1 隔离审核]
 registry -.->|历史快照待核| business[新业务库待核]
 new[新项目] --> web[R32 网页与管理]
 new --> writer[R33 写侧]
 new --> gateway[R31 移动]
 new --> test[测试服务]
 new --> sql[新实例]
 sql -.-> business
 user[移动用户] -.-> gateway
 gateway -.->|身份与鱼获读写| business
 business -.->|读| web
 writer -.->|发布与恢复| business
 ui[R35 实验界面] -.->|仅方案| writer
 ui -.-> lab[隔离素材及模拟身份]
 factory -.-> buckets[模型及备份桶候选]
 gateway -.-> media[媒体桶候选]
```
