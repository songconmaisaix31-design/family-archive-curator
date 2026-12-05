"""测试：策展流水线（端到端，含幂等重跑与崩溃恢复）。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from curator.agents.pipeline import (  # noqa: E402
    Pipeline,
    run_step,
    seed_from_library,
    stage_screen,
    stage_select,
)
from curator.memory.checkpoint import STAGES, reconstruct  # noqa: E402
from curator.memory.store import MemoryStore  # noqa: E402
from make_sample_library import make_photo_bytes, write_library  # noqa: E402


class PipelineTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._lib_tmp = tempfile.TemporaryDirectory()
        cls.library = Path(cls._lib_tmp.name) / "lib"
        write_library(cls.library, count=40)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._lib_tmp.cleanup()

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = MemoryStore(self.root / "m.db", embed_dim=64, jsonl_path=self.root / "l.jsonl")
        self.run_id = "test-run"
        self.store.ensure_run(self.run_id, str(self.library))

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()


class TestPipeline(PipelineTestBase):
    def test_full_run_completes_all_stages(self) -> None:
        """从零起跑：scan 阶段自己扫库，不需要外部预写入。"""
        results = Pipeline(self.store, self.run_id, str(self.library)).run_all()
        stages = [r["stage"] for r in results if r["stage"]]
        self.assertEqual(stages, list(STAGES))
        self.assertGreater(self.store.count(self.run_id, "photo"), 0)
        state = reconstruct(self.store, self.run_id)
        self.assertTrue(state["done"])

    def test_brief_is_non_empty(self) -> None:
        seed_from_library(self.store, self.run_id, str(self.library))
        Pipeline(self.store, self.run_id, str(self.library)).run_all()
        brief = self.store.get(self.run_id, "brief", "brief.md")
        self.assertIsNotNone(brief)
        self.assertIn("家庭影像年度简报", brief["markdown"])
        self.assertGreater(len(brief["markdown"]), 500)

    def test_every_selected_photo_has_reason(self) -> None:
        """交付契约：每张入选照片都必须有 reason。"""
        seed_from_library(self.store, self.run_id, str(self.library))
        Pipeline(self.store, self.run_id, str(self.library)).run_all()

        selected = self.store.list_chunks(self.run_id, "selection")
        self.assertGreater(len(selected), 0)
        picks = {r["target"] for r in self.store.read_ledger(self.run_id, action="pick")}
        for item in selected:
            self.assertIn(item["path"], picks, f"入选但无理由: {item['path']}")

    def test_screenshots_dropped(self) -> None:
        seed_from_library(self.store, self.run_id, str(self.library))
        Pipeline(self.store, self.run_id, str(self.library)).run_all()
        reasons = self.store.ledger_stats(self.run_id)
        self.assertIn("DROP_SCREENSHOT", reasons)
        self.assertGreaterEqual(reasons["DROP_SCREENSHOT"], 3)

    def test_exact_duplicates_folded(self) -> None:
        seed_from_library(self.store, self.run_id, str(self.library))
        Pipeline(self.store, self.run_id, str(self.library)).run_all()
        reasons = self.store.ledger_stats(self.run_id)
        self.assertIn("DROP_DUPLICATE", reasons)

    def test_time_coverage_multi_month(self) -> None:
        seed_from_library(self.store, self.run_id, str(self.library))
        result = None
        for r in Pipeline(self.store, self.run_id, str(self.library)).run_all():
            if r["stage"] == "select":
                result = r
        self.assertIsNotNone(result)
        self.assertGreater(result["stats"]["months_covered"], 6)

    def test_respects_target_count(self) -> None:
        seed_from_library(self.store, self.run_id, str(self.library))
        Pipeline(self.store, self.run_id, str(self.library), target_count=5).run_all()
        self.assertLessEqual(self.store.count(self.run_id, "selection"), 5)


class TestIdempotency(PipelineTestBase):
    def test_rerun_does_not_duplicate_ledger(self) -> None:
        seed_from_library(self.store, self.run_id, str(self.library))
        Pipeline(self.store, self.run_id, str(self.library)).run_all()
        first = len(self.store.read_ledger(self.run_id))

        # 用同一 run_id 全量重跑前半段
        for stage in ("screen", "score", "dedupe"):
            run_step(self.store, self.run_id, str(self.library), stage=stage)

        second = len(self.store.read_ledger(self.run_id))
        self.assertEqual(first, second, "重跑不应产生重复台账")

    def test_resume_from_checkpoint(self) -> None:
        """模拟崩溃：只跑前两步，然后新进程续跑。"""
        seed_from_library(self.store, self.run_id, str(self.library))
        run_step(self.store, self.run_id, str(self.library), stage="screen")
        run_step(self.store, self.run_id, str(self.library), stage="score")

        state = reconstruct(self.store, self.run_id)
        self.assertEqual(state["next"], "dedupe")

        # 新建 store（模拟进程重启），只凭库内容继续
        with MemoryStore(self.root / "m.db", embed_dim=64) as fresh:
            results = Pipeline(fresh, self.run_id, str(self.library)).run_all()
            stages = [r["stage"] for r in results if r["stage"]]
            self.assertEqual(stages, ["dedupe", "select", "brief"])
            self.assertTrue(reconstruct(fresh, self.run_id)["done"])

    def test_run_step_after_complete_is_noop(self) -> None:
        seed_from_library(self.store, self.run_id, str(self.library))
        Pipeline(self.store, self.run_id, str(self.library)).run_all()
        before = len(self.store.read_ledger(self.run_id))
        result = run_step(self.store, self.run_id, str(self.library))
        self.assertTrue(result.get("done"))
        self.assertEqual(len(self.store.read_ledger(self.run_id)), before)


class TestEdgeCases(PipelineTestBase):
    def test_empty_library_skips_without_crash(self) -> None:
        empty = self.root / "empty"
        empty.mkdir()
        store = MemoryStore(self.root / "e.db", embed_dim=32)
        try:
            store.ensure_run("e", str(empty))
            seed_from_library(store, "e", str(empty))
            results = Pipeline(store, "e", str(empty)).run_all()
            self.assertTrue(any(r.get("skipped") for r in results))
            self.assertTrue(reconstruct(store, "e")["done"])
        finally:
            store.close()

    def test_screen_keeps_high_mp_tiny_file(self) -> None:
        """回归：高分辨率但文件体积小的图片不应被误判为糊图。"""
        state = {
            "run_id": "x",
            "photos": [
                {
                    "path": "/p/a.jpg",
                    "name": "IMG_0001.jpg",
                    "size": 5000,
                    "megapixels": 6.0,
                    "taken_at": "2026-01-01 10:00:00",
                }
            ],
        }
        proposal = stage_screen(state)
        self.assertEqual(proposal.stats["kept"], 1)

    def test_screen_drops_when_no_dimension_and_tiny(self) -> None:
        state = {
            "run_id": "x",
            "photos": [{"path": "/p/b.jpg", "name": "IMG_0002.jpg", "size": 100}],
        }
        proposal = stage_screen(state)
        self.assertEqual(proposal.stats["kept"], 0)
        self.assertEqual(proposal.ledger[0]["reason"], "DROP_BLUR")

    def test_select_handles_empty_candidates(self) -> None:
        proposal = stage_select({"run_id": "x", "deduped": [], "target_count": 10})
        self.assertTrue(proposal.skipped)
        self.assertEqual(proposal.stats["selected"], 0)


if __name__ == "__main__":
    unittest.main()
