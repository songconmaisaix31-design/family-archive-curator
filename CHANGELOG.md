# Changelog

遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循语义化版本。

## [0.1.0] - 2026-12-05

### 新增
- 三层骨架：Skill 编排层 / MCP 工具层 / RAG 无状态记忆层
- MCP 协议实现：JSON-RPC over stdio，支持 initialize / tools/list / tools/call / ping
- 无状态记忆：SQLite 单文件，混合检索（哈希向量 + 中文二元组词法）
- 状态重建与幂等推进：`reconstruct()` + `next_step()`
- 策展流水线：扫描 → 筛选 → 评分 → 去重 → 选片 → 简报，每步可单独重跑
- 决策台账：SQLite + JSONL 双写，支持理由反查
- EXIF DateTimeOriginal 解析（APP1 / ExifIFD，无第三方依赖）
- 合成样片生成脚本、unittest 测试套件、CI 工作流
- `docs/DEPLOY.md`：NAS 部署、配置项、权限边界、崩溃恢复、排障手册

### 修复
- `scan` 阶段改为自行扫描照片库，不再依赖外部预写入，使 `run_all()`
  真正从第一阶段起跑
- 空照片库时各阶段写入 `meta` 跳过标记（`stage:<name>`），
  `reconstruct()["done"]` 可正确置为 `True`，不再卡在第一步重试
- EXIF TIFF ASCII 条目长度 ≤4 字节时内联存储，相机型号不再被截断

### 已知边界
- 视觉模型、嵌入模型为确定性占位实现，源码中以 `TODO(model)` 标注
