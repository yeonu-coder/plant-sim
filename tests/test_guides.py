"""2단계: 돌봄 문서와 문서 검색 테스트 (R25, R28, A3). 인터넷과 AI는 쓰지 않아요."""

import re
import tempfile
import unittest
from pathlib import Path

import guides

GUIDES = guides.load_guides()

# A3: 미리 정한 질문 5개 → 정답 문서
A3_QUESTIONS = [
    ("몬스테라 잎이 노래졌어요", "yellow-leaves"),
    ("줄기 아래가 물컹하고 흙이 계속 축축해요", "mushy-stem-root"),
    ("물을 줬는데도 잎이 축 처져요", "wilting"),
    ("분갈이하고 나서 힘이 없어요", "repotting-stress"),
    ("흙에서 날파리가 날아다녀요", "pests"),
]
OFF_TOPIC = [
    "저녁 메뉴 추천",
    "오늘 저녁 메뉴 추천해 줘.",
    "신나는 노래 추천해 줘",
    "노란 꽃 피는 식물 추천해줘",
    "주말이 벌써 끝이 났네",
    "갈색 식탁이 좋을까",
    "어깨가 축 처져요",
    "내일 날씨 알려줘",
]


class GuideFilesTest(unittest.TestCase):
    """R28: 증상 8개, 정해진 항목, 문장마다 출처"""

    def test_eight_guides(self):
        self.assertEqual(len(GUIDES), 8)
        self.assertEqual(len({g["id"] for g in GUIDES}), 8)

    def test_status_and_basis(self):
        for g in GUIDES:
            self.assertIn(g["status"], ("확인 전", "주요 문장 대조 완료 (AI·사용자)"), g["id"])
            self.assertIn(g["basis"], ("공식 자료", "AI 초안"), g["id"])

    def test_sections(self):
        for g in GUIDES:
            self.assertEqual(list(g["sections"]), list(guides.SECTIONS), g["id"])
            for name, lines in g["sections"].items():
                self.assertTrue(lines, "%s: %s 비어 있음" % (g["id"], name))

    def test_sources_have_org_and_link(self):
        for g in GUIDES:
            self.assertTrue(g["sources"], g["id"])
            for s in g["sources"].values():
                self.assertTrue(s["org"], g["id"])
                self.assertRegex(s["url"], r"^https?://\S+$")

    def test_every_sentence_has_existing_source(self):
        for g in GUIDES:
            used = set()
            for lines in g["sections"].values():
                for line in lines:
                    marks = re.findall(r"\[(\d+)\]", line)
                    self.assertTrue(marks, "%s: 출처 번호 없음: %s" % (g["id"], line))
                    used.update(marks)
            self.assertEqual(used, set(g["sources"]), g["id"])  # 안 쓰는 출처도 없어야 함

    def test_keywords_are_in_synonym_list(self):
        for g in GUIDES:
            self.assertTrue(g["main"], g["id"])
            for k in g["main"] + g["related"]:
                self.assertIn(k, guides.SYNONYMS, g["id"])

    def test_check_sheet_covers_all_links(self):
        sheet = (guides.ROOT / "docs" / "care-guides-check.md").read_text(encoding="utf-8")
        for g in GUIDES:
            self.assertIn(g["id"] + ".md", sheet)
            for s in g["sources"].values():
                self.assertIn(s["url"], sheet)


class SearchTest(unittest.TestCase):
    """A3"""

    def ids(self, query):
        return [r["id"] for r in guides.search(query)["results"]]

    def test_five_questions_in_top3(self):
        for question, answer in A3_QUESTIONS:
            r = guides.search(question)
            self.assertFalse(r["weak"], question)
            self.assertLessEqual(len(r["results"]), 3)
            self.assertIn(answer, [x["id"] for x in r["results"]], question)

    def test_off_topic_is_weak(self):
        for question in OFF_TOPIC:
            r = guides.search(question)
            self.assertTrue(r["weak"], "%s → %s" % (question, r["results"]))
            self.assertEqual(r["message"], "근거 약함")
            self.assertEqual(r["results"], [])

    def test_other_guides_first(self):
        for question, answer in [
            ("잎 끝이 갈색으로 말라요", "brown-tips"),
            ("물을 자주 줬는데 잎 끝이 갈색이에요", "brown-tips"),
            ("줄기만 길게 자라고 휘청거려요", "leggy"),
            ("잎에 하얀 반점이 생겼어요", "leaf-spots"),
            ("줄기 아래가 물러요", "mushy-stem-root"),
            ("분갈이 후 잎이 처졌어요", "repotting-stress"),
        ]:
            self.assertEqual(self.ids(question)[:1], [answer], question)

    def test_brown_tips_tells_too_little_from_too_much_water(self):
        g = guides.search("물을 자주 줬는데 잎 끝이 갈색이에요")["results"][0]["sections"]
        self.assertIn("물이 너무 많아도", " ".join(g["흔한 원인"]))
        check = " ".join(g["먼저 확인할 것"])
        self.assertIn("물 기록", check)
        self.assertIn("촉촉하고 부드러", check)

    def test_intro_is_returned(self):
        r = guides.search("줄기만 길게 자라요")["results"][0]
        self.assertEqual(r["intro"], "허브·다육식물 자료를 바탕으로 한 안내예요.")

    def test_synonyms_give_same_result(self):
        for a, b in [("잎이 시들어요", "잎이 처져요"), ("잎이 노래졌어요", "잎이 누렇게 변했어요"),
                     ("줄기가 물러요", "줄기가 물컹거려요"), ("잎이처져요", "잎이 처져요")]:
            self.assertEqual(self.ids(a), self.ids(b), (a, b))
            self.assertTrue(self.ids(a))

    def test_score_order_and_threshold(self):
        r = guides.search("분갈이 후 잎이 처졌어요")
        scores = [x["score"] for x in r["results"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertTrue(all(s >= guides.MIN_SCORE for s in scores))
        self.assertTrue(all(x["sources"] for x in r["results"]))

    def test_vague_or_empty_is_weak(self):
        for q in ["잎이 이상해요", "", "   ", None]:
            self.assertTrue(guides.search(q)["weak"], q)

    def test_ai_draft_only_is_weak(self):
        # R25: 찾은 근거가 "AI 초안"뿐이면 근거 약함
        src = next(g for g in GUIDES if g["id"] == "wilting")
        text = src["path"].read_text(encoding="utf-8").replace("basis: 공식 자료", "basis: AI 초안")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "wilting.md").write_text(text, encoding="utf-8")
            self.assertTrue(guides.search("잎이 시들어요", guides.load_guides(d))["weak"])


if __name__ == "__main__":
    unittest.main()
