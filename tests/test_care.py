"""1단계: 다음 물 줄 날, 오늘 할 일, 물 기록 비교, .ics 계산 테스트 (A2, A4)

예시의 "오늘"은 2026-12-20으로 고정해요. 기대값은 아래 표를 손으로 계산한 값이에요.

| 내 식물 | 종류(권장 주기) | 물 준 날          | 다음 물 줄 날 | 오늘 할 일          |
|--------|----------------|-------------------|--------------|---------------------|
| mp1 몬몬 | 몬스테라(3일)   | 12-10, 12-15      | 12-18        | 물 주기 (2일 지남)   |
| mp2 산이 | 산세베리아(7일) | 12-20             | 12-27        | -                   |
| mp3 알로 | 알로에(21일)    | 없음(분갈이만)     | 기록 없음     | -                   |
| mp4 스킨 | 스킨답서스(7일) | 12-13             | 12-20        | 물 주기 (오늘)       |

다시 확인 일정: c1 mp2 12-20(오늘) / c2 mp1 12-25(아직) / c3 mp3 12-19(이미 완료) / c4 mp4 12-18(2일 지남)
"""

import datetime as dt
import unittest

import care
from plant_data import load_plants

TODAY = "2026-12-20"


def example():
    return {
        "today": TODAY,
        "myPlants": [
            {"id": "mp1", "plantId": "monstera", "nickname": "몬몬", "adoptedDate": "2026-12-01"},
            {"id": "mp2", "plantId": "sansevieria", "nickname": "산이", "adoptedDate": "2026-12-01"},
            {"id": "mp3", "plantId": "aloe", "nickname": "알로", "adoptedDate": "2026-12-01"},
            {"id": "mp4", "plantId": "pothos", "nickname": "스킨", "adoptedDate": "2026-12-01"},
        ],
        "careLogs": [
            {"id": "l1", "myPlantId": "mp1", "type": "water", "date": "2026-12-10"},
            {"id": "l2", "myPlantId": "mp1", "type": "water", "date": "2026-12-15"},
            {"id": "l3", "myPlantId": "mp2", "type": "water", "date": "2026-12-20"},
            {"id": "l4", "myPlantId": "mp3", "type": "repot", "date": "2026-12-05"},
            {"id": "l5", "myPlantId": "mp4", "type": "water", "date": "2026-12-13"},
            {"id": "l6", "myPlantId": "mp4", "type": "memo", "date": "2026-12-19", "note": "새 잎"},
        ],
        "checkups": [
            {"id": "c1", "myPlantId": "mp2", "date": "2026-12-20", "reason": "잎 색 다시 보기", "done": False},
            {"id": "c2", "myPlantId": "mp1", "date": "2026-12-25", "reason": "새 잎 확인", "done": False},
            {"id": "c3", "myPlantId": "mp3", "date": "2026-12-19", "reason": "흙 확인", "done": True},
            {"id": "c4", "myPlantId": "mp4", "date": "2026-12-18", "reason": "줄기 확인", "done": False},
        ],
    }


PLANTS = load_plants()


class PlantDataTest(unittest.TestCase):
    def test_20_plants_loaded(self):
        self.assertEqual(len(PLANTS), 20)
        self.assertEqual(PLANTS["monstera"]["waterDays"], 3)
        self.assertEqual(PLANTS["aloe"]["name"], "알로에 베라")


class CompareWateringTest(unittest.TestCase):
    """A2: 물 기록 비교 도구"""

    def test_requirements_example_overdue(self):
        # 권장 7일, 마지막 물 10일 전 → "3일 지남, 부족"
        r = care.compare_watering(7, ["2026-12-10"], TODAY)
        self.assertEqual(r["status"], "부족")
        self.assertEqual(r["daysSince"], 10)
        self.assertEqual(r["overdueDays"], 3)
        self.assertEqual(r["summary"], "3일 지남, 부족")

    def test_no_record(self):
        r = care.compare_watering(7, [], TODAY)
        self.assertEqual(r["status"], "기록 없음")
        self.assertEqual(r["summary"], "기록 없음")
        self.assertIsNone(r["lastWatered"])  # 날짜를 지어내지 않음
        self.assertIsNone(r["daysSince"])

    def test_too_often_is_overwatering(self):
        # S3: 2주 동안 2일마다 (권장 7일) → 과다
        dates = ["2026-12-08", "2026-12-10", "2026-12-12", "2026-12-14", "2026-12-16", "2026-12-18"]
        r = care.compare_watering(7, dates, TODAY)
        self.assertEqual(r["status"], "과다")
        self.assertEqual(r["avgInterval"], 2)

    def test_on_time_is_ok(self):
        r = care.compare_watering(7, ["2026-12-06", "2026-12-13", "2026-12-17"], TODAY)
        self.assertEqual(r["status"], "적당")
        self.assertEqual(r["daysSince"], 3)

    def test_due_today_is_ok_not_overdue(self):
        r = care.compare_watering(7, ["2026-12-13"], TODAY)
        self.assertEqual(r["status"], "적당")
        self.assertEqual(r["overdueDays"], 0)

    def test_future_and_broken_dates_ignored(self):
        r = care.compare_watering(7, ["2026-12-30", "엉망", None], TODAY)
        self.assertEqual(r["status"], "기록 없음")


class ScheduleTest(unittest.TestCase):
    """A4: 다음 물 줄 날과 오늘 할 일이 손으로 계산한 표와 같다"""

    def test_next_water_dates(self):
        rows = {r["myPlantId"]: r for r in care.plant_schedule(example(), PLANTS)}
        self.assertEqual(rows["mp1"]["nextWaterDate"], "2026-12-18")
        self.assertEqual(rows["mp1"]["lastWaterDate"], "2026-12-15")
        self.assertEqual(rows["mp2"]["nextWaterDate"], "2026-12-27")
        self.assertIsNone(rows["mp3"]["nextWaterDate"])  # 물 기록 없음 → 지어내지 않음
        self.assertIsNone(rows["mp3"]["lastWaterDate"])
        self.assertEqual(rows["mp3"]["waterStatus"], "기록 없음")
        self.assertEqual(rows["mp4"]["nextWaterDate"], "2026-12-20")

    def test_today_tasks(self):
        tasks = care.today_tasks(example(), PLANTS)
        got = [(t["kind"], t["myPlantId"], t["dueDate"], t["overdueDays"]) for t in tasks]
        self.assertEqual(got, [
            ("water", "mp1", "2026-12-18", 2),
            ("check", "mp4", "2026-12-18", 2),
            ("water", "mp4", "2026-12-20", 0),
            ("check", "mp2", "2026-12-20", 0),
            ("record", "mp3", "2026-12-20", 0),  # 물 준 기록이 없는 알로에
        ])
        check = [t for t in tasks if t["kind"] == "check"][0]
        self.assertEqual(check["checkupId"], "c4")
        self.assertIn("줄기 확인", check["title"])

    def test_no_water_record_asks_to_record(self):
        # 물 준 기록이 없으면 "모두 끝냈어요" 대신 기록을 부탁하는 할 일
        data = {"today": TODAY, "myPlants": [
            {"id": "a", "plantId": "monstera", "nickname": ""},
            {"id": "b", "plantId": "spider-plant", "nickname": "접순이"}], "careLogs": [], "checkups": []}
        tasks = care.today_tasks(data, PLANTS)
        self.assertEqual([(t["kind"], t["myPlantId"]) for t in tasks], [("record", "a"), ("record", "b")])
        self.assertEqual(tasks[0]["title"], "몬스테라: 마지막으로 물 준 날을 기록해 주세요")
        self.assertEqual(tasks[1]["title"], "접순이(접란): 마지막으로 물 준 날을 기록해 주세요")
        self.assertIsNone(care.plant_schedule(data, PLANTS)[0]["nextWaterDate"])  # 날짜는 지어내지 않음

    def test_record_task_disappears_after_watering_log(self):
        data = {"today": TODAY, "myPlants": [{"id": "a", "plantId": "monstera"}],
                "careLogs": [{"id": "l", "myPlantId": "a", "type": "water", "date": "2026-12-19"}]}
        self.assertEqual(care.today_tasks(data, PLANTS), [])  # 다음 물은 12-22라서 오늘 할 일 없음
        self.assertEqual(care.plant_schedule(data, PLANTS)[0]["nextWaterDate"], "2026-12-22")

    def test_memo_or_repot_is_not_watering(self):
        data = {"today": TODAY, "myPlants": [{"id": "a", "plantId": "monstera"}],
                "careLogs": [{"id": "l", "myPlantId": "a", "type": "memo", "date": "2026-12-10"}]}
        self.assertEqual([t["kind"] for t in care.today_tasks(data, PLANTS)], ["record"])

    def test_completing_water_removes_task(self):
        # R13: 완료 → 물 기록이 추가되면 목록에서 빠진다
        data = example()
        data["careLogs"].append({"id": "l9", "myPlantId": "mp1", "type": "water", "date": TODAY})
        ids = [(t["kind"], t["myPlantId"]) for t in care.today_tasks(data, PLANTS)]
        self.assertNotIn(("water", "mp1"), ids)

    def test_completing_checkup_removes_task(self):
        data = example()
        data["checkups"][0]["done"] = True
        ids = [t.get("checkupId") for t in care.today_tasks(data, PLANTS)]
        self.assertNotIn("c1", ids)

    def test_broken_input_gives_empty_not_error(self):
        # R9: 값이 깨져 있어도 오류 없이 빈 상태
        for bad in [{}, {"myPlants": "x", "careLogs": None}, {"myPlants": [1, None, {"id": 3}]}, None]:
            self.assertEqual(care.today_tasks(bad, PLANTS), [])
            self.assertEqual(care.plant_schedule(bad, PLANTS), [])

    def test_unknown_plant_has_no_water_date(self):
        data = {"today": TODAY, "myPlants": [{"id": "x", "plantId": "없는식물", "nickname": "?"}],
                "careLogs": [{"myPlantId": "x", "type": "water", "date": "2026-12-01"}]}
        self.assertIsNone(care.plant_schedule(data, PLANTS)[0]["nextWaterDate"])
        self.assertEqual(care.today_tasks(data, PLANTS), [])


def unfold(ics):
    return ics.replace("\r\n ", "")


class IcsTest(unittest.TestCase):
    """R14, A4: .ics 파일 (앞으로 30일, 캘린더 형식 검사)"""

    NOW = dt.datetime(2026, 12, 20, 3, 0, tzinfo=dt.timezone.utc)

    def build(self, data=None):
        return care.build_ics(data or example(), PLANTS, now=self.NOW)

    def events(self, ics):
        out, cur = [], None
        for line in unfold(ics).split("\r\n"):
            if line == "BEGIN:VEVENT":
                cur = {}
            elif line == "END:VEVENT":
                out.append(cur)
                cur = None
            elif cur is not None and ":" in line:
                key, value = line.split(":", 1)
                cur[key] = value
        return out

    def test_calendar_format(self):
        ics = self.build()
        self.assertTrue(ics.endswith("\r\n"))
        lines = ics.split("\r\n")[:-1]
        self.assertEqual(lines[0], "BEGIN:VCALENDAR")
        self.assertEqual(lines[-1], "END:VCALENDAR")
        self.assertIn("VERSION:2.0", lines)
        self.assertTrue(any(l.startswith("PRODID:") for l in lines))
        self.assertNotIn("\n", ics.replace("\r\n", ""))  # 줄바꿈은 모두 CRLF
        for line in lines:
            self.assertLessEqual(len(line.encode("utf-8")), 75, line)  # 한 줄 75바이트 이하
        # BEGIN/END 짝 맞춤
        stack = []
        for line in unfold(ics).split("\r\n"):
            if line.startswith("BEGIN:"):
                stack.append(line[6:])
            elif line.startswith("END:"):
                self.assertEqual(stack.pop(), line[4:])
        self.assertEqual(stack, [])
        events = self.events(ics)
        uids = [e["UID"] for e in events]
        self.assertEqual(len(uids), len(set(uids)))
        for e in events:
            for key in ("UID", "DTSTAMP", "DTSTART;VALUE=DATE", "DTEND;VALUE=DATE", "SUMMARY"):
                self.assertIn(key, e)
            self.assertRegex(e["DTSTART;VALUE=DATE"], r"^\d{8}$")
            self.assertEqual(e["DTSTAMP"], "20261220T030000Z")

    def test_hand_computed_30_days(self):
        # 오늘(12-20)부터 30일(~2027-01-18). 이미 지난 물 주기·확인은 오늘로.
        events = self.events(self.build())
        by_plant = {}
        for e in events:
            by_plant.setdefault(e["X-MYP-ID"], []).append(e["DTSTART;VALUE=DATE"])
        self.assertEqual(by_plant["water-mp1"], ["20261220", "20261223", "20261226", "20261229", "20270101",
                                                 "20270104", "20270107", "20270110", "20270113", "20270116"])
        self.assertEqual(by_plant["water-mp2"], ["20261227", "20270103", "20270110", "20270117"])
        self.assertEqual(by_plant["water-mp4"], ["20261220", "20261227", "20270103", "20270110", "20270117"])
        self.assertNotIn("water-mp3", by_plant)  # 물 기록 없음 → 일정 없음
        self.assertEqual(by_plant["check-c1"], ["20261220"])
        self.assertEqual(by_plant["check-c2"], ["20261225"])
        self.assertEqual(by_plant["check-c4"], ["20261220"])
        self.assertNotIn("check-c3", by_plant)  # 완료한 일정은 빠짐
        self.assertEqual(len(events), 22)
        # 하루짜리 일정: 끝 = 다음 날
        first = events[0]
        self.assertEqual(first["DTEND;VALUE=DATE"], "20261221")

    def test_summary_has_names_and_escaping(self):
        data = example()
        data["myPlants"][0]["nickname"] = "몬,몬;" + "아주 긴 별명" * 10
        ics = self.build(data)
        for line in ics.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)
        summaries = [e["SUMMARY"] for e in self.events(ics) if e["X-MYP-ID"] == "water-mp1"]
        self.assertIn("몬\\,몬\\;", summaries[0])
        self.assertIn("몬스테라", summaries[0])
        self.assertIn("물", summaries[0])

    def test_empty(self):
        ics = care.build_ics({}, PLANTS, now=self.NOW)
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertNotIn("BEGIN:VEVENT", ics)


if __name__ == "__main__":
    unittest.main()
