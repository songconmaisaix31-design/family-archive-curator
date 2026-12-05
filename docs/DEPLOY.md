# 部署与运维说明

面向绿联 AI NAS（OpenClaw / Skills Hub 宿主）部署本 Skill 的实操文档。
本项目**零第三方运行时依赖**，只需要 Python 3.9+ 与标准库（`sqlite3` 编译自带的 `json`、`hashlib` 等）。

---

## 1. 环境要求

| 项 | 要求 | 说明 |
|---|---|---|
| Python | 3.9 及以上 | 用到 `dict \| None` 类型注解需 3.10+；3.9 请把 `X \| None` 改为 `Optional[X]`，或直接用 3.10+ |
| SQLite | 3.24+ | 需支持 `ON CONFLICT ... DO UPDATE`（upsert）。`sqlite3.sqlite_version_info` 可查 |
| 磁盘 | 记忆库约为照片数的 1–2% | 10000 张照片的记忆库通常在 20–60 MB |
| 权限 | 照片目录**只读** | 本项目从不写入、移动、重命名、删除原图 |
| 网络 | 不需要 | 全部本地计算，照片不出设备 |

自检命令（覆盖以上全部项）：

```bash
python3 -m curator doctor
```

`doctor` 会逐项打点：Python 版本、路径、照片计数、记忆库读写、MCP 协议层。
末行输出「自检通过」即环境可用；任一项失败会以非零码退出并指出具体环节。

---

## 2. 安装方式（三选一）

### 2.1 免安装直接运行（推荐用于验证）

```bash
unzip family-archive-curator-0.1.0.zip
cd family-archive-curator
python3 -m curator doctor
```

仓库根目录即在 `sys.path` 上，无需 `pip install`。

### 2.2 可编辑安装（开发用）

```bash
python3 -m pip install -e .
curator doctor
```

`pyproject.toml` 声明 `dependencies = []`，不会拉取任何网络包。

### 2.3 作为 MCP Server 挂到宿主

```jsonc
{
  "mcpServers": {
    "family-archive-curator": {
      "command": "python3",
      "args": ["-m", "curator", "mcp"],
      "cwd": "/path/to/family-archive-curator",
      "env": {
        "CURATOR_LIBRARY": "/volume1/photo/家庭相册",
        "CURATOR_DB": "/volume1/@appdata/curator/memory.db",
        "CURATOR_OUT": "/volume1/@appdata/curator/out"
      }
    }
  }
}
```

关键点：**日志全部走 stderr**。stdout 被 JSON-RPC 协议独占，
任何一行日志写到 stdout 都会破坏协议流，宿主会报解析错误。

---

## 3. 配置项

全部通过环境变量或仓库根的 `.env` 文件提供（真实环境变量优先于 `.env`）。

| 变量 | 缺省 | 说明 |
|---|---|---|
| `CURATOR_DB` | `var/memory.db` | 记忆库路径，单文件 SQLite。放在**持久化卷**上 |
| `CURATOR_LIBRARY` | `var/library` | 照片库根目录，只读。NAS 上指向真实相册 |
| `CURATOR_OUT` | `out` | 简报与台账输出目录 |
| `CURATOR_LOG_LEVEL` | `INFO` | `DEBUG` / `INFO` / `WARN` / `ERROR` |
| `CURATOR_EMBED_DIM` | `256` | 嵌入维度。换真模型时同步修改，**改后需重建记忆库** |
| `CURATOR_RECALL_ALPHA` | `0.65` | 混合检索中向量得分权重，`alpha*cosine + (1-alpha)*Jaccard` |

`.env.example` 提供了可直接复制的模板。

> ⚠️ 修改 `CURATOR_EMBED_DIM` 后，旧记忆库里的向量维度与新维度不一致，
> 检索会退化为纯词法匹配。请先备份再删除记忆库重建。

---

## 4. NAS 上的首次部署

```bash
# 1) 落盘代码
cd /volume1/@appdata
git clone <repo> curator-app && cd curator-app

# 2) 配置指向真实相册
cp .env.example .env
vi .env      # 改 CURATOR_LIBRARY 为真实相册路径

# 3) 自检
python3 -m curator doctor

# 4) 先小范围试跑，确认不误杀
CURATOR_LIBRARY=/volume1/photo/2024 python3 -m curator demo --limit 200
```

`--limit` 只扫描前 N 张，用于在大库上快速验证评分口径是否合理，
不会写入原图，也不会删除任何文件。

### 首次全量跑

```bash
python3 -m curator demo
```

产出：

- `out/brief.md` — 年度策展简报（Markdown，可直接投屏讲解）
- `out/ledger.jsonl` — 决策台账，每行一条取舍记录
- `var/memory.db` — 记忆库，重跑复用

---

## 5. 权限与安全边界

| 边界 | 实现方式 |
|---|---|
| 只读照片库 | 代码中不存在 `os.remove` / `os.rename` / `shutil.move` 对原图的调用 |
| 不联网 | 无 `urllib` / `requests` / `socket` 出站调用 |
| 日志不泄露路径 | 日志只打文件名与阶段统计，不打完整家庭路径 |
| 凭据不入库 | 仓库无任何 token / key；`.env` 已在 `.gitignore` |
| 并发安全 | SQLite 开 WAL 模式，读写可并发；写入串行化 |

验证只读性：

```bash
grep -rn "os.remove\|os.rename\|shutil.move\|unlink" curator/ || echo "无删除/移动调用"
```

---

## 6. 崩溃恢复与幂等

这是本项目的核心运维特性，也是能在 NAS 上 7×24 后台跑的前提。

### 6.1 断点续跑

每步开始 `state = reconstruct(memory, run_id)`，完全由库内容推导进度：

```bash
# 中途被杀掉，直接重跑，已完成阶段自动跳过
python3 -m curator demo --run-id <同一个 run_id>
```

六个阶段：`scan → screen → score → dedupe → select → brief`。
任何阶段完成后写入对应 kind 的 chunk，`next_step()` 据此推进。

### 6.2 台账幂等

决策台账有 `UNIQUE(run_id, actor, target)` 约束，写入用 `ON CONFLICT DO NOTHING`。
**同一 run_id 重跑任意次数，台账不重复追加**，这是可审计性的基础。

### 6.3 空库不卡死

若照片库为空或全部被筛掉，各阶段会写一条 `meta` 跳过标记（`key = stage:<name>`），
使 `reconstruct()["done"]` 正确变为 `True`，而不是永远停在第一步重试。

### 6.4 验证幂等

```bash
python3 -m unittest discover -s tests -v
```

覆盖：全流程、幂等重跑、断点续跑、空库跳过、EXIF 解析、协议分帧。

---

## 7. 定时任务（NAS 计划任务）

建议每年 12 月跑一次年度策展；或每月跑一次增量。

```cron
# 每年 12 月 20 日 03:00 生成年度简报
0 3 20 12 * cd /volume1/@appdata/curator-app && \
  CURATOR_LIBRARY=/volume1/photo python3 -m curator demo >> var/cron.log 2>&1
```

注意：

- 输出重定向 `2>&1` 到文件，不要把 stdout 接到管网（会因协议/大输出出问题）
- 记忆库放在持久化卷，**不要**放 `/tmp`
- 长期运行建议加 `CURATOR_LOG_LEVEL=WARN` 抑制日志体积

---

## 8. 排障手册

| 症状 | 原因 | 处理 |
|---|---|---|
| `No module named curator` | 不在仓库根，或未安装 | `cd` 到仓库根，或 `pip install -e .` |
| 宿主报 JSON 解析错误 | stdout 被日志污染 | 确认日志走 stderr；不要用 `print()` 调试 |
| `no such table: chunks` | 记忆库路径指向了空目录下的新文件 | 检查 `CURATOR_DB`，首次运行会自动建表 |
| 检索结果为空 | 向量维度与库不一致 | 见 §3 警告，删库重建 |
| 大量 `DROP_BLUR` | 评分阈值与实际情况不符 | 检查 `screen` 阶段证据字段 `megapixels` 是否正常解析 |
| 全部照片被当截图 | 文件名含 `screenshot` / `微信图片` 等 | 正常行为，见 `stage_screen` 的模式表 |
| 入选数远少于 `target_count` | 候选不足 | 看 `select` 阶段 `stats.months_covered` 与候选数 |

---

## 9. 卸载

```bash
rm -rf /volume1/@appdata/curator-app
rm -rf /volume1/@appdata/curator        # 记忆库与产出
```

原图不受影响——本项目全程只读。
