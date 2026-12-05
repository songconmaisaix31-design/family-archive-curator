"""测试：EXIF 解析与照片扫描。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from curator.tools.photos import (  # noqa: E402
    describe_file,
    parse_jpeg_exif,
    read_image_size,
    scan_library,
)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from make_sample_library import make_photo_bytes  # noqa: E402


class TestExif(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _write(self, name: str, data: bytes) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_exif_datetime_original_parsed(self) -> None:
        taken = datetime(2026, 3, 14, 15, 9, 26)
        path = self._write("a.jpg", make_photo_bytes(taken, 1600, 1200, make="Nikon", model="Z6"))
        exif = parse_jpeg_exif(path)
        self.assertEqual(exif["taken_at"], taken.isoformat(sep=" "))
        self.assertEqual(exif["camera"], "Nikon Z6")

    def test_describe_file_uses_exif_not_mtime(self) -> None:
        taken = datetime(2020, 1, 2, 3, 4, 5)
        path = self._write("b.jpg", make_photo_bytes(taken, 800, 600))
        info = describe_file(path)
        self.assertEqual(info["taken_source"], "exif")
        self.assertTrue(info["taken_at"].startswith("2020-01-02"))

    def test_non_jpeg_falls_back_to_mtime(self) -> None:
        path = self._write("c.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 200)
        info = describe_file(path)
        self.assertEqual(info["taken_source"], "mtime")
        self.assertIn("taken_at", info)

    def test_corrupt_jpeg_does_not_raise(self) -> None:
        path = self._write("d.jpg", b"\xff\xd8\xff\xd9")
        info = describe_file(path)
        self.assertEqual(info["taken_source"], "mtime")

    def test_not_jpeg_raises_exif_error(self) -> None:
        path = self._write("e.jpg", b"not a jpeg at all")
        with self.assertRaises(Exception):
            parse_jpeg_exif(path)

    def test_read_image_size(self) -> None:
        path = self._write("f.jpg", make_photo_bytes(datetime(2026, 1, 1), 3000, 2001))
        self.assertEqual(read_image_size(path), (3000, 2001))

    def test_scan_library_sorted_and_filtered(self) -> None:
        self._write("x/1.jpg", make_photo_bytes(datetime(2026, 5, 1, 10, 0), 800, 600))
        self._write("x/2.jpg", make_photo_bytes(datetime(2026, 4, 1, 10, 0), 800, 600))
        self._write("x/note.txt", b"ignored")
        photos = scan_library(self.dir)
        self.assertEqual(len(photos), 2)
        self.assertTrue(photos[0]["taken_at"] < photos[1]["taken_at"])

    def test_scan_missing_dir_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            scan_library(self.dir / "nope")

    def test_sha256_identical_for_same_bytes(self) -> None:
        data = make_photo_bytes(datetime(2026, 1, 1), 400, 300)
        a = self._write("a1.jpg", data)
        b = self._write("a2.jpg", data)
        self.assertEqual(describe_file(a)["sha256"], describe_file(b)["sha256"])


if __name__ == "__main__":
    unittest.main()
