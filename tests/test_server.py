"""1단계: 서버 테스트 (R1, R5, A5 일부)

서버를 테스트용 빈 포트로 잠깐 켜고, 실제로 요청을 보내 봐요. 인터넷은 쓰지 않아요.
"""

import json
import threading
import unittest
import urllib.error
import urllib.request

import server
from tests.test_care import example


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.make_server(port=0)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path) as res:
                return res.status, res.headers, res.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def post(self, path, body):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as res:
                return res.status, res.headers, res.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def test_home_page(self):
        status, headers, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        text = body.decode("utf-8")
        self.assertIn('id="screen-home"', text)
        self.assertIn('id="screen-start"', text)  # 프로젝트 1 화면도 그대로
        self.assertIn('id="add-last-water"', text)  # 등록할 때 마지막으로 물 준 날(선택)

    def test_static_files(self):
        for path in ["/index.html", "/css/style.css", "/js/app.js", "/js/home.js",
                     "/js/data/plants.js", "/assets/myp-logo.svg", "/js/app.js?v=20261220-2"]:
            status, _, _ = self.get(path)
            self.assertEqual(status, 200, path)

    def test_private_files_are_hidden(self):
        for path in ["/.env", "/.env.example", "/.git/config", "/data/plants_nongsaro.csv", "/server.py",
                     "/care.py", "/PLAN.md", "/CLAUDE.md", "/tests/test_care.py", "/%2e%2e/etc/passwd",
                     "/js/../.env", "/css/%2e%2e/.env", "/nothing.html", "/js/"]:
            status, _, body = self.get(path)
            self.assertEqual(status, 404, path)
            self.assertNotIn(b"OPENROUTER", body)

    def test_schedule_api(self):
        status, headers, body = self.post("/api/schedule", example())
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual([t["myPlantId"] for t in data["tasks"]], ["mp1", "mp4", "mp4", "mp2", "mp3"])
        plants = {p["myPlantId"]: p for p in data["plants"]}
        self.assertEqual(plants["mp1"]["nextWaterDate"], "2026-12-18")

    def test_schedule_with_browser_shaped_data(self):
        # 브라우저(storage.js)가 실제로 만드는 모양: "mp-…" id, 빈 메모, 등록할 때 넣은 지난 물 준 날
        body = {"today": "2026-12-20",
                "myPlants": [{"id": "mp-m4x1ab3k", "plantId": "monstera", "nickname": "", "adoptedDate": "2026-12-20"},
                             {"id": "mp-m4x1cd9z", "plantId": "spider-plant", "nickname": "", "adoptedDate": "2026-12-20"}],
                "careLogs": [{"id": "log-m4x1ef2q", "myPlantId": "mp-m4x1ab3k", "type": "water",
                              "date": "2026-12-15", "note": ""}],
                "checkups": []}
        data = json.loads(self.post("/api/schedule", body)[2])
        plants = {p["myPlantId"]: p for p in data["plants"]}
        self.assertEqual(plants["mp-m4x1ab3k"]["lastWaterDate"], "2026-12-15")
        self.assertEqual(plants["mp-m4x1ab3k"]["nextWaterDate"], "2026-12-18")
        self.assertIsNone(plants["mp-m4x1cd9z"]["nextWaterDate"])
        self.assertEqual([(t["kind"], t["myPlantId"], t["overdueDays"]) for t in data["tasks"]],
                         [("water", "mp-m4x1ab3k", 2), ("record", "mp-m4x1cd9z", 0)])

    def test_calendar_api(self):
        status, headers, body = self.post("/api/calendar", example())
        self.assertEqual(status, 200)
        self.assertIn("text/calendar", headers["Content-Type"])
        self.assertIn("attachment", headers["Content-Disposition"])
        self.assertTrue(body.startswith(b"BEGIN:VCALENDAR\r\n"))

    def test_bad_json_is_400_not_crash(self):
        status, _, body = self.post("/api/schedule", b"{not json")
        self.assertEqual(status, 400)
        self.assertIn("error", json.loads(body))
        # 서버는 계속 살아 있어요
        self.assertEqual(self.get("/")[0], 200)

    def test_unknown_api_is_404(self):
        self.assertEqual(self.post("/api/nothing", {})[0], 404)


if __name__ == "__main__":
    unittest.main()
