-- 家庭影像策展人 · 记忆层 schema
-- 单文件 SQLite，随照片库一起备份。

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- 内容块：照片记录、中间结果、简报，统一为 chunk
-- kind: photo | screen | score | dedupe | selection | brief | meta
CREATE TABLE IF NOT EXISTS chunks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      TEXT    NOT NULL,
    kind        TEXT    NOT NULL,
    key         TEXT    NOT NULL,           -- 业务主键：照片路径 / 阶段名
    payload     TEXT    NOT NULL,           -- JSON 文本
    vector      BLOB,                       -- float32 小端数组
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (run_id, kind, key)
);

CREATE INDEX IF NOT EXISTS idx_chunks_run_kind ON chunks (run_id, kind);

-- 决策台账：每个取舍一条，支持「为什么没选这张」反查
CREATE TABLE IF NOT EXISTS ledger (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL,
    actor         TEXT NOT NULL,            -- screener / grader / deduper / representor
    action        TEXT NOT NULL,            -- keep / drop / merge / pick / skip
    target        TEXT NOT NULL,            -- 文件路径或哈希
    reason        TEXT NOT NULL,            -- 结构化理由码
    note          TEXT NOT NULL DEFAULT '', -- 人话补充说明
    evidence_json TEXT NOT NULL DEFAULT '{}',
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    -- 同一 run 内同一 actor 对同一 target 的决定唯一：重跑不重复追加
    UNIQUE (run_id, actor, target)
);

CREATE INDEX IF NOT EXISTS idx_ledger_run    ON ledger (run_id);
CREATE INDEX IF NOT EXISTS idx_ledger_target ON ledger (target);
CREATE INDEX IF NOT EXISTS idx_ledger_reason ON ledger (reason);

-- run 级元信息：阶段推进标记，供 checkpoint 幂等判断
CREATE TABLE IF NOT EXISTS runs (
    run_id      TEXT PRIMARY KEY,
    library     TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
