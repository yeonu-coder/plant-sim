"""OpenRouter로 AI 모델을 불러요. (수업 5주차 model_api.py와 같은 방식, 표준 라이브러리만 사용)

- API 키는 .env의 OPENROUTER_API_KEY에서만 읽어요. 화면·오류 문구·기록에 키를 넣지 않아요.
- 모델 이름은 비밀이 아니라서 아래에 기본값을 둬요. .env에 OPENROUTER_MODEL이 있으면 그것을 써요.
- 돈이 나가지 않게, 이름이 ":free"로 끝나는 무료 모델만 써요. 아니면 기본 모델로 바꿔요.
  (openrouter/free도 무료지만, 부를 때마다 모델이 바뀌어 결과를 비교할 수 없어서 쓰지 않아요)
"""

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

# 도구 호출(tools)을 지원하는 무료 모델. 2026-12-21에 실제로 도구를 부르는 것을 확인했어요(답까지 약 2초).
# 12-21에 전에 쓰던 nemotron-3.5-super-vl은 최근 30분 정상 응답이 60%뿐이고 답이 1분 넘게 걸려서 바꿨어요.
DEFAULT_MODEL = "nvidia/nemotron-3.5-lightning:free"
# 첫 모델이 고장·혼잡이면 OpenRouter가 이 순서대로 다른 무료 모델로 바로 넘어가요. 모두 도구 호출을 지원해요.
FALLBACK_MODELS = ["nvidia/nemotron-3.5-super-vl:free", "google/gemma-4-31b-it:free"]

ENV_FILE = Path(__file__).resolve().parent / ".env"
TIMEOUT = 25    # 한 번 부를 때 기다리는 시간(초). 보통 1~7초에 답이 와요
NETWORK_TRIES = 2   # 답이 안 올 때 최대 시도 횟수
TRIES = 3       # 사용량 오류(429)일 때 최대 시도 횟수
SERVER_TRIES = 2    # 모델 서버 오류(5xx)일 때 최대 시도 횟수 (1번 자동 재시도)
MAX_WAIT = 8    # 다시 시도하기 전에 기다리는 최대 시간(초)


class ModelRequestError(Exception):
    """AI 모델의 답을 받지 못했어요. reason: no_key / quota / network / bad_reply"""

    def __init__(self, reason, message=""):
        super().__init__(message or reason)
        self.reason = reason


def read_env(path):
    """.env 파일의 "이름=값" 줄을 읽어요. 파일이 없으면 빈 값."""
    values = {}
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        name, sep, value = line.partition("=")
        if sep and not name.lstrip().startswith("#"):
            values[name.strip()] = value.strip().strip("\"'")
    return values


def _setting(name, env_file):
    """컴퓨터 환경 변수가 있으면 .env보다 먼저 써요."""
    return (os.environ.get(name) or read_env(env_file).get(name) or "").strip()


def settings(env_file=ENV_FILE):
    """(API 키, 모델 이름). 모델은 늘 ":free"로 끝나는 무료 모델이에요."""
    model = _setting("OPENROUTER_MODEL", env_file)
    return _setting("OPENROUTER_API_KEY", env_file), model if model.endswith(":free") else DEFAULT_MODEL


def model_ignored(env_file=ENV_FILE):
    """.env에 적힌 모델이 ":free"로 끝나지 않아서 기본 모델로 바꿨는지"""
    model = _setting("OPENROUTER_MODEL", env_file)
    return bool(model) and not model.endswith(":free")


def request_model(messages, tools=None, tool_choice=None, tries=TRIES):
    """대화와 도구 설명을 모델에 보내고, 모델의 답(딕셔너리)을 돌려줘요.

    답에는 "content"(사용자에게 할 말) 또는 "tool_calls"(실행해 달라는 도구)가 들어 있어요.
    """
    key, model = settings()
    if not key:
        raise ModelRequestError("no_key", ".env에 OPENROUTER_API_KEY가 없어요")
    # reasoning: 모델이 혼자 생각하는 양을 줄여요. 줄이지 않으면 답이 1분 넘게 걸릴 때가 있었어요.
    models = [model] + [m for m in FALLBACK_MODELS if m != model]
    body = {"model": model, "models": models, "messages": messages, "reasoning": {"effort": "low"}}
    if tools:
        body["tools"] = tools
        if tool_choice:
            body["tool_choice"] = tool_choice
    payload = json.dumps(body, ensure_ascii=False).encode("utf-8")

    failures = server_failures = 0
    for attempt in range(tries):
        request = urllib.request.Request(ENDPOINT, data=payload, method="POST", headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + key})
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                data = json.loads(_read_all(response).decode("utf-8"))
            error = data.get("error")
            if not error:
                return data["choices"][0]["message"]
            status, detail, retry_after = _code(error), _detail(error), None
        except urllib.error.HTTPError as e:
            status, detail, retry_after = e.code, _error_body(e), e.headers.get("Retry-After") if e.headers else None
        except (urllib.error.URLError, OSError) as e:
            failures += 1
            if failures < min(NETWORK_TRIES, tries):
                continue
            raise ModelRequestError("network", "OpenRouter에 연결하지 못했어요 (%s)" % type(e).__name__) from None
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise ModelRequestError("bad_reply", "모델의 답을 읽을 수 없어요") from None

        detail = detail.replace(key, "***")
        if status == 402:
            raise ModelRequestError("quota", "HTTP 402: " + detail)
        if isinstance(status, int) and 500 <= status < 600:
            server_failures += 1
            if server_failures < min(SERVER_TRIES, tries):
                time.sleep(1)
                continue
        if status != 429:
            raise ModelRequestError("bad_reply", "HTTP %s: %s" % (status, detail))
        # 429 = 요청이 너무 많음. 하루 한도를 다 썼으면 다시 해도 소용없으니 바로 멈춰요.
        if "per-day" in detail or attempt == tries - 1:
            raise ModelRequestError("quota", "HTTP 429: " + detail)
        time.sleep(_wait(retry_after, 2 ** (attempt + 1)))


def _read_all(response):
    """답을 끝까지 읽어요. OpenRouter는 기다리는 동안 빈칸을 계속 보내서, 전체 시간을 따로 재야 해요."""
    deadline = time.monotonic() + TIMEOUT
    parts = []
    while True:
        part = response.read1(65536)
        if not part:
            return b"".join(parts)
        parts.append(part)
        if time.monotonic() > deadline:
            raise TimeoutError("답이 너무 늦어요")


def _wait(retry_after, default):
    try:
        return max(0, min(float(retry_after), MAX_WAIT))
    except (TypeError, ValueError):
        return default


def _code(error):
    return error.get("code") if isinstance(error, dict) else None


def _detail(error):
    if not isinstance(error, dict):
        return str(error)[:200]
    meta = error.get("metadata")
    raw = meta.get("raw") if isinstance(meta, dict) else None
    return ("%s %s" % (error.get("message") or "", raw or "")).strip()[:300]


def _error_body(e):
    try:
        return _detail(json.loads(e.read().decode("utf-8")).get("error"))
    except (ValueError, AttributeError, OSError):
        return ""
