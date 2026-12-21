"""마이플랜테리어 서버. 실행: python3 server.py  →  http://localhost:8000

- 화면 파일(index.html, css/, js/, assets/)만 브라우저에 보내요.
  .env(API 키), data/(농사로 원본), .git, 파이썬 파일, 문서는 보내지 않아요(404).
- 돌봄 일정 계산 API
    POST /api/schedule   내 식물·기록 → 오늘 할 일, 식물별 다음 물 줄 날
    POST /api/calendar   내 식물·기록 → 캘린더 파일(.ics)
- 돌봄 상담 API (AI는 서버에서만 불러요. 키는 브라우저로 보내지 않아요)
    POST /api/consult    고른 식물·기록·대화 → 상담원의 답, 쓴 도구, 출처, 확인 일정
- 서버는 기록을 저장하지 않아요. 기록은 브라우저 localStorage에 있어요.
표준 라이브러리만 써서 따로 설치할 것이 없어요.
"""

import json
import mimetypes
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import agent
import care
from plant_data import load_plants

ROOT = Path(__file__).resolve().parent
PUBLIC_DIRS = {"css", "js", "assets"}   # 브라우저에 보내도 되는 폴더
PUBLIC_FILES = {"index.html"}           # 브라우저에 보내도 되는 파일
MAX_BODY = 1_000_000                    # 요청 크기 제한(1MB)
DEFAULT_PORT = 8000

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("image/svg+xml", ".svg")


def public_file(url_path):
    """주소를 실제 파일 경로로. 공개 파일이 아니면 None."""
    path = unquote(urlsplit(url_path).path)
    if path == "/":
        path = "/index.html"
    parts = path.split("/")[1:]
    # 빈 칸·점으로 시작하는 이름(.., .env, .git)은 모두 거절
    if not parts or any(p == "" or p.startswith(".") or "\\" in p for p in parts):
        return None
    if not (parts[0] in PUBLIC_DIRS and len(parts) > 1) and not (len(parts) == 1 and parts[0] in PUBLIC_FILES):
        return None
    file = (ROOT / Path(*parts)).resolve()
    if ROOT not in file.parents or not file.is_file():
        return None
    return file


class Handler(BaseHTTPRequestHandler):
    server_version = "MyPlanterior"
    quiet = False

    def log_message(self, fmt, *args):
        if not self.quiet:
            super().log_message(fmt, *args)

    def send_body(self, status, body, content_type, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, status, obj):
        self.send_body(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

    def not_found(self):
        self.send_body(404, "찾을 수 없어요".encode("utf-8"), "text/plain; charset=utf-8")

    # ----- 화면 파일 -----
    def do_GET(self):
        file = public_file(self.path)
        if not file:
            return self.not_found()
        ctype = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("image/svg+xml", "application/json"):
            ctype += "; charset=utf-8"
        self.send_body(200, file.read_bytes(), ctype)

    do_HEAD = do_GET

    # ----- API -----
    def read_json(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length <= 0 or length > MAX_BODY:
            return None
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    def do_POST(self):
        route = urlsplit(self.path).path
        if route not in ("/api/schedule", "/api/calendar", "/api/consult"):
            return self.not_found()
        data = self.read_json()
        if not isinstance(data, dict):
            return self.send_json(400, {"error": "보낸 내용을 읽을 수 없어요."})
        if route == "/api/consult":
            return self.consult(data)
        plants = load_plants()
        if route == "/api/schedule":
            self.send_json(200, {"today": care._today(data).isoformat(),
                                 "tasks": care.today_tasks(data, plants),
                                 "plants": care.plant_schedule(data, plants)})
        else:
            ics = care.build_ics(data, plants).encode("utf-8")
            self.send_body(200, ics, "text/calendar; charset=utf-8",
                           {"Content-Disposition": 'attachment; filename="myplanterior-care.ics"'})


    def consult(self, data):
        # 다른 사이트가 사용자 몰래 부르지 못하게 JSON 요청만 받아요 (무료 사용량 보호)
        if self.headers.get_content_type() != "application/json":
            return self.send_json(400, {"error": "보낸 내용을 읽을 수 없어요."})
        started = time.monotonic()
        try:
            result = agent.consult(data)
        except agent.BadInput as error:
            return self.send_json(400, {"error": str(error)})
        except Exception as error:  # 무슨 일이 있어도 앱은 멈추지 않게
            print("상담 오류:", type(error).__name__, file=sys.stderr)
            result = agent.unavailable("error")
        # 시연·문제 찾기용 기록: 성공/실패 이유, AI 호출 수, 걸린 시간 (키나 대화 내용은 적지 않아요)
        print("상담: %s, AI %d번, %.1f초" % ("성공" if result["ok"] else "실패(" + result["reason"] + ")",
                                         result.get("requests", 0), time.monotonic() - started), file=sys.stderr, flush=True)
        self.send_json(200, result)


def make_server(port=DEFAULT_PORT, host="127.0.0.1", quiet=True):
    Handler.quiet = quiet
    return ThreadingHTTPServer((host, port), Handler)


def main():
    port = int(os.environ.get("PORT", DEFAULT_PORT))
    httpd = make_server(port=port, quiet=False)
    print("마이플랜테리어 서버가 켜졌어요 → http://localhost:%d  (끄려면 Ctrl+C)" % port)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n서버를 껐어요.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    sys.exit(main())
