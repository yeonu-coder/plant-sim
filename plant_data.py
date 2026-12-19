"""js/data/plants.js(브라우저용 식물 20종 데이터)를 파이썬에서도 읽어요.

데이터를 두 군데에 따로 적으면 서로 어긋날 수 있어서, plants.js 한 파일만 정답으로 써요.
plants.js는 JSON과 거의 같아서, 주석·키 따옴표·마지막 쉼표만 고치면 JSON으로 읽을 수 있어요.
"""

import functools
import json
import re
from pathlib import Path

PLANTS_JS = Path(__file__).resolve().parent / "js" / "data" / "plants.js"


@functools.lru_cache(maxsize=1)
def load_plants():
    """{식물 id: 식물 정보} 딕셔너리를 돌려줘요."""
    src = PLANTS_JS.read_text(encoding="utf-8")
    body = src[src.index("["): src.rindex("]") + 1]
    body = re.sub(r"^\s*//.*$", "", body, flags=re.M)                     # 한 줄 주석 지우기
    body = re.sub(r'([{,]\s*)([A-Za-z_]\w*)\s*:', r'\1"\2":', body)       # 키에 따옴표
    body = re.sub(r",(\s*[}\]])", r"\1", body)                            # 마지막 쉼표 지우기
    return {p["id"]: p for p in json.loads(body)}
