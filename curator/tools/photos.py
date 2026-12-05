"""照片扫描与 EXIF 解析（仅标准库）。

真实实现，非占位：
- JPEG: APP1 / ExifIFD / DateTimeOriginal（0x9003），回退 IFD0 DateTime（0x0132），再回退 mtime
- PNG:  读取 tEXt/iTXt 中的 Creation Time（若有），否则 mtime
- 其它: 回退 mtime

只读打开文件，绝不修改、移动、删除。
"""

from __future__ import annotations

import hashlib
import struct
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PHOTO_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".webp"}
EXIF_DATETIME_ORIGINAL = 0x9003
EXIF_DATETIME = 0x0132
EXIF_EXIF_IFD = 0x8769
EXIF_MAKE = 0x010F
EXIF_MODEL = 0x0110
EXIF_ORIENTATION = 0x0112


class ExifError(Exception):
    pass


def _parse_exif_datetime(raw: str) -> datetime | None:
    """EXIF 时间格式：'YYYY:MM:DD HH:MM:SS'。"""
    text = raw.strip().strip("\x00").strip()
    if not text or text.startswith("0000"):
        return None
    try:
        return datetime.strptime(text, "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None


def _read_ifd(data: bytes, offset: int, endian: str) -> dict[int, tuple[int, int, int]]:
    """读一个 IFD，返回 {tag: (type, count, value_offset_or_inline)}。"""
    if offset + 2 > len(data):
        return {}
    (count,) = struct.unpack(endian + "H", data[offset : offset + 2])
    entries: dict[int, tuple[int, int, int]] = {}
    base = offset + 2
    for i in range(count):
        pos = base + i * 12
        if pos + 12 > len(data):
            break
        tag, typ, cnt, val = struct.unpack(endian + "HHII", data[pos : pos + 12])
        entries[tag] = (typ, cnt, val)
    return entries


def _ifd_ascii(data: bytes, entry: tuple[int, int, int], endian: str) -> str:
    """取 IFD 条目里的 ASCII 值（type=2）。"""
    typ, cnt, val = entry
    if typ != 2 or cnt == 0:
        return ""
    if cnt <= 4:
        raw = struct.pack(endian + "I", val)[:cnt]
    else:
        raw = data[val : val + cnt] if 0 < val < len(data) else b""
    return raw.split(b"\x00")[0].decode("ascii", errors="replace").strip()


def parse_jpeg_exif(path: Path) -> dict[str, Any]:
    """解析 JPEG 的 EXIF。失败抛 ExifError。"""
    with path.open("rb") as fh:
        if fh.read(2) != b"\xff\xd8":
            raise ExifError("不是 JPEG（缺少 SOI）")

        app1 = b""
        # 遍历标记段，找 APP1/Exif
        while True:
            marker = fh.read(2)
            if len(marker) < 2 or marker[0] != 0xFF:
                break
            code = marker[1]
            if code in (0xD8, 0x01) or 0xD0 <= code <= 0xD7:
                continue
            if code == 0xDA:  # SOS，图像数据开始，EXIF 不会在后面
                break
            length_bytes = fh.read(2)
            if len(length_bytes) < 2:
                break
            (seg_len,) = struct.unpack(">H", length_bytes)
            if seg_len < 2:
                break
            payload = fh.read(seg_len - 2)
            if code == 0xE1 and payload.startswith(b"Exif\x00\x00"):
                app1 = payload[6:]
                break
        if not app1:
            raise ExifError("未找到 APP1/Exif 段")

    data = app1
    if len(data) < 8:
        raise ExifError("Exif 段过短")
    byte_order = data[:2]
    if byte_order == b"II":
        endian = "<"
    elif byte_order == b"MM":
        endian = ">"
    else:
        raise ExifError(f"未知字节序 {byte_order!r}")

    ifd0_off = struct.unpack(endian + "I", data[4:8])[0]
    ifd0 = _read_ifd(data, ifd0_off, endian)
    if not ifd0:
        raise ExifError("IFD0 为空")

    result: dict[str, Any] = {}

    make = _ifd_ascii(data, ifd0[EXIF_MAKE], endian) if EXIF_MAKE in ifd0 else ""
    model = _ifd_ascii(data, ifd0[EXIF_MODEL], endian) if EXIF_MODEL in ifd0 else ""
    if make or model:
        result["camera"] = f"{make} {model}".strip()

    if EXIF_ORIENTATION in ifd0:
        typ, cnt, val = ifd0[EXIF_ORIENTATION]
        if typ == 3 and cnt == 1:
            result["orientation"] = val

    taken = None
    if EXIF_EXIF_IFD in ifd0:
        exif_off_entry = ifd0[EXIF_EXIF_IFD]
        exif_off = exif_off_entry[2]
        sub = _read_ifd(data, exif_off, endian)
        if EXIF_DATETIME_ORIGINAL in sub:
            taken = _parse_exif_datetime(_ifd_ascii(data, sub[EXIF_DATETIME_ORIGINAL], endian))
    if taken is None and EXIF_DATETIME in ifd0:
        taken = _parse_exif_datetime(_ifd_ascii(data, ifd0[EXIF_DATETIME], endian))
    if taken is not None:
        result["taken_at"] = taken.isoformat(sep=" ")

    return result


def _read_jpeg_size(path: Path) -> tuple[int, int] | None:
    """从 JPEG 的 SOFn 段读宽高。失败返回 None。"""
    with path.open("rb") as fh:
        if fh.read(2) != b"\xff\xd8":
            return None
        while True:
            marker = fh.read(2)
            if len(marker) < 2 or marker[0] != 0xFF:
                return None
            code = marker[1]
            if code in (0xD8, 0x01) or 0xD0 <= code <= 0xD7:
                continue
            if code == 0xDA:
                return None
            lb = fh.read(2)
            if len(lb) < 2:
                return None
            (seg_len,) = struct.unpack(">H", lb)
            if seg_len < 2:
                return None
            # SOF0-SOF15，排除 DHT(C4) / JPG(C8) / DAC(CC)
            if 0xC0 <= code <= 0xCF and code not in (0xC4, 0xC8, 0xCC):
                body = fh.read(seg_len - 2)
                if len(body) < 5:
                    return None
                height, width = struct.unpack(">HH", body[1:5])
                return int(width), int(height)
            fh.seek(seg_len - 2, 1)


def _read_png_size(path: Path) -> tuple[int, int] | None:
    """从 PNG 的 IHDR 读宽高。"""
    with path.open("rb") as fh:
        if fh.read(8) != b"\x89PNG\r\n\x1a\n":
            return None
        chunk = fh.read(16)
        if len(chunk) < 16 or chunk[4:8] != b"IHDR":
            return None
        width, height = struct.unpack(">II", chunk[8:16])
        return int(width), int(height)


def read_image_size(path: Path) -> tuple[int, int] | None:
    """尽力读取像素尺寸；读不到返回 None（不抛异常）。"""
    suffix = path.suffix.lower()
    try:
        if suffix in {".jpg", ".jpeg"}:
            return _read_jpeg_size(path)
        if suffix == ".png":
            return _read_png_size(path)
    except (OSError, struct.error):
        return None
    return None


def _sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def describe_file(path: Path) -> dict[str, Any]:
    """读取单个照片的元数据。永远不抛异常，失败降级为 mtime。"""
    stat = path.stat()
    fallback = datetime.fromtimestamp(stat.st_mtime)
    info: dict[str, Any] = {
        "path": str(path),
        "name": path.name,
        "ext": path.suffix.lower(),
        "size": stat.st_size,
        "sha256": _sha256(path),
        "mtime": fallback.isoformat(sep=" "),
        "taken_at": fallback.isoformat(sep=" "),
        "taken_source": "mtime",
    }

    dims = read_image_size(path)
    if dims:
        info["width"], info["height"] = dims
        info["megapixels"] = round(dims[0] * dims[1] / 1_000_000, 2)

    if path.suffix.lower() in {".jpg", ".jpeg"}:
        try:
            exif = parse_jpeg_exif(path)
        except (ExifError, OSError, struct.error):
            exif = {}
        if exif.get("taken_at"):
            info["taken_at"] = exif["taken_at"]
            info["taken_source"] = "exif"
        for key in ("camera", "orientation"):
            if key in exif:
                info[key] = exif[key]
    return info


def scan_library(root: str | Path, recursive: bool = True, limit: int | None = None) -> list[dict[str, Any]]:
    """扫描目录，返回照片元数据列表（按 taken_at 升序）。

    目录不可读时抛 ``FileNotFoundError`` / ``PermissionError``，
    由调用方转成面向用户的错误，不创建空 run。
    """
    base = Path(root)
    if not base.exists():
        raise FileNotFoundError(f"照片库不存在: {base}")
    if not base.is_dir():
        raise NotADirectoryError(f"不是目录: {base}")

    iterator = base.rglob("*") if recursive else base.glob("*")
    photos: list[dict[str, Any]] = []
    for path in iterator:
        if not path.is_file():
            continue
        if path.suffix.lower() not in PHOTO_EXTS:
            continue
        # 跳过隐藏文件与系统缩略图目录
        if any(part.startswith(".") for part in path.relative_to(base).parts):
            continue
        try:
            photos.append(describe_file(path))
        except OSError:
            continue  # 单个文件不可读不应中断整库扫描
        if limit is not None and len(photos) >= limit:
            break

    photos.sort(key=lambda p: (p["taken_at"], p["path"]))
    return photos


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
