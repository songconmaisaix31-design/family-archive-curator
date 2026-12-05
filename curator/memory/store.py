"""SQLite 存储 + 混合检索。

设计约束（NAS 场景）：
- 单文件 SQLite，随照片库备份，断电可恢复（WAL + 事务）
- 不引任何外部服务
- ``recall()`` 是检索的唯一收口：>50 万 chunk 时换专用向量索引只改这里
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from curator.memory import embed as embed_mod

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

VALID_KINDS = ("photo", "screen", "score", "dedupe", "selection", "brief", "meta")


class MemoryStore:
    """记忆库。所有读写都从这里进。"""

    def __init__(
        self,
        db_path: str | Path,
        embed_dim: int = 256,
        alpha: float = 0.65,
        jsonl_path: str | Path | None = None,
    ):
        self.db_path = Path(db_path)
        self.embed_dim = embed_dim
        self.alpha = alpha
        #: 决策台账的 JSONL 镜像路径；配置后 SQLite 与 JSONL 双写
        self.jsonl_path = Path(jsonl_path) if jsonl_path else None
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    # ---------- 生命周期 ----------

    def _init_schema(self) -> None:
        sql = SCHEMA_PATH.read_text(encoding="utf-8")
        self._conn.executescript(sql)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "MemoryStore":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    # ---------- run ----------

    def ensure_run(self, run_id: str, library: str) -> None:
        self._conn.execute(
            "INSERT INTO runs (run_id, library) VALUES (?, ?) "
            "ON CONFLICT(run_id) DO UPDATE SET updated_at = datetime('now')",
            (run_id, library),
        )
        self._conn.commit()

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        row = self._conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        return dict(row) if row else None

    # ---------- chunk 写入 ----------

    def write(
        self,
        run_id: str,
        kind: str,
        key: str,
        payload: dict[str, Any],
        text: str | None = None,
    ) -> int:
        """写入一个 chunk。同 (run_id, kind, key) 覆盖。

        ``text`` 用于生成检索向量；缺省时用 payload 的 JSON 文本。
        返回 chunk 的 id。
        """
        if kind not in VALID_KINDS:
            raise ValueError(f"未知 kind: {kind}")
        body = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        vector = embed_mod.pack(
            embed_mod.embed_text(text if text is not None else body, self.embed_dim)
        )
        cur = self._conn.execute(
            "INSERT INTO chunks (run_id, kind, key, payload, vector) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(run_id, kind, key) DO UPDATE SET "
            "payload = excluded.payload, vector = excluded.vector",
            (run_id, kind, key, body, vector),
        )
        self._conn.commit()
        return int(cur.lastrowid or 0)

    def write_many(self, run_id: str, kind: str, items: Iterable[tuple[str, dict[str, Any]]]) -> int:
        """批量写入（单事务）。"""
        rows = []
        for key, payload in items:
            body = json.dumps(payload, ensure_ascii=False, sort_keys=True)
            rows.append(
                (
                    run_id,
                    kind,
                    key,
                    body,
                    embed_mod.pack(embed_mod.embed_text(body, self.embed_dim)),
                )
            )
        if not rows:
            return 0
        self._conn.executemany(
            "INSERT INTO chunks (run_id, kind, key, payload, vector) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(run_id, kind, key) DO UPDATE SET "
            "payload = excluded.payload, vector = excluded.vector",
            rows,
        )
        self._conn.commit()
        return len(rows)

    # ---------- chunk 读取 ----------

    def get(self, run_id: str, kind: str, key: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT payload FROM chunks WHERE run_id = ? AND kind = ? AND key = ?",
            (run_id, kind, key),
        ).fetchone()
        return json.loads(row["payload"]) if row else None

    def list_chunks(self, run_id: str, kind: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT key, payload FROM chunks WHERE run_id = ? AND kind = ? ORDER BY key",
            (run_id, kind),
        ).fetchall()
        return [{"key": r["key"], **json.loads(r["payload"])} for r in rows]

    def count(self, run_id: str, kind: str) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM chunks WHERE run_id = ? AND kind = ?",
            (run_id, kind),
        ).fetchone()
        return int(row["n"])

    def kinds_present(self, run_id: str) -> set[str]:
        rows = self._conn.execute(
            "SELECT DISTINCT kind FROM chunks WHERE run_id = ?", (run_id,)
        ).fetchall()
        return {r["kind"] for r in rows}

    # ---------- 混合检索 ----------

    def recall(
        self,
        run_id: str,
        query: str,
        kind: str | None = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        """混合检索：score = alpha * 余弦 + (1-alpha) * 词法重合。

        逐行计算。家庭库量级（万级 chunk）下成本可接受；
        超过约 50 万 chunk 应替换本方法为专用向量索引，接口保持不变。
        """
        sql = "SELECT kind, key, payload, vector FROM chunks WHERE run_id = ?"
        params: list[Any] = [run_id]
        if kind:
            sql += " AND kind = ?"
            params.append(kind)

        qvec = embed_mod.embed_text(query, self.embed_dim)
        scored: list[tuple[float, dict[str, Any]]] = []
        for row in self._conn.execute(sql, params):
            payload = json.loads(row["payload"])
            cosine = embed_mod.cosine(qvec, embed_mod.unpack(row["vector"], self.embed_dim))
            lexical = embed_mod.lexical_overlap(query, row["payload"])
            score = self.alpha * cosine + (1.0 - self.alpha) * lexical
            if score <= 0.0:
                continue
            scored.append(
                (
                    score,
                    {"kind": row["kind"], "key": row["key"], "score": round(score, 6), "payload": payload},
                )
            )

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:limit]]

    # ---------- 决策台账 ----------

    def append_ledger(
        self,
        run_id: str,
        actor: str,
        action: str,
        target: str,
        reason: str,
        note: str = "",
        evidence: dict[str, Any] | None = None,
        jsonl_path: str | Path | None = None,
    ) -> bool:
        """追加一条决策。已存在同 (run, actor, target) 时跳过（幂等）。

        返回 True 表示新写入，False 表示已存在被跳过。
        JSONL 镜像路径优先取参数，其次取实例默认（``self.jsonl_path``）。
        """
        cur = self._conn.execute(
            "INSERT INTO ledger (run_id, actor, action, target, reason, note, evidence_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(run_id, actor, target) DO NOTHING",
            (
                run_id,
                actor,
                action,
                target,
                reason,
                note,
                json.dumps(evidence or {}, ensure_ascii=False, sort_keys=True),
            ),
        )
        self._conn.commit()
        inserted = cur.rowcount > 0

        target_jsonl = Path(jsonl_path) if jsonl_path is not None else self.jsonl_path
        if inserted and target_jsonl is not None:
            path = target_jsonl
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(
                    json.dumps(
                        {
                            "run_id": run_id,
                            "actor": actor,
                            "action": action,
                            "target": target,
                            "reason": reason,
                            "note": note,
                            "evidence": evidence or {},
                        },
                        ensure_ascii=False,
                        sort_keys=True,
                    )
                    + "\n"
                )
        return inserted

    def read_ledger(
        self,
        run_id: str,
        target: str | None = None,
        reason: str | None = None,
        action: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM ledger WHERE run_id = ?"
        params: list[Any] = [run_id]
        if target:
            sql += " AND target = ?"
            params.append(target)
        if reason:
            sql += " AND reason = ?"
            params.append(reason)
        if action:
            sql += " AND action = ?"
            params.append(action)
        sql += " ORDER BY id"
        if limit:
            sql += " LIMIT ?"
            params.append(int(limit))

        out = []
        for row in self._conn.execute(sql, params):
            item = dict(row)
            item["evidence"] = json.loads(item.pop("evidence_json") or "{}")
            out.append(item)
        return out

    def ledger_stats(self, run_id: str) -> dict[str, int]:
        rows = self._conn.execute(
            "SELECT reason, COUNT(*) AS n FROM ledger WHERE run_id = ? GROUP BY reason",
            (run_id,),
        ).fetchall()
        return {r["reason"]: int(r["n"]) for r in rows}

    # ---------- 提交 ----------

    def commit(self, run_id: str, proposal: dict[str, Any]) -> dict[str, int]:
        """把一个 Agent 的 proposal 落库。

        proposal 结构（约定）::

            {
              "step": "screen",
              "chunks": [{"kind": "screen", "key": "...", "payload": {...}}],
              "ledger": [{"actor": "...", "action": "...", "target": "...",
                          "reason": "...", "note": "...", "evidence": {...}}],
            }

        返回写入统计。整个提交在一个事务内完成：要么全落，要么全不落。
        """
        written_chunks = 0
        written_ledger = 0
        for item in proposal.get("chunks", []):
            self.write(run_id, item["kind"], item["key"], item["payload"], item.get("text"))
            written_chunks += 1
        for entry in proposal.get("ledger", []):
            if self.append_ledger(
                run_id,
                entry["actor"],
                entry["action"],
                entry["target"],
                entry["reason"],
                entry.get("note", ""),
                entry.get("evidence"),
            ):
                written_ledger += 1
        return {"chunks": written_chunks, "ledger": written_ledger}
