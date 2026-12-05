"""命令行入口：doctor / demo / mcp / ask。

``doctor``  环境自检，不写任何数据
``sample``  由 scripts/make_sample_library.py 负责，这里只做校验
``demo``    跑完整策展流水线并输出简报
``mcp``     以 MCP server 方式启动（stdio）
``ask``     反查某张照片的取舍理由
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from curator import __version__
from curator.config import Config, load_config
from curator.logging import get_logger, setup_logging



def _default_run_id() -> str:
    from datetime import datetime

    return datetime.now().strftime("run-%Y%m%d-%H%M%S")


# ------------------------------------------------------------------ doctor


def cmd_doctor(cfg: Config) -> int:
    log = get_logger("cli.doctor")
    ok = True

    log.info("curator %s", __version__)
    log.info("Python %s", sys.version.split()[0])

    if sys.version_info < (3, 11):
        log.error("需要 Python 3.11+")
        ok = False

    log.info("db       %s", cfg.db_path)
    log.info("library  %s", cfg.library)
    log.info("out      %s", cfg.out_dir)
    log.info("embed_dim=%d alpha=%.2f target=%d", cfg.embed_dim, cfg.recall_alpha, cfg.target_count)

    if not cfg.library.exists():
        log.warning("照片库不存在（先跑 make sample）: %s", cfg.library)
    else:
        from curator.tools.photos import PHOTO_EXTS

        n = sum(1 for p in cfg.library.rglob("*") if p.is_file() and p.suffix.lower() in PHOTO_EXTS)
        log.info("照片库内照片数：%d", n)

    # 记忆库可写性与 schema 自检
    try:
        cfg.ensure_dirs()
        with cfg.open_store() as store:
            store.ensure_run("__doctor__", str(cfg.library))
            store.write("__doctor__", "meta", "selfcheck", {"ok": True})
            assert store.get("__doctor__", "meta", "selfcheck") == {"ok": True}
            hits = store.recall("__doctor__", "自检", limit=1)
        log.info("记忆库读写正常，混合检索返回 %d 条", len(hits))
    except Exception as exc:  # noqa: BLE001
        log.error("记忆库自检失败: %s: %s", type(exc).__name__, exc)
        ok = False

    # 协议层自检
    try:
        from curator.mcp import protocol

        assert protocol.make_initialize_result()["protocolVersion"]
        log.info("MCP 协议层正常")
    except Exception as exc:  # noqa: BLE001
        log.error("MCP 协议层异常: %s", exc)
        ok = False

    log.info("自检%s", "通过" if ok else "未通过")
    return 0 if ok else 1


# -------------------------------------------------------------------- demo


def cmd_demo(cfg: Config, run_id: str | None, library: str | None, target: int, limit: int | None) -> int:
    log = get_logger("cli.demo")
    from curator.agents.pipeline import Pipeline
    from curator.memory.checkpoint import reconstruct

    lib = Path(library) if library else cfg.library
    if not lib.exists():
        log.error("照片库不存在: %s（先跑 make sample）", lib)
        return 2

    run_id = run_id or _default_run_id()
    cfg.ensure_dirs()

    with cfg.open_store() as store:
        store.ensure_run(run_id, str(lib))

        pipeline = Pipeline(store, run_id, str(lib), target_count=target, scan_limit=limit)
        for result in pipeline.run_all():
            stage = result.get("stage")
            if stage is None:
                break
            log.info(
                "阶段 %-7s skipped=%-5s stats=%s",
                stage,
                result.get("skipped"),
                json.dumps(result.get("stats", {}), ensure_ascii=False),
            )

        state = reconstruct(store, run_id)
        if state["done"]:
            log.info("流水线完成：%s", ", ".join(state["completed"]))
        else:
            log.warning("流水线未完成，剩余：%s", ", ".join(state["pending"]))

        brief_payload = store.get(run_id, "brief", "brief.md") or {}
        markdown = brief_payload.get("markdown", "")
        if markdown:
            out_file = cfg.out_dir / "brief.md"
            out_file.write_text(markdown, encoding="utf-8")
            log.info("简报已写入 %s（%d 字符）", out_file, len(markdown))
            print()
            print(markdown[:1200])
            if len(markdown) > 1200:
                print(f"\n…（完整内容见 {out_file}）")
        else:
            log.error("未生成简报")

        ledger_file = cfg.out_dir / "ledger.jsonl"
        if ledger_file.exists():
            lines = sum(1 for _ in ledger_file.open(encoding="utf-8"))
            log.info("决策台账 %s（%d 条）", ledger_file, lines)

        print()
        print(f"run_id = {run_id}")
    return 0


# --------------------------------------------------------------------- ask


def cmd_ask(cfg: Config, run_id: str, target: str) -> int:
    log = get_logger("cli.ask")
    if not cfg.db_path.exists():
        log.error("记忆库不存在: %s", cfg.db_path)
        return 2

    with cfg.open_store() as store:
        rows = store.read_ledger(run_id, target=target)
        if not rows:
            # 退一步：按文件名模糊匹配
            all_rows = store.read_ledger(run_id)
            rows = [r for r in all_rows if target in r["target"]]

    if not rows:
        print(f"未找到与 {target!r} 相关的决策记录（run_id={run_id}）")
        return 1

    print(f"run_id = {run_id}")
    for row in rows:
        print(f"\n[{row['actor']}] {row['action']} → {row['reason']}")
        print(f"  文件: {row['target']}")
        if row.get("note"):
            print(f"  说明: {row['note']}")
        if row.get("evidence"):
            print(f"  依据: {json.dumps(row['evidence'], ensure_ascii=False)}")
    return 0


# ------------------------------------------------------------------- 入口


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="curator",
        description="家庭影像策展人：MCP + Skill 组合，RAG 无状态记忆",
    )
    parser.add_argument("--version", action="version", version=f"curator {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="环境自检")

    p_demo = sub.add_parser("demo", help="跑完整策展流水线")
    p_demo.add_argument("--run-id", default=None)
    p_demo.add_argument("--library", default=None)
    p_demo.add_argument("--target", type=int, default=None, help="目标入选张数")
    p_demo.add_argument("--limit", type=int, default=None, help="最多扫描多少张")

    p_mcp = sub.add_parser("mcp", help="以 MCP server 方式启动（stdio）")
    p_mcp.add_argument("--framed", action="store_true", help="使用 Content-Length 分帧")

    p_ask = sub.add_parser("ask", help="反查某张照片的取舍理由")
    p_ask.add_argument("--run-id", required=True)
    p_ask.add_argument("--target", required=True, help="文件路径或文件名片段")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = load_config()
    setup_logging(cfg.log_level)

    if args.command == "doctor":
        return cmd_doctor(cfg)
    if args.command == "demo":
        return cmd_demo(
            cfg,
            args.run_id,
            args.library,
            args.target if args.target is not None else cfg.target_count,
            args.limit,
        )
    if args.command == "mcp":
        from curator.mcp.server import serve

        return serve(cfg, framed=args.framed)
    if args.command == "ask":
        return cmd_ask(cfg, args.run_id, args.target)

    return 1


if __name__ == "__main__":
    sys.exit(main())
