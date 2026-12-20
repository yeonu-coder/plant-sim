"""식물 사진 테스트: 사진 파일, 출처 데이터, 출처 문서가 서로 맞는지 확인해요."""

import json
import re
import unittest
from pathlib import Path

from plant_data import load_plants

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "assets" / "plants"
DOC = (ROOT / "docs" / "image-credits.md").read_text(encoding="utf-8")
SRC = (ROOT / "js" / "data" / "photo-credits.js").read_text(encoding="utf-8")
CREDITS = json.loads(SRC[SRC.index("{"): SRC.rindex("}") + 1])
WITH_PHOTO = {p["id"]: p for p in load_plants().values() if p["image"]}


class PhotoTest(unittest.TestCase):
    def test_file_credit_and_plant_match(self):
        self.assertEqual(set(WITH_PHOTO), set(CREDITS))
        self.assertEqual({f.name for f in FOLDER.glob("*.*") if f.name != ".gitkeep"}, {i + ".jpg" for i in WITH_PHOTO})
        for i, p in WITH_PHOTO.items():
            self.assertEqual(p["image"], "./assets/plants/%s.jpg" % i)

    def test_every_photo_has_large_version(self):
        # 크게 보기용 사진: assets/plants/large/ (가로 약 1000px)
        self.assertEqual({f.name for f in (FOLDER / "large").iterdir()}, {i + ".jpg" for i in WITH_PHOTO})

    def test_photos_are_small(self):
        small = [f.stat().st_size for f in FOLDER.glob("*.jpg")]
        large = [f.stat().st_size for f in (FOLDER / "large").glob("*.jpg")]
        self.assertLess(max(small), 120_000)
        self.assertLess(sum(small) + sum(large), 5_000_000)  # 작은 사진과 큰 사진을 모두 합쳐 5MB
        for f in FOLDER.rglob("*.jpg"):
            self.assertTrue(f.read_bytes().startswith(b"\xff\xd8\xff"), f.name)

    def test_only_free_licenses(self):
        for i, c in CREDITS.items():
            self.assertRegex(c["license"], r"^(CC0|CC BY [234]\.0|CC BY-SA [234]\.0)$", i)
            self.assertRegex(c["licenseUrl"], r"^https://creativecommons\.org/(licenses|publicdomain)/", i)
            self.assertRegex(c["url"], r"^https://commons\.wikimedia\.org/wiki/File:", i)
            self.assertTrue(c["author"].strip(), i)

    def test_document_lists_every_photo(self):
        for i, c in CREDITS.items():
            row = next(line for line in DOC.splitlines() if "`%s.jpg`" % i in line)
            for value in (WITH_PHOTO[i]["name"], c["author"], c["license"], c["url"]):
                self.assertIn(value, row)

    def test_index_loads_photo_scripts(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertRegex(html, r"js/data/photo-credits\.js\?v=")
        self.assertRegex(html, r"js/photo-viewer\.js\?v=")

    def test_focus_points_are_valid(self):
        # photoFocus: 작은 카드에서 보여 줄 세로 위치(%)
        for i, p in WITH_PHOTO.items():
            self.assertRegex(p.get("photoFocus", "50% 50%"), r"^\d{1,3}% \d{1,3}%$", i)


if __name__ == "__main__":
    unittest.main()
