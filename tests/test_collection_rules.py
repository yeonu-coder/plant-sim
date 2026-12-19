"""내 식물 ↔ 도감 규칙 (2026-12-20 사용자 요청)

- 내 식물로 등록하면 그 식물도 도감에 들어간다 (이미 있으면 중복 없이, 배지 기준 5종·10종 그대로)
- 내 식물에서 지워도 도감에서는 지우지 않는다 (한 번 키워 본 기록)
- 이 규칙이 생기기 전에 등록한 내 식물도 도감에 들어간다

주의: 이 컴퓨터에는 JS를 실행할 도구(Node·브라우저)가 없어서, storage.js·home.js 코드 안에
해당 처리가 들어 있는지를 글자로 확인해요. 실제 동작은 브라우저에서 사람이 확인해요.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORAGE = (ROOT / "js" / "storage.js").read_text(encoding="utf-8")
HOME = (ROOT / "js" / "home.js").read_text(encoding="utf-8")


def function_body(src, name):
    """function 이름(...) { ... } 의 몸통을 중괄호 짝을 맞춰 잘라 와요."""
    start = re.search(r"function %s\s*\(" % name, src)
    assert start, name + " 함수가 없어요"
    i = src.index("{", start.end())
    depth = 0
    for j in range(i, len(src)):
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        if depth == 0:
            return src[i:j + 1]
    raise AssertionError(name + " 함수가 끝나지 않아요")


class CollectionRulesTest(unittest.TestCase):
    def test_register_adds_to_collection(self):
        body = function_body(STORAGE, "addMyPlant")
        self.assertIn("addToCollection(plantId)", body)

    def test_add_to_collection_has_no_duplicates_and_same_badges(self):
        body = function_body(STORAGE, "addToCollection")
        self.assertIn("collection.includes(plantId)", body)  # 이미 있으면 다시 넣지 않음
        self.assertRegex(STORAGE, r"goal: 5,")
        self.assertRegex(STORAGE, r"goal: 10,")

    def test_remove_my_plant_keeps_collection(self):
        body = function_body(STORAGE, "removeMyPlant")
        self.assertNotIn("collection", body)
        self.assertNotIn("resetCollection", body)

    def test_old_my_plants_are_synced_on_start(self):
        body = function_body(STORAGE, "syncCollectionWithMyPlants")
        self.assertIn("getMyPlants()", body)
        self.assertIn("addToCollection", body)
        self.assertIn("syncCollectionWithMyPlants();", HOME)


if __name__ == "__main__":
    unittest.main()
