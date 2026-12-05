"""可替换的嵌入器。

当前实现是**确定性哈希向量**：不联网、不下载模型、结果稳定可复现，
用于打通「写入 → 检索 → 重建」整条链路。

TODO(model): 生产环境应替换为 CLIP（图文）或 BGE-M3（多语）等本地模型。
本文件是唯一的替换点：只要提供 ``embed_text(text) -> list[float]``
且维度与 ``CURATOR_EMBED_DIM`` 一致，上层代码无需改动。
"""

from __future__ import annotations

import hashlib
import math
import struct
from array import array


def _tokens(text: str) -> list[str]:
    """中文友好的粗切分：ASCII 词 + 中文二元组。

    中文没有空格，按字符二元组切分可以避免引入分词器依赖。
    """
    out: list[str] = []
    buf: list[str] = []
    cjk_run: list[str] = []

    def flush_ascii() -> None:
        if buf:
            out.append("".join(buf).lower())
            buf.clear()

    def flush_cjk() -> None:
        if not cjk_run:
            return
        if len(cjk_run) == 1:
            out.append(cjk_run[0])
        else:
            for i in range(len(cjk_run) - 1):
                out.append(cjk_run[i] + cjk_run[i + 1])
        cjk_run.clear()

    for ch in text:
        if ch.isascii() and (ch.isalnum() or ch in "-_"):
            flush_cjk()
            buf.append(ch)
        elif "\u4e00" <= ch <= "\u9fff":
            flush_ascii()
            cjk_run.append(ch)
        else:
            flush_ascii()
            flush_cjk()
    flush_ascii()
    flush_cjk()
    return out


def embed_text(text: str, dim: int = 256) -> list[float]:
    """把文本映射为 L2 归一化的确定性向量。

    做法：每个 token 用 blake2b 散列到 ``dim`` 个桶中的一个，
    按散列符号累加，最后归一化。类似 hashing trick（feature hashing）。
    """
    vec = [0.0] * dim
    for token in _tokens(text):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if digest[4] & 1 else -1.0
        vec[bucket] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [v / norm for v in vec]


def pack(vec: list[float]) -> bytes:
    """float32 小端打包，写入 SQLite BLOB。"""
    return array("f", vec).tobytes()


def unpack(blob: bytes | None, dim: int) -> list[float]:
    if not blob:
        return [0.0] * dim
    arr = array("f")
    arr.frombytes(blob)
    vals = arr.tolist()
    if len(vals) != dim:
        # 维度变了（换模型），退化为零向量，避免崩在检索里
        return [0.0] * dim
    return vals


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    n = min(len(a), len(b))
    dot = 0.0
    for i in range(n):
        dot += a[i] * b[i]
    return dot  # 双方已归一化


def lexical_overlap(query: str, document: str) -> float:
    """词法重合度：token 集合的 Jaccard 系数。"""
    q = set(_tokens(query))
    d = set(_tokens(document))
    if not q or not d:
        return 0.0
    inter = len(q & d)
    union = len(q | d)
    return inter / union if union else 0.0


def truncate_for_dims(vec: list[float], dim: int) -> list[float]:
    """把向量调整到目标维度（换模型过渡期用，正常不需调用）。"""
    if len(vec) == dim:
        return vec
    if len(vec) > dim:
        return vec[:dim]
    return vec + [0.0] * (dim - len(vec))


def size_of(vec: list[float]) -> int:
    return struct.calcsize(f"{len(vec)}f")
