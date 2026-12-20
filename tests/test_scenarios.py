"""상담 상황 실행기 테스트: 돌리기 전에 모델을 한 번만 확인해요. 진짜 AI는 부르지 않아요."""

import contextlib
import io
import unittest
from unittest import mock

import agent
import model_api
from model_api import ModelRequestError
from scripts import run_scenarios as rs

TOOL_REPLY = {"tool_calls": [{"id": "a", "function": {"name": "find_plant_info", "arguments": "{}"}}]}


class PreflightTest(unittest.TestCase):
    def run_main(self, reply):
        out = io.StringIO()
        with mock.patch.object(model_api, "settings", return_value=("k", "m:free")), \
                mock.patch.object(model_api, "request_model", side_effect=[reply]) as ask, \
                mock.patch.object(agent, "consult", return_value=agent.unavailable("quota")) as consult, \
                mock.patch.object(rs, "save"), contextlib.redirect_stdout(out):
            code = rs.main(["S2", "S3"])
        return code, ask, consult, out.getvalue()

    def test_working_model_is_checked_once_then_scenarios_run(self):
        _, ask, consult, out = self.run_main(TOOL_REPLY)
        self.assertEqual(ask.call_count, 1)
        self.assertEqual(ask.call_args.kwargs["tries"], 1)  # 실패해도 다시 부르지 않음
        self.assertEqual(consult.call_count, 1)             # 시작은 했고, 사용량 오류에서 멈춤
        self.assertIn("m:free", out)

    def test_stops_before_scenarios_when_model_fails(self):
        for reply in (ModelRequestError("quota"), ModelRequestError("network"), {"content": "안녕하세요"}):
            code, ask, consult, _ = self.run_main(reply)
            self.assertEqual((code, ask.call_count, consult.call_count), (1, 1, 0))


if __name__ == "__main__":
    unittest.main()
