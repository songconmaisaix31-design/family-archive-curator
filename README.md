# 家庭影像策展人 · family-archive-curator

> 不是又一个 AI 相册，而是一群会商量的策展人——每次取舍都留下可追问的理由。

绿联首届黑客松挑战赛（AI NAS「Skills 生态共创计划」）参赛作品仓库。
赛道：**AI 懂生活 · 家庭生活与记忆**。

## 一句话定位

绿联 Uliya 已经能按人物、场景、物体给照片分类。本项目**不做分类**，做**策展**：
从几万张家庭照片里挑出值得留存的几十张，并给出每张为什么被选中、为什么被淘汰的可审计理由。

分类回答「这张属于哪一类」，策展回答「这一年哪五十张值得留下，为什么是这五十张」。

## 三层架构

```
┌─────────────────────────────────────────────────────────┐
│  Skill 层  skill/SKILL.md                                │
│  触发条件 · 编排流程 · 失败处理 · 输出契约                  │
│  只负责「什么时候做什么」，不含业务实现                      │
└───────────────────────┬─────────────────────────────────┘
                        │ 通过 MCP 协议调用（JSON-RPC / stdio）
┌───────────────────────▼─────────────────────────────────┐
│  MCP 层  curator/mcp/ + curator/tools/                   │
│  library.scan · memory.write · memory.recall             │
│  memory.state · ledger.append · ledger.read              │
│  可被任意 Agent 宿主复用，不绑定某一个模型                  │
└───────────────────────┬─────────────────────────────────┘
                        │ 读写
┌───────────────────────▼─────────────────────────────────┐
│  RAG 记忆层  curator/memory/                             │
│  SQLite 单文件 · 混合检索（向量 + 词法）                   │
│  无状态：Agent 不持有上下文，每步从库里重建                 │
└─────────────────────────────────────────────────────────┘
```

### 为什么 RAG 做「无状态记忆」

多 Agent 编排最常见的崩法，是把状态塞在对话上下文里：Agent 一多、步数一长，上下文被稀释，
中途崩溃就得从头再来，而且没人知道第 3 步的取舍是谁做的。

本项目的约定是 **Agent 不拥有状态，状态属于记忆库**：

```python
state = reconstruct(memory, run_id)   # 每一步都从库里重建
proposal = agent.step(state)          # Agent 是纯函数
memory.commit(proposal)               # 落库，写决策台账
```

好处有三个：任何一步都能单独重跑、崩溃后从最后一个 checkpoint 续跑、
每个决策的来源和理由可追溯。详见 [ADR-0002](docs/adr/0002-rag-stateless-memory.md)。

## 目录结构

```
├── SKILL.md                      # 绿联 Skills Hub 入口（frontmatter + 编排说明）
├── README.md
├── LICENSE                       # MIT
├── pyproject.toml                # 零运行时依赖
├── Makefile
├── docs/
│   ├── ARCHITECTURE.md           # 架构与数据流
│   ├── DELIVERABLES.md           # 比赛交付对照表
│   └── adr/                      # 架构决策记录
├── curator/
│   ├── config.py                 # 环境变量集中管理
│   ├── logging.py                # 结构化日志（写 stderr，不污染 MCP stdout）
│   ├── cli.py                    # doctor / demo / mcp 子命令
│   ├── memory/                   # RAG 无状态记忆
│   │   ├── schema.sql
│   │   ├── embed.py              # 可替换的嵌入器（当前为确定性哈希）
│   │   ├── store.py              # SQLite 存储 + 混合检索
│   │   └── checkpoint.py         # 状态重建 + 幂等推进
│   ├── mcp/                      # JSON-RPC / stdio 协议实现
│   │   ├── protocol.py
│   │   ├── registry.py           # 工具注册 + 入参校验
│   │   └── server.py
│   ├── tools/                    # MCP 工具实现
│   │   ├── photos.py             # EXIF 解析 + 扫描
│   │   ├── memory_tools.py
│   │   └── ledger_tools.py
│   └── agents/                   # 纯函数式策展流水线
│       ├── base.py
│       └── pipeline.py
├── scripts/make_sample_library.py  # 生成带 EXIF 的合成样片
└── tests/                        # unittest，零依赖
```

## 快速开始

```bash
# 环境自检
make doctor

# 生成合成样片库（带真实 EXIF DateTimeOriginal）
make sample

# 跑完整策展流水线，输出成长简报
make demo

# 以 MCP server 方式启动（供 WorkBuddy / Claude / Codex 等宿主调用）
make mcp
```

无第三方依赖，Python 3.11+ 即可运行。

## 设计原则

1. **模型是接缝，不是本体。** 所有视觉模型、嵌入模型都藏在接口后面，当前实现是可运行的确定性占位（fallback），
   换上真模型只改一处。代码里用 `TODO(model)` 标出接缝位置。
2. **零外部服务。** 不联网、不上云、不引 Redis / 向量库。NAS 上一份 SQLite 就能跑，断电重启可恢复。
3. **每个决策留痕。** 选片和淘汰都写进决策台账（JSONL + SQLite 双写），支持「为什么没选这张」的反查。
4. **MCP 与 Skill 职责分离。** Skill 只描述编排，实现全在 MCP 工具里；换宿主不用改代码。

## 当前实现边界（如实声明）

- EXIF 解析：真实实现，读取 APP1 / ExifIFD / DateTimeOriginal，失败回退文件 mtime。
- 清晰度与构图评分：**启发式占位**，未接视觉模型。
- 相似度与去重：SHA-256 精确去重已实现；感知哈希与嵌入相似度为 `TODO(model)`。
- 嵌入器：确定性哈希向量，用于打通 RAG 链路，**不具备语义能力**，需替换为 CLIP / BGE 等模型。

以上占位均标注在源码，评测材料中不声称其为 AI 能力。

## 许可

MIT。参考了 Immich、PhotoPrism、Nostalgix、Best Photo Picker 等开源项目的架构思路，
本仓库未复制其代码，均在 [ADR-0001](docs/adr/0001-mcp-plus-skill-boundary.md) 与 README 中披露。
