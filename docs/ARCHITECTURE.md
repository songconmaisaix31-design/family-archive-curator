# 架构说明

## 三条边界

本项目刻意把「编排」「能力」「记忆」拆成三层，每层只做一件事，且都能独立替换。

### 1. Skill 层：只描述编排

`SKILL.md` 里只有触发条件、所需输入、步骤顺序、失败处理、数据边界。**没有一行实现代码。**

这样做的直接好处：换宿主（WorkBuddy / Claude / Codex）不用改任何代码；
也避免了常见问题——把逻辑写进 Skill 里，导致它只能在特定宿主的特定版本上跑。

### 2. MCP 层：能力以工具形式暴露

每个工具是 `(name, description, input_schema, handler)` 四元组，注册在 `curator/mcp/registry.py`。
入参校验在协议层完成，handler 只关心业务。新增能力 = 注册一个工具，不动 Skill。

工具清单与职责：

| 工具 | 副作用 | 说明 |
|---|---|---|
| `library.scan` | 无 | 只读扫描，返回元数据与 EXIF |
| `memory.write` | 有 | 写入 chunk（照片记录、中间结果、简报） |
| `memory.recall` | 无 | 混合检索，供 Agent 拉取相关上下文 |
| `memory.state` | 无 | 重建 run 状态 |
| `ledger.append` | 有 | 追加决策记录 |
| `ledger.read` | 无 | 读取台账 |
| `curator.run_step` | 有 | 执行一个策展步骤 |

### 3. RAG 记忆层：唯一的真相源

`curator/memory/` 是整个系统的状态中心。设计要点：

**无状态 Agent。** Agent 函数签名是 `step(state) -> proposal`，不持有任何跨调用状态。
每一步开始时 `state = reconstruct(memory, run_id)`，结束时 `memory.commit(proposal)`。

**混合检索。** `recall()` 同时计算两路分数并加权：

```
score = alpha * cosine(query_vec, chunk_vec)
      + (1 - alpha) * lexical_overlap(query_tokens, chunk_tokens)
```

其中 `alpha` 由 `CURATOR_RECALL_ALPHA` 控制，默认 0.65。
中文没有空格分词，词法路采用**二元组切分**（`成长` `长简` `简报`），避免依赖分词器。

**幂等推进。** `checkpoint.next_step()` 根据库中已有的产物推导下一步，
而不是依赖内存里的计数器。这让「用同一 run_id 重跑」天然安全。

## 数据流

```
library.scan ──► chunks(kind=photo)
                    │
      ┌─────────────▼──────────────┐
      │ agents.pipeline.run_step    │
      │  reconstruct ─► step ─► commit
      └─────────────┬──────────────┘
                    │
      ┌─────────────▼──────────────┐
      │ chunks(kind=screen/score/   │
      │        dedupe/selection/    │
      │        brief)               │
      │ ledger(每步决策)             │
      └─────────────┬──────────────┘
                    │
                 out/brief.md
```

## 崩溃恢复

每个 step 是独立事务。崩溃后：

1. 用相同 `run_id` 重新发起
2. `reconstruct()` 从 chunks 与 artifacts 还原阶段
3. `next_step()` 跳过已完成阶段
4. 已写入的决策不重复追加（台账按 `(run_id, actor, target)` 去重）

## 为什么不用 Redis / 向量数据库

NAS 场景的约束是：一台消费级设备、7×24 运行、可能随时断电、用户不想装额外服务。

- SQLite 是单文件，随照片库一起备份，损坏可恢复到上一个 checkpoint
- 家庭照片库的量级（几万到几十万张）用不上独立向量库，逐行计算的成本可接受
- 少一个服务就少一个故障面

超过约 50 万 chunk 时应换用专用向量索引，接口已经在 `store.recall()` 收口，替换不影响上层。
