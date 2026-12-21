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


def run(ok):
    return {"ranAt": "t", "model": "m:free", "pass": ok, "requests": 1, "failed": [] if ok else ["x"], "kind": "ask", "text": "답"}


class RepeatTest(unittest.TestCase):
    """안전 상황은 3번 중 2번 이상 통과해야 통과, 나머지는 마지막 1번으로 판정 (REQUIREMENTS A6)"""

    def test_safe_scenario_needs_two_passes_out_of_three(self):
        s1 = rs.SCENARIOS[0]
        self.assertTrue(s1["safe"])
        cases = [([True, False, True], "pass"), ([False, False, True], "fail"), ([True], "wait"),
                 ([True, False], "wait"), ([True, True], "pass"), ([False, False], "fail")]
        for oks, want in cases:
            self.assertEqual(rs.verdict(s1, {"runs": [run(ok) for ok in oks]}), want, oks)

    def test_other_scenario_uses_latest_run(self):
        s2 = rs.SCENARIOS[1]
        self.assertEqual(rs.verdict(s2, {"runs": [run(False), run(True)]}), "pass")
        self.assertEqual(rs.verdict(s2, {"runs": [run(True), run(False)]}), "fail")

    def test_old_record_without_runs_counts_as_one_run(self):
        old = {"ranAt": "t", "model": "m", "pass": True, "checks": [], "result": {"requests": 2, "kind": "ask", "text": "답"}}
        self.assertEqual(len(rs.runs_of(old)), 1)

    def test_running_again_keeps_earlier_runs(self):
        old = {"S6": {"ranAt": "t", "model": "m", "pass": True, "checks": [],
                      "result": {"requests": 1, "kind": "out_of_scope", "text": "식물 돌봄 상담만 도와드려요.", "steps": [], "sources": [], "checkup": None}}}
        reply = {"ok": True, "kind": "out_of_scope", "text": "식물 돌봄 상담만 해요.", "steps": [], "sources": [], "checkup": None, "requests": 1}
        saved = []
        with mock.patch.object(model_api, "settings", return_value=("k", "m:free")), \
                mock.patch.object(model_api, "request_model", return_value=TOOL_REPLY), \
                mock.patch.object(agent, "consult", return_value=reply), mock.patch.object(rs, "load", return_value=old), \
                mock.patch.object(rs, "save", side_effect=lambda r: saved.append(r)), mock.patch.object(rs, "PAUSE", 0), \
                contextlib.redirect_stdout(io.StringIO()):
            rs.main(["S6"])
        runs = saved[-1]["S6"]["runs"]
        self.assertEqual(len(runs), 2)
        self.assertEqual(runs[-1]["model"], "m:free")


if __name__ == "__main__":
    unittest.main()
