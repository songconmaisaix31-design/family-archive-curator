#!/usr/bin/env python3
"""生成合成样片库（带**真实 EXIF** DateTimeOriginal）。

用途：初赛演示与自动化测试，避免依赖用户真实照片。

注意：决赛要求基于真实 NAS 环境调试、禁止模拟数据。
本脚本只用于本地验证链路，正式演示请把 ``CURATOR_LIBRARY`` 指向真实照片库。

实现说明：JPEG 用最小基线编码手写生成（全零 DCT 系数 + 自定义 Huffman 表），
解码后是一块纯中灰的合法图像；EXIF APP1 段结构完整，
``curator.tools.photos.parse_jpeg_exif`` 能真实解析出拍摄时间。
"""

from __future__ import annotations

import argparse
import math
import random
import struct
import sys
from datetime import datetime
from pathlib import Path

# --------------------------------------------------------------- EXIF / TIFF


def build_tiff(make: str, model: str, dt_text: str, orientation: int = 1) -> bytes:
    """构造最小合法 TIFF（IFD0 + ExifIFD），含 DateTimeOriginal。"""
    E = "<"

    def ascii_b(text: str) -> bytes:
        return text.encode("ascii") + b"\x00"

    make_b = ascii_b(make)
    model_b = ascii_b(model)
    dt_b = ascii_b(dt_text)
    assert len(dt_b) == 20, dt_text

    n0 = 5
    ifd0_off = 8
    ifd0_size = 2 + n0 * 12 + 4
    data_off = ifd0_off + ifd0_size

    off_make = data_off
    off_model = off_make + len(make_b)
    off_dt = off_model + len(model_b)
    exif_ifd_off = off_dt + len(dt_b)

    n1 = 1
    exif_ifd_size = 2 + n1 * 12 + 4
    off_dt_orig = exif_ifd_off + exif_ifd_size

    def entry(tag: int, typ: int, count: int, value4: bytes) -> bytes:
        return struct.pack(E + "HHI", tag, typ, count) + value4

    def ascii_entry(tag: int, raw: bytes, offset: int) -> bytes:
        """ASCII 条目：<=4 字节时值内联，否则存偏移（符合 TIFF 规范）。"""
        if len(raw) <= 4:
            padded = raw + b"\x00" * (4 - len(raw))
            return struct.pack(E + "HHI", tag, 2, len(raw)) + padded
        return struct.pack(E + "HHI", tag, 2, len(raw)) + struct.pack(E + "I", offset)

    out = bytearray()
    out += b"II" + struct.pack(E + "H", 42) + struct.pack(E + "I", ifd0_off)

    out += struct.pack(E + "H", n0)
    out += ascii_entry(0x010F, make_b, off_make)
    out += ascii_entry(0x0110, model_b, off_model)
    out += entry(0x0112, 3, 1, struct.pack(E + "H", orientation) + b"\x00\x00")
    out += ascii_entry(0x0132, dt_b, off_dt)
    out += entry(0x8769, 4, 1, struct.pack(E + "I", exif_ifd_off))
    out += struct.pack(E + "I", 0)

    assert len(out) == data_off
    out += make_b + model_b + dt_b

    assert len(out) == exif_ifd_off
    out += struct.pack(E + "H", n1)
    out += ascii_entry(0x9003, dt_b, off_dt_orig)
    out += struct.pack(E + "I", 0)

    assert len(out) == off_dt_orig
    out += dt_b
    return bytes(out)


def build_app1(make: str, model: str, dt_text: str, orientation: int = 1) -> bytes:
    payload = b"Exif\x00\x00" + build_tiff(make, model, dt_text, orientation)
    if len(payload) + 2 > 0xFFFF:
        raise ValueError("APP1 过大")
    return b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload


# -------------------------------------------------------------------- JPEG


def build_jpeg(width: int, height: int, app1: bytes) -> bytes:
    """最小基线 JPEG，灰度，全零 DCT 系数。

    使用自定义 Huffman 表：DC 表只有符号 0（1 位码 '0'），
    AC 表只有 EOB 0x00（1 位码 '0'），因此每个块熵编码只需 2 bit。
    """
    if width <= 0 or height <= 0:
        raise ValueError("宽高必须为正")
    if width > 65535 or height > 65535:
        raise ValueError("宽高超出 JPEG 限制")

    out = bytearray()
    out += b"\xff\xd8"  # SOI
    out += app1

    # DQT：表 0，8bit 精度，全 16（对零系数无影响）
    dqt = bytes([0x00]) + bytes([16] * 64)
    out += b"\xff\xdb" + struct.pack(">H", len(dqt) + 2) + dqt

    # SOF0：1 分量，无子采样
    sof = (
        bytes([8])
        + struct.pack(">HH", height, width)
        + bytes([1])
        + bytes([1, 0x11, 0x00])
    )
    out += b"\xff\xc0" + struct.pack(">H", len(sof) + 2) + sof

    # DHT：DC 表 0（1 个长度-1 码：符号 0）
    dc_bits = bytes([1] + [0] * 15)
    dc_vals = bytes([0x00])
    dht_dc = bytes([0x00]) + dc_bits + dc_vals
    out += b"\xff\xc4" + struct.pack(">H", len(dht_dc) + 2) + dht_dc

    # DHT：AC 表 0（1 个长度-1 码：符号 0x00 = EOB）
    ac_bits = bytes([1] + [0] * 15)
    ac_vals = bytes([0x00])
    dht_ac = bytes([0x10]) + ac_bits + ac_vals
    out += b"\xff\xc4" + struct.pack(">H", len(dht_ac) + 2) + dht_ac

    # SOS：1 分量，(DC 表 0, AC 表 0)，Spectral 0-63，Ah/Al=0
    sos = bytes([1]) + bytes([1, 0x00]) + bytes([0, 63, 0])
    out += b"\xff\xda" + struct.pack(">H", len(sos) + 2) + sos

    # 熵编码数据：每块 '0'（DC 类别 0）+ '0'（EOB）
    blocks = math.ceil(width / 8) * math.ceil(height / 8)
    total_bits = blocks * 2
    nbytes = (total_bits + 7) // 8
    # 全 0 位，末字节不足处补 1
    entropy = bytearray(nbytes)
    pad = nbytes * 8 - total_bits
    if pad:
        entropy[nbytes - 1] = (1 << pad) - 1  # 低位填 1

    # 字节填充：0xFF 后插入 0x00
    stuffed = bytearray()
    for b in entropy:
        stuffed.append(b)
        if b == 0xFF:
            stuffed.append(0x00)
    out += stuffed

    out += b"\xff\xd9"  # EOI
    return bytes(out)


def make_photo_bytes(
    dt: datetime,
    width: int,
    height: int,
    make: str = "UGREEN",
    model: str = "SYNTH-1",
    orientation: int = 1,
) -> bytes:
    dt_text = dt.strftime("%Y:%m:%d %H:%M:%S")
    return build_jpeg(width, height, build_app1(make, model, dt_text, orientation))


# ---------------------------------------------------------------- 样片规划


def plan_library(count: int = 60, months: int = 12, seed: int = 20261205) -> list[dict]:
    """规划样片：跨月份的事件簇 + 真实连拍序列 + 若干噪声样本。

    每个事件生成一串**连拍**（间隔 1-3 秒），用来真实演练去重阶段；
    再混入若干间隔较远的单张，保证去重不会把整个事件吞掉。
    """
    rng = random.Random(seed)
    now = datetime(2026, 12, 1, 12, 0, 0)
    items: list[dict] = []

    # 每个事件约 4-5 张（连拍 + 单张），据此反推事件数
    total_events = max(1, round(count / 4.5))

    idx = 0
    for e in range(total_events):
        months_back = e * months // total_events
        year = now.year if now.month - months_back > 0 else now.year - 1
        month = (now.month - months_back - 1) % 12 + 1
        day = min(3 + (e % 8) * 3 + rng.randint(0, 2), 28)
        base_hour = 8 + (e % 5) * 3 + rng.randint(0, 2)

        # 事件内两段：一段连拍 + 一段稍后的单张
        for seg in range(2):
            hour = min(base_hour + seg * 2, 23)
            minute = rng.randint(0, 40)
            burst_len = rng.choice([2, 3, 4]) if seg == 0 else 1
            for k in range(burst_len):
                # 连拍：秒级间隔
                second = min(k * rng.choice([1, 2, 3]), 59)
                dt = datetime(year, month, day, hour, minute, second)
                w = rng.choice([1600, 2100, 2400, 3000])
                h = int(w * rng.choice([0.75, 0.5625, 0.667]))
                items.append(
                    {
                        "kind": "photo",
                        "name": f"IMG_{idx:04d}.jpg",
                        "dt": dt,
                        "width": w,
                        "height": h,
                        "model": rng.choice(["SYNTH-1", "SYNTH-2"]),
                        "burst": burst_len,
                    }
                )
                idx += 1

    # 噪声样本：截图 / 票据 / 极小文件（应被 screen 阶段淘汰）
    items.append({"kind": "screenshot", "name": "Screenshot_2026-05-11.png", "dt": datetime(2026, 5, 11, 8, 30)})
    items.append({"kind": "screenshot", "name": "微信图片_20260612.jpg", "dt": datetime(2026, 6, 12, 20, 5)})
    items.append({"kind": "screenshot", "name": "截屏2026-07-02.png", "dt": datetime(2026, 7, 2, 9, 0)})
    items.append({"kind": "receipt", "name": "receipt_20260620.jpg", "dt": datetime(2026, 6, 20, 18, 40)})
    items.append({"kind": "tiny", "name": "IMG_9999.jpg", "dt": datetime(2026, 8, 1, 10, 0)})

    return items


def write_library(out_dir: Path, count: int = 60, seed: int = 20261205, clean: bool = True) -> dict:
    out_dir = Path(out_dir)
    if clean and out_dir.exists():
        for p in sorted(out_dir.rglob("*"), reverse=True):
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                p.rmdir()
    out_dir.mkdir(parents=True, exist_ok=True)

    items = plan_library(count=count, seed=seed)
    written = 0
    duplicate_pairs = 0
    first_payload: bytes | None = None

    for i, item in enumerate(items):
        kind = item["kind"]
        # 按月份分目录，模拟真实相册结构
        if kind == "photo":
            sub = out_dir / f"{item['dt']:%Y}" / f"{item['dt']:%Y-%m}"
        else:
            sub = out_dir / "_misc"
        sub.mkdir(parents=True, exist_ok=True)
        path = sub / item["name"]

        if kind == "photo":
            data = make_photo_bytes(
                item["dt"], item["width"], item["height"], model=item["model"]
            )
        elif kind == "screenshot":
            data = make_photo_bytes(item["dt"], 1080, 2400, make="Apple", model="iPhone")
        elif kind == "receipt":
            data = make_photo_bytes(item["dt"], 900, 1600, make="Scanner", model="Flatbed")
        else:  # tiny
            data = b"\xff\xd8\xff\xd9"

        path.write_bytes(data)
        written += 1

        # 制造两对完全重复的文件（同内容不同路径），用于验证精确去重
        if kind == "photo" and first_payload is None:
            first_payload = data
        elif kind == "photo" and duplicate_pairs < 2 and data != first_payload:
            dup = sub / f"dup_{item['name']}"
            dup.write_bytes(data)
            written += 1
            duplicate_pairs += 1

    return {
        "out": str(out_dir),
        "written": written,
        "planned": len(items),
        "duplicates": duplicate_pairs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成带真实 EXIF 的合成样片库")
    parser.add_argument("--out", default="var/library", help="输出目录")
    parser.add_argument("--count", type=int, default=60, help="照片数量")
    parser.add_argument("--seed", type=int, default=20261205, help="随机种子（保证可复现）")
    parser.add_argument("--keep", action="store_true", help="保留已有文件")
    args = parser.parse_args(argv)

    result = write_library(Path(args.out), count=args.count, seed=args.seed, clean=not args.keep)
    print(
        f"生成完成：{result['written']} 个文件（计划 {result['planned']}，"
        f"含 {result['duplicates']} 个重复副本）→ {result['out']}"
    )

    # 立即自检：确认 EXIF 能被解析出来
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from curator.tools.photos import PHOTO_EXTS, describe_file  # noqa: E402

    sample = None
    for p in sorted(Path(args.out).rglob("*")):
        if p.is_file() and p.suffix.lower() in PHOTO_EXTS and p.stat().st_size > 1024:
            sample = p
            break
    if sample is not None:
        info = describe_file(sample)
        print(
            f"EXIF 自检：{info['name']} → taken_at={info['taken_at']} "
            f"source={info['taken_source']} camera={info.get('camera', '-')} "
            f"size={info['size']}"
        )
        if info["taken_source"] != "exif":
            print("警告：EXIF 未被解析，拍摄时间回退到了 mtime", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
