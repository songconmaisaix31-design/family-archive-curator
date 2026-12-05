"""策展流水线：scan → screen → score → dedupe → select → brief。

每一步都是 ``step(state) -> Proposal`` 的纯函数式实现：
不持有状态、不直接写库，返回「想写什么」，由 ``MemoryStore.commit()`` 落库。

当前评分与相似度为**启发式占位**，用 ``TODO(model)`` 标注接缝位置。
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import defaultdict
from datetime import datetime
from typing import Any

from curator.agents.base import Proposal
from curator.memory.checkpoint import STAGE_KIND, STAGES, next_step, skip_marker_key
from curator.memory.store import MemoryStore
from curator.tools.photos import scan_library

# 无回忆价值的文件名特征（截图 / 票据 / 二维码）
SCREENSHOT_PATTERNS = re.compile(
    r"(screenshot|screen[_-]?shot|截屏|截图|微信图片|wechat|scan[_-]?\d|receipt|发票|票据|"
    r"qr[_-]?code|二维码|screenrecord)",
    re.IGNORECASE,
)

# 评分权重：技术质量 / 内容价值 / 时间独特性
W_TECH = 0.35
W_CONTENT = 0.40
W_UNIQUE = 0.25

#: 连拍判定窗口（秒）。同一事件内此窗口内拍摄且分数接近的照片视为连拍。
BURST_SECONDS = 5
#: 连拍判定的分数容差
BURST_SCORE_DELTA = 0.02


# ---------------------------------------------------------------- 工具函数


def _stable_hash_int(text: str) -> int:
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)


def _event_key(taken_at: str) -> str:
    """按「月 + 当日半天」粗聚类事件。"""
    try:
        dt = datetime.fromisoformat(taken_at)
    except ValueError:
        return "unknown"
    half = "AM" if dt.hour < 12 else "PM"
    return f"{dt:%Y-%m}-{dt:%d}-{half}"


def _score_tech(photo: dict[str, Any]) -> float:
    """技术质量启发式。

    TODO(model): 换成真实清晰度/曝光模型（如 Laplacian 方差 + 曝光直方图）。
    当前用「像素量」+「相机型号」做代理指标。
    注意：不用文件体积——压缩率差异会让高分辨率干净照片被误判。
    """
    mp = photo.get("megapixels")
    if mp is None:
        mp_score = 0.5
    else:
        # 1200 万像素为饱和点
        mp_score = min(1.0, float(mp) / 12.0)
    camera_bonus = 0.15 if photo.get("camera") else 0.0
    return min(1.0, 0.85 * mp_score + camera_bonus)


def _score_content(photo: dict[str, Any]) -> float:
    """内容价值启发式。

    TODO(model): 换成真实视觉/场景模型。
    当前用「文件名不含编号噪声」+「EXIF 完整」做代理。
    """
    name = photo.get("name", "")
    # 相机自动编号（IMG_0001 / DSC01234）说明非即时分享产物
    has_camera_seq = bool(re.search(r"(img|dsc|dscf|p\d{7})[_-]?\d{3,}", name, re.IGNORECASE))
    exif_bonus = 1.0 if photo.get("taken_source") == "exif" else 0.4
    return min(1.0, 0.6 * exif_bonus + (0.4 if has_camera_seq else 0.2))


def _score_unique(photo: dict[str, Any], event_totals: dict[str, int]) -> float:
    """时间独特性：同一事件里照片越少，单张的信息密度越高。"""
    total = event_totals.get(_event_key(photo.get("taken_at", "")), 1)
    return 1.0 / math.sqrt(max(1, total))


# ---------------------------------------------------------------- 各阶段


def stage_scan(state: dict[str, Any]) -> Proposal:
    """扫描照片库并写入 photo chunk。

    以文件系统为准：库内已有 photo 时复用，否则现扫。
    这样 ``scan`` 成为流水线真实的第一阶段，而不是依赖外部预写入。
    """
    photos = state["photos"] or scan_library(state["library"], limit=state.get("scan_limit"))
    run_id = state["run_id"]
    chunks = [
        {"kind": "photo", "key": p["path"], "payload": p}
        for p in photos
    ]
    stats = {
        "scanned": len(photos),
        "with_exif": sum(1 for p in photos if p.get("taken_source") == "exif"),
    }
    return Proposal(step="scan", chunks=chunks, stats=stats, skipped=not photos)


def stage_screen(state: dict[str, Any]) -> Proposal:
    photos = state["photos"]
    chunks: list[dict[str, Any]] = []
    ledger: list[dict[str, Any]] = []

    kept = 0
    for p in photos:
        name = p.get("name", "")
        path = p["path"]
        size = p.get("size") or 0
        mp = p.get("megapixels")

        if SCREENSHOT_PATTERNS.search(name):
            ledger.append(
                {
                    "actor": "screener",
                    "action": "drop",
                    "target": path,
                    "reason": "DROP_SCREENSHOT",
                    "note": "文件名命中截图/票据特征",
                    "evidence": {"matched_name": name},
                }
            )
            continue

        # 缩略图 / 损坏：能读到像素就以像素判定，读不到才用体积兜底。
        # 不能无条件用体积：高压缩率或纯色图的文件体积可能很小但分辨率正常。
        if mp is not None:
            too_small = mp < 0.05
            basis = {"megapixels": mp}
        else:
            too_small = size < 8 * 1024
            basis = {"size": size, "note": "无法读取像素尺寸，按体积兜底"}

        if too_small:
            ledger.append(
                {
                    "actor": "screener",
                    "action": "drop",
                    "target": path,
                    "reason": "DROP_BLUR",
                    "note": "文件过小或像素过低，判定为缩略图或损坏",
                    "evidence": basis,
                }
            )
            continue

        kept += 1
        chunks.append(
            {
                "kind": "screen",
                "key": path,
                "payload": {"path": path, "verdict": "keep", "taken_at": p.get("taken_at")},
            }
        )

    stats = {"input": len(photos), "kept": kept, "dropped": len(ledger)}
    return Proposal(
        step="screen",
        chunks=chunks,
        ledger=ledger,
        stats=stats,
        skipped=kept == 0,
        notes="" if kept else "无候选，标记 skipped",
    )


def stage_score(state: dict[str, Any]) -> Proposal:
    photos = [p for p in state["photos"] if p["path"] in state["kept_paths"]]
    if not photos:
        return Proposal(
            step="score",
            stats={"scored": 0},
            skipped=True,
            notes="筛选后无候选",
        )

    event_totals: dict[str, int] = defaultdict(int)
    for p in photos:
        event_totals[_event_key(p.get("taken_at", ""))] += 1

    chunks: list[dict[str, Any]] = []
    for p in photos:
        tech = _score_tech(p)
        content = _score_content(p)
        unique = _score_unique(p, event_totals)
        total = W_TECH * tech + W_CONTENT * content + W_UNIQUE * unique
        chunks.append(
            {
                "kind": "score",
                "key": p["path"],
                "payload": {
                    "path": p["path"],
                    "tech": round(tech, 4),
                    "content": round(content, 4),
                    "unique": round(unique, 4),
                    "total": round(total, 4),
                    "event": _event_key(p.get("taken_at", "")),
                },
            }
        )

    chunks.sort(key=lambda c: c["payload"]["total"], reverse=True)
    return Proposal(
        step="score",
        chunks=chunks,
        stats={
            "scored": len(chunks),
            "best": chunks[0]["payload"]["total"] if chunks else 0.0,
            "worst": chunks[-1]["payload"]["total"] if chunks else 0.0,
        },
    )


def stage_dedupe(state: dict[str, Any]) -> Proposal:
    """精确去重（SHA-256）+ 连拍折叠（同事件内相邻 N 秒、分数接近）。

    连拍折叠只在**局部时间窗口**内生效，而不是把整个事件折叠成一张：
    一个下午的生日会包含多个值得留的时刻，粗暴合并会丢掉信息。
    窗口长度由 ``BURST_SECONDS`` 控制。

    TODO(model): 换成感知哈希 / 嵌入相似度，可识别裁剪、旋转、二次压缩后的重复。
    """
    photos_by_path = {p["path"]: p for p in state["photos"]}
    scores = list(state["scores"])

    chunks: list[dict[str, Any]] = []
    ledger: list[dict[str, Any]] = []
    seen_sha: dict[str, str] = {}
    kept = 0

    # 先按 SHA 精确去重，再按事件 + 时间分组做连拍折叠
    survivors: list[dict[str, Any]] = []
    for s in sorted(scores, key=lambda x: x["total"], reverse=True):
        path = s["path"]
        sha = photos_by_path.get(path, {}).get("sha256", "")
        if sha and sha in seen_sha:
            ledger.append(
                {
                    "actor": "deduper",
                    "action": "merge",
                    "target": path,
                    "reason": "DROP_DUPLICATE",
                    "note": f"与 {seen_sha[sha]} 内容完全相同",
                    "evidence": {"sha256": sha, "duplicate_of": seen_sha[sha]},
                }
            )
            continue
        if sha:
            seen_sha[sha] = path
        survivors.append(s)

    # 按事件分组，组内按拍摄时间排序，扫描连拍窗口
    by_event: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in survivors:
        by_event[s.get("event", "")].append(s)

    for event, group in by_event.items():
        def _t(item: dict[str, Any]) -> str:
            return photos_by_path.get(item["path"], {}).get("taken_at", "")

        ordered = sorted(group, key=_t)
        representative: dict[str, Any] | None = None
        rep_time: datetime | None = None

        for cand in ordered:
            taken = _t(cand)
            try:
                cand_time = datetime.fromisoformat(taken)
            except ValueError:
                cand_time = None

            if (
                representative is not None
                and rep_time is not None
                and cand_time is not None
                and 0 <= (cand_time - rep_time).total_seconds() <= BURST_SECONDS
                and abs(cand["total"] - representative["total"]) <= BURST_SCORE_DELTA
            ):
                # 连拍：保留分数更高的一张
                if cand["total"] > representative["total"]:
                    loser = representative
                    representative = cand
                    rep_time = cand_time
                else:
                    loser = cand
                ledger.append(
                    {
                        "actor": "deduper",
                        "action": "merge",
                        "target": loser["path"],
                        "reason": "DROP_DUPLICATE",
                        "note": f"事件 {event} 内的连拍，保留更优帧",
                        "evidence": {
                            "event": event,
                            "window_seconds": BURST_SECONDS,
                            "kept": representative["path"],
                            "score_gap": round(abs(cand["total"] - loser["total"]), 4),
                        },
                    }
                )
                continue

            representative = cand
            rep_time = cand_time

        # group 内已确定保留者：未被 merge 掉的就是保留者
        dropped_in_group = {r["target"] for r in ledger if r["action"] == "merge"}
        for cand in ordered:
            if cand["path"] in dropped_in_group:
                continue
            kept += 1
            chunks.append(
                {
                    "kind": "dedupe",
                    "key": cand["path"],
                    "payload": {
                        "path": cand["path"],
                        "score": cand["total"],
                        "event": event,
                        "taken_at": _t(cand),
                    },
                }
            )

    return Proposal(
        step="dedupe",
        chunks=chunks,
        ledger=ledger,
        stats={
            "input": len(scores),
            "after_exact_dedupe": len(survivors),
            "kept": kept,
            "folded": len(ledger),
        },
        skipped=kept == 0,
    )


def stage_select(state: dict[str, Any]) -> Proposal:
    """代表性选片：全局分数 + 事件覆盖 + 时间覆盖度。"""
    candidates = sorted(state["deduped"], key=lambda c: c["score"], reverse=True)
    target = state.get("target_count", 50)

    if not candidates:
        return Proposal(step="select", stats={"selected": 0}, skipped=True, notes="去重后无候选")

    picked: list[dict[str, Any]] = []
    ledger: list[dict[str, Any]] = []
    event_hits: dict[str, int] = defaultdict(int)
    month_hits: dict[str, int] = defaultdict(int)

    def month_of(event: str) -> str:
        return event[:7] if len(event) >= 7 else "unknown"

    # 第一轮：每个事件保一张代表
    for cand in candidates:
        if len(picked) >= target:
            break
        if event_hits[cand["event"]] == 0:
            event_hits[cand["event"]] += 1
            month_hits[month_of(cand["event"])] += 1
            picked.append(cand)
            ledger.append(
                {
                    "actor": "representor",
                    "action": "pick",
                    "target": cand["path"],
                    "reason": "PICK_EVENT_REPRESENTATIVE",
                    "note": f"事件 {cand['event']} 的代表帧",
                    "evidence": {"score": cand["score"], "event": cand["event"]},
                }
            )

    # 第二轮：按分数补齐，但限制单事件最多 3 张，保证时间覆盖
    for cand in candidates:
        if len(picked) >= target:
            break
        if any(p["path"] == cand["path"] for p in picked):
            continue
        if event_hits[cand["event"]] >= 3:
            continue
        event_hits[cand["event"]] += 1
        picked.append(cand)
        ledger.append(
            {
                "actor": "representor",
                "action": "pick",
                "target": cand["path"],
                "reason": "PICK_TIME_COVERAGE",
                "note": f"在时间覆盖约束下按分数补齐（{month_of(cand['event'])}）",
                "evidence": {"score": cand["score"], "month": month_of(cand["event"])},
            }
        )

    chunks = [
        {
            "kind": "selection",
            "key": p["path"],
            "payload": {"path": p["path"], "score": p["score"], "event": p["event"]},
        }
        for p in picked
    ]
    return Proposal(
        step="select",
        chunks=chunks,
        ledger=ledger,
        stats={
            "candidates": len(candidates),
            "selected": len(picked),
            "target": target,
            "months_covered": len(month_hits),
        },
    )


def stage_brief(state: dict[str, Any]) -> Proposal:
    """生成 Markdown 成长简报 + 选片清单。"""
    selected = state["selected"]
    photos_by_path = {p["path"]: p for p in state["photos"]}
    ledger_rows = state["store"].read_ledger(state["run_id"])
    stats = state["store"].ledger_stats(state["run_id"])

    lines: list[str] = []
    lines.append("# 家庭影像年度简报")
    lines.append("")
    lines.append(f"- 策展批次：`{state['run_id']}`")
    lines.append(f"- 照片库：`{state['library']}`")
    lines.append(f"- 扫描总数：{state['scanned']} 张")
    lines.append(f"- 最终入选：{len(selected)} 张")
    lines.append(f"- 决策记录：{len(ledger_rows)} 条")
    lines.append("")

    lines.append("## 取舍概况")
    lines.append("")
    lines.append("| 理由码 | 条数 |")
    lines.append("|---|---|")
    for reason in sorted(stats):
        lines.append(f"| `{reason}` | {stats[reason]} |")
    lines.append("")

    lines.append("## 入选照片")
    lines.append("")
    for idx, item in enumerate(selected, 1):
        photo = photos_by_path.get(item["path"], {})
        reason = next(
            (r["reason"] for r in ledger_rows if r["target"] == item["path"] and r["action"] == "pick"),
            "PICK_EVENT_REPRESENTATIVE",
        )
        lines.append(
            f"{idx}. `{photo.get('name', item['path'])}` — "
            f"{photo.get('taken_at', '未知时间')} · 评分 {item['score']:.3f} · 理由 `{reason}`"
        )
    lines.append("")

    lines.append("## 为什么没选这张")
    lines.append("")
    dropped = [r for r in ledger_rows if r["action"] in ("drop", "merge")]
    if dropped:
        for row in dropped[:15]:
            lines.append(f"- `{row['target']}` → `{row['reason']}`（{row['note']}）")
        if len(dropped) > 15:
            lines.append(f"- …另有 {len(dropped) - 15} 条，见 `out/ledger.jsonl`")
    else:
        lines.append("- 本次没有淘汰记录。")
    lines.append("")

    lines.append("## 说明")
    lines.append("")
    lines.append(
        "> 本次评分与相似度为启发式占位实现，未接入视觉模型。"
        "理由码与决策台账为真实记录，可逐张追问。"
    )
    lines.append("")

    brief = "\n".join(lines)
    return Proposal(
        step="brief",
        chunks=[{"kind": "brief", "key": "brief.md", "payload": {"markdown": brief}}],
        stats={"chars": len(brief), "selected": len(selected)},
    )


STAGE_FUNCS = {
    "scan": stage_scan,
    "screen": stage_screen,
    "score": stage_score,
    "dedupe": stage_dedupe,
    "select": stage_select,
    "brief": stage_brief,
}


# ---------------------------------------------------------------- 编排


def build_state(
    store: MemoryStore,
    run_id: str,
    library: str,
    target_count: int = 50,
    scan_limit: int | None = None,
) -> dict[str, Any]:
    """从记忆库重建流水线状态。**这是唯一的取状态入口。**"""
    photos = store.list_chunks(run_id, "photo")
    screens = {c["path"]: c for c in store.list_chunks(run_id, "screen")}
    scores = store.list_chunks(run_id, "score")
    deduped = store.list_chunks(run_id, "dedupe")
    selected = store.list_chunks(run_id, "selection")

    return {
        "run_id": run_id,
        "library": library,
        "target_count": target_count,
        "scan_limit": scan_limit,
        "store": store,
        "photos": photos,
        "scanned": len(photos),
        "kept_paths": set(screens),
        "scores": scores,
        "deduped": deduped,
        "selected": selected,
    }


def run_step(
    store: MemoryStore,
    run_id: str,
    library: str,
    target_count: int = 50,
    stage: str | None = None,
    scan_limit: int | None = None,
) -> dict[str, Any]:
    """执行一个阶段：reconstruct → step → commit。

    ``stage`` 缺省时由 ``next_step()`` 依据库内产物推导，因此重跑安全。
    """
    step_name = stage or next_step(store, run_id)
    if step_name is None:
        return {"run_id": run_id, "done": True, "stage": None, "message": "全部阶段已完成"}

    if step_name not in STAGE_FUNCS:
        raise ValueError(f"未知阶段: {step_name}，可选 {STAGES}")

    state = build_state(store, run_id, library, target_count, scan_limit)
    proposal = STAGE_FUNCS[step_name](state)
    chunks = list(proposal.chunks)
    if proposal.skipped and not chunks:
        # 无候选也要留下「本阶段已处理」的痕迹，否则断点永远推不动。
        chunks.append(
            {
                "kind": "meta",
                "key": skip_marker_key(step_name),
                "payload": {
                    "stage": step_name,
                    "status": "skipped",
                    "stats": proposal.stats,
                    "notes": proposal.notes,
                },
            }
        )
    written = store.commit(run_id, {"step": step_name, "chunks": chunks, "ledger": proposal.ledger})

    return {
        "run_id": run_id,
        "stage": step_name,
        "skipped": proposal.skipped,
        "stats": proposal.stats,
        "written": written,
        "notes": proposal.notes,
        "next": next_step(store, run_id),
    }


class Pipeline:
    """把整条流水线跑到底的便捷封装（等价于循环调用 ``run_step``）。"""

    def __init__(
        self,
        store: MemoryStore,
        run_id: str,
        library: str,
        target_count: int = 50,
        scan_limit: int | None = None,
    ):
        self.store = store
        self.run_id = run_id
        self.library = library
        self.target_count = target_count
        self.scan_limit = scan_limit

    def run_all(self, max_steps: int = 16) -> list[dict[str, Any]]:
        results = []
        for _ in range(max_steps):
            result = run_step(
                self.store,
                self.run_id,
                self.library,
                self.target_count,
                scan_limit=self.scan_limit,
            )
            results.append(result)
            if result.get("done"):
                break
        return results


def seed_from_library(store: MemoryStore, run_id: str, library: str, limit: int | None = None) -> int:
    """把照片库扫描结果**预**写入记忆（先扫描、后分阶段调试时用）。

    正常流程不需要它：``scan`` 阶段自己会扫库。
    """
    photos = scan_library(library, limit=limit)
    store.write_many(run_id, "photo", [(p["path"], p) for p in photos])
    return len(photos)


__all__ = [
    "Pipeline",
    "run_step",
    "build_state",
    "seed_from_library",
    "STAGE_FUNCS",
    "STAGES",
    "STAGE_KIND",
]
