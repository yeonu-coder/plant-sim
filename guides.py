"""돌봄 문서 검색: docs/care-guides/*.md 에서 증상에 맞는 문서를 찾아요.

AI를 부르지 않는 키워드 검색이에요. 그래서 빠르고, 무료 사용량을 쓰지 않고, 결과가 늘 같아요.

점수 (문서마다 계산)
    질문에 나온 증상이 문서의 핵심 증상(main)이면      +3
    질문에 나온 증상이 문서의 관련 내용(related)이면   +1
    위에서 하나라도 맞고, 질문에 잎·줄기·흙 같은 말이 있으면 +1
    "갈색", "처져요"처럼 식물이 아닌 것에도 쓰는 말은 잎·줄기·흙 같은 말이 없으면 절반만
점수가 MIN_SCORE보다 낮은 문서는 버리고, 남는 문서가 없으면 "근거 약함"이에요.
"AI 초안" 문서만 남아도 "근거 약함"이에요(R25).

직접 해 보기: python3 guides.py "잎이 노래졌어요"
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GUIDE_DIR = ROOT / "docs" / "care-guides"
SECTIONS = ("증상", "흔한 원인", "먼저 확인할 것", "해결 방법", "하면 안 되는 것")

MAIN_SCORE = 3
RELATED_SCORE = 1
PLANT_WORD_SCORE = 1
MIN_SCORE = 3       # 이 점수보다 낮으면 근거로 쓰지 않아요
TOP = 3

# 동의어 목록: 증상 이름 → 사람들이 쓰는 표현.
# 띄어쓰기를 모두 없앤 질문에서 찾으므로, 표현도 띄어쓰기 없이 적어요. 말끝이 바뀌어도 찾게 앞부분만 적어요.
SYNONYMS = {
    "노래짐": ["노래졌", "노래지", "노래져", "노랗", "노란잎", "노란색으로", "누래", "누렇", "누런잎", "누레", "누르스름", "황화"],
    "잎끝": ["잎끝", "끝이", "끝만", "끝부분", "끝부터", "가장자리", "테두리"],
    "갈색": ["갈색", "갈변", "누렇게타", "까맣게타", "타들어"],
    "마름": ["말라", "말랐", "마르", "마른", "바싹", "바삭"],
    "무름": ["물러요", "물러서", "물러졌", "물러지", "물러져", "물렀", "무르", "무른", "물컹", "물렁", "흐물", "흐늘", "썩"],
    "과습": ["과습", "물을너무많이", "물을너무자주", "물을많이", "물을자주", "흙이축축", "계속축축", "항상축축", "흙이안말", "흙이젖"],
    "물고임": ["물이고", "고인물", "물받이", "배수"],
    "물부족": ["물부족", "물이부족", "물을못", "물을안", "물주는걸잊", "흙이말", "흙이바싹"],
    "건조한공기": ["건조", "습도", "난방", "히터", "에어컨"],
    "시듦": ["시들", "시듦", "시든", "시드", "힘이없", "힘없", "생기가없", "생기없", "기운이없", "풀이죽", "축늘어"],
    "처짐": ["처져", "처졌", "처지", "처진", "쳐져", "쳐졌", "쳐지", "쳐진", "늘어졌", "늘어져", "늘어지", "고개를숙"],
    "분갈이": ["분갈이", "화분을옮", "화분을바꾸", "화분을바꿨", "옮겨심", "화분갈"],
    "웃자람": ["웃자", "길게자라", "길게만자라", "길게자랐", "키만커", "키만자라", "줄기만길", "줄기만자라", "휘청", "콩나물처럼"],
    "햇빛부족": ["빛이부족", "햇빛부족", "빛부족", "햇빛이안", "빛이안", "햇빛이거의", "어두운", "어두워", "그늘"],
    "햇빛과다": ["직사광", "햇빛이강", "햇볕이강", "강한빛", "강한햇", "땡볕", "햇빛에탔", "햇볕에탔", "화상"],
    "추위": ["추운", "추워", "추위", "찬바람", "찬공기", "냉해", "얼었"],
    "반점": ["반점", "얼룩", "점이생", "점들이", "점같은", "하얀점", "검은점", "흰가루", "하얀가루", "하얗게"],
    "벌레": ["벌레", "해충", "진딧물", "응애", "깍지", "뿌리파리", "날파리", "초파리", "총채", "거미줄", "하얀솜", "솜같은", "솜뭉치"],
}

# 식물이 아닌 것에도 흔히 쓰는 말
AMBIGUOUS = {"노래짐", "잎끝", "갈색", "마름", "무름", "시듦", "처짐", "웃자람", "반점"}

# 식물 이야기라는 것을 알려 주는 말. "잎", "흙"처럼 한 글자여도 뜻이 분명한 것만 넣어요.
PLANT_WORDS = ["잎", "이파리", "줄기", "뿌리", "새순", "화분", "흙", "식물", "화초"]


# ----- 문서 읽기 -----

def _split(value):
    return [v.strip() for v in value.split(",") if v.strip()]


def parse_guide(path):
    """문서 한 개를 읽어 딕셔너리로 만들어요."""
    text = path.read_text(encoding="utf-8")
    _, head, body = text.split("---\n", 2)
    meta = dict((part.strip() for part in line.split(":", 1)) for line in head.splitlines() if ":" in line)

    top = re.split(r"^## ", body, flags=re.M)[0]
    intro = " ".join(line.strip() for line in top.splitlines() if line.strip() and not line.startswith("#"))

    blocks = {}
    for block in re.split(r"^## ", body, flags=re.M)[1:]:
        name, _, content = block.partition("\n")
        blocks[name.strip()] = [line.strip() for line in content.splitlines() if line.strip()]

    sources = {}
    for line in blocks.pop("출처", []):
        number, rest = line.split(". ", 1)
        org, title, url = (part.strip() for part in rest.split(" | "))
        sources[number] = {"org": org, "title": title, "url": url}

    return {
        "id": meta["id"],
        "title": meta["title"],
        "status": meta["status"],     # 확인 전 / 주요 문장 대조 완료 (AI·사용자)
        "basis": meta["basis"],       # 공식 자료 / AI 초안
        "intro": intro,               # 제목 아래 안내 문구 (없으면 "")
        "main": _split(meta["main"]),
        "related": _split(meta["related"]),
        "sections": {name: [line[2:] for line in lines if line.startswith("- ")] for name, lines in blocks.items()},
        "sources": sources,
        "path": path,
    }


def load_guides(folder=GUIDE_DIR):
    return [parse_guide(p) for p in sorted(Path(folder).glob("*.md"))]


# ----- 검색 -----

def find_symptoms(query):
    """질문에 나온 증상 이름들과, 식물 부위 같은 말이 있는지를 돌려줘요."""
    text = re.sub(r"\s+", "", query) if isinstance(query, str) else ""
    found = [name for name, words in SYNONYMS.items() if any(w in text for w in words)]
    return found, any(w in text for w in PLANT_WORDS)


def score_guide(guide, symptoms, has_plant_word):
    score = 0
    for name in symptoms:
        point = MAIN_SCORE if name in guide["main"] else RELATED_SCORE if name in guide["related"] else 0
        if name in AMBIGUOUS and not has_plant_word:
            point /= 2
        score += point
    if score and has_plant_word:
        score += PLANT_WORD_SCORE
    return score


def search(query, guides=None):
    """질문에 맞는 문서를 점수 높은 순서로 최대 3개. 근거가 약하면 weak=True, results=[]."""
    guides = load_guides() if guides is None else guides
    symptoms, has_plant_word = find_symptoms(query)
    scored = [(score_guide(g, symptoms, has_plant_word), g) for g in guides]
    best = max((score for score, _ in scored), default=0)
    # 점수가 같으면 문서 이름순: 같은 질문이면 늘 같은 결과
    hits = sorted((x for x in scored if x[0] >= MIN_SCORE), key=lambda x: (-x[0], x[1]["id"]))[:TOP]
    weak = not any(g["basis"] == "공식 자료" for _, g in hits)
    return {
        "weak": weak,
        "message": "근거 약함" if weak else "근거 있음",
        "bestScore": best,
        "minScore": MIN_SCORE,
        "symptoms": symptoms,
        "results": [] if weak else [{
            "id": g["id"],
            "title": g["title"],
            "score": score,
            "status": g["status"],
            "basis": g["basis"],
            "intro": g["intro"],
            "sections": g["sections"],
            "sources": g["sources"],
        } for score, g in hits],
    }


if __name__ == "__main__":
    result = search(" ".join(sys.argv[1:]))
    print("%s (가장 높은 점수 %g, 기준 %g)" % (result["message"], result["bestScore"], result["minScore"]))
    for r in result["results"]:
        print("- %g점 %s (docs/care-guides/%s.md)" % (r["score"], r["title"], r["id"]))
