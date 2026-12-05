"""测试：记忆层（存储、混合检索、台账幂等、checkpoint 推进）。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from curator.memory import embed  # noqa: E402
from curator.memory.checkpoint import STAGES, next_step, reconstruct  # noqa: E402
from curator.memory.store import MemoryStore  # noqa: E402


class TestEmbed(unittest.TestCase):
    def test_deterministic(self) -> None:
        a = embed.embed_text("家庭 成长 简报", 64)
        b = embed.embed_text("家庭 成长 简报", 64)
        self.assertEqual(a, b)

    def test_unit_norm(self) -> None:
        vec = embed.embed_text("孩子的年度成长回顾", 128)
        norm = sum(v * v for v in vec) ** 0.5
        self.assertAlmostEqual(norm, 1.0, places=6)

    def test_empty_text_zero_vector(self) -> None:
        vec = embed.embed_text("   ", 32)
        self.assertEqual(sum(abs(v) for v in vec), 0.0)

    def test_different_text_different_vector(self) -> None:
        self.assertNotEqual(embed.embed_text("生日", 64), embed.embed_text("毕业", 64))

    def test_cjk_bigram_tokenization(self) -> None:
        tokens = embed._tokens("成长简报")
        self.assertIn("成长", tokens)
        self.assertIn("长简", tokens)
        self.assertIn("简报", tokens)

    def test_lexical_overlap(self) -> None:
        self.assertGreater(embed.lexical_overlap("成长 简报", "成长 简报"), 0.99)
        self.assertEqual(embed.lexical_overlap("足球", "婚礼"), 0.0)

    def test_pack_unpack_roundtrip(self) -> None:
        vec = embed.embed_text("测试", 16)
        self.assertEqual(embed.unpack(embed.pack(vec), 16), vec)

    def test_unpack_dim_mismatch_returns_zeros(self) -> None:
        vec = embed.embed_text("测试", 16)
        self.assertEqual(embed.unpack(embed.pack(vec), 32), [0.0] * 32)


class TestStore(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "m.db"
        self.store = MemoryStore(self.db, embed_dim=64, alpha=0.65)
        self.store.ensure_run("r1", "/photos")

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def test_write_and_get(self) -> None:
        self.store.write("r1", "photo", "/a.jpg", {"path": "/a.jpg", "size": 100})
        got = self.store.get("r1", "photo", "/a.jpg")
        self.assertEqual(got["size"], 100)

    def test_write_is_upsert(self) -> None:
        self.store.write("r1", "photo", "/a.jpg", {"v": 1})
        self.store.write("r1", "photo", "/a.jpg", {"v": 2})
        self.assertEqual(self.store.get("r1", "photo", "/a.jpg")["v"], 2)
        self.assertEqual(self.store.count("r1", "photo"), 1)

    def test_write_invalid_kind_raises(self) -> None:
        with self.assertRaises(ValueError):
            self.store.write("r1", "nonsense", "k", {})

    def test_write_many(self) -> None:
        n = self.store.write_many(
            "r1", "photo", [(f"/p{i}.jpg", {"path": f"/p{i}.jpg"}) for i in range(5)]
        )
        self.assertEqual(n, 5)
        self.assertEqual(self.store.count("r1", "photo"), 5)

    def test_recall_ranks_relevant_first(self) -> None:
        self.store.write("r1", "brief", "b1", {"title": "孩子的成长简报"}, text="孩子的成长简报")
        self.store.write("r1", "brief", "b2", {"title": "汽车保养记录"}, text="汽车保养记录")
        hits = self.store.recall("r1", "成长 简报", kind="brief", limit=2)
        self.assertEqual(hits[0]["key"], "b1")

    def test_recall_kind_filter(self) -> None:
        self.store.write("r1", "photo", "p", {"t": "成长"}, text="成长")
        self.store.write("r1", "brief", "b", {"t": "成长"}, text="成长")
        hits = self.store.recall("r1", "成长", kind="photo")
        self.assertEqual([h["kind"] for h in hits], ["photo"])

    def test_recall_empty_query_returns_nothing(self) -> None:
        self.store.write("r1", "photo", "p", {"t": "x"})
        self.assertEqual(self.store.recall("r1", "", limit=5), [])

    def test_ledger_idempotent(self) -> None:
        first = self.store.append_ledger("r1", "screener", "drop", "/a.jpg", "DROP_BLUR")
        second = self.store.append_ledger("r1", "screener", "drop", "/a.jpg", "DROP_BLUR")
        self.assertTrue(first)
        self.assertFalse(second)
        self.assertEqual(len(self.store.read_ledger("r1")), 1)
        self.assertEqual(self.store.ledger_stats("r1"), {"DROP_BLUR": 1})

    def test_ledger_different_actor_same_target(self) -> None:
        self.store.append_ledger("r1", "screener", "keep", "/a.jpg", "PICK_TIME_COVERAGE")
        self.store.append_ledger("r1", "representor", "pick", "/a.jpg", "PICK_EVENT_REPRESENTATIVE")
        self.assertEqual(len(self.store.read_ledger("r1", target="/a.jpg")), 2)

    def test_ledger_jsonl_mirror(self) -> None:
        jsonl = Path(self.tmp.name) / "ledger.jsonl"
        self.store.jsonl_path = jsonl
        self.store.append_ledger("r1", "screener", "drop", "/a.jpg", "DROP_BLUR")
        # 幂等重放不应重复写 JSONL
        self.store.append_ledger("r1", "screener", "drop", "/a.jpg", "DROP_BLUR")
        self.assertEqual(len(jsonl.read_text(encoding="utf-8").strip().splitlines()), 1)

    def test_ledger_read_filters(self) -> None:
        self.store.append_ledger("r1", "screener", "drop", "/a.jpg", "DROP_BLUR")
        self.store.append_ledger("r1", "screener", "drop", "/b.jpg", "DROP_SCREENSHOT")
        self.assertEqual(len(self.store.read_ledger("r1", reason="DROP_BLUR")), 1)
        self.assertEqual(len(self.store.read_ledger("r1", action="drop")), 2)

    def test_commit_writes_chunks_and_ledger(self) -> None:
        proposal = {
            "step": "screen",
            "chunks": [{"kind": "screen", "key": "/a.jpg", "payload": {"path": "/a.jpg"}}],
            "ledger": [
                {
                    "actor": "screener",
                    "action": "drop",
                    "target": "/b.jpg",
                    "reason": "DROP_BLUR",
                    "evidence": {"size": 1},
                }
            ],
        }
        stats = self.store.commit("r1", proposal)
        self.assertEqual(stats, {"chunks": 1, "ledger": 1})
        self.assertEqual(self.store.count("r1", "screen"), 1)


class TestCheckpoint(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.tmp.name) / "m.db", embed_dim=32)
        self.store.ensure_run("r1", "/photos")

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def test_next_step_starts_at_scan(self) -> None:
        self.assertEqual(next_step(self.store, "r1"), "scan")

    def test_next_step_advances(self) -> None:
        self.store.write("r1", "photo", "/a.jpg", {"path": "/a.jpg"})
        self.assertEqual(next_step(self.store, "r1"), "screen")
        self.store.write("r1", "screen", "/a.jpg", {"path": "/a.jpg"})
        self.assertEqual(next_step(self.store, "r1"), "score")

    def test_next_step_none_when_complete(self) -> None:
        kinds = ["photo", "screen", "score", "dedupe", "selection", "brief"]
        for kind in kinds:
            self.store.write("r1", kind, "k", {})
        self.assertIsNone(next_step(self.store, "r1"))

    def test_reconstruct_reports_progress(self) -> None:
        self.store.write("r1", "photo", "/a.jpg", {"path": "/a.jpg"})
        state = reconstruct(self.store, "r1")
        self.assertEqual(state["completed"], ["scan"])
        self.assertEqual(state["next"], "screen")
        self.assertFalse(state["done"])
        self.assertEqual(len(state["pending"]), len(STAGES) - 1)

    def test_reconstruct_is_pure(self) -> None:
        # 连续两次重建结果一致：状态只由库内容决定
        self.store.write("r1", "photo", "/a.jpg", {"path": "/a.jpg"})
        self.assertEqual(reconstruct(self.store, "r1"), reconstruct(self.store, "r1"))


if __name__ == "__main__":
    unittest.main()
