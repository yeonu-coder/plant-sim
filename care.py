"""돌봄 일정 계산: 다음 물 줄 날, 오늘 할 일, 물 기록 비교, 캘린더 파일(.ics)

브라우저가 localStorage에 있는 값을 그대로 보내 줘요. 모양은 이래요.
    {
      "today": "2026-12-20",
      "myPlants":  [{"id", "plantId", "nickname", "adoptedDate"}],
      "careLogs":  [{"id", "myPlantId", "type": water|repot|feed|memo, "date", "note"}],
      "checkups":  [{"id", "myPlantId", "date", "reason", "done"}]
    }
값이 빠졌거나 깨져 있어도 오류를 내지 않고, 깨진 항목은 건너뛰어요.
날짜를 지어내지 않아요: 물 준 기록이 없으면 다음 물 줄 날도 None("기록 없음")이에요.
"""

import datetime as dt
import re

ICS_DAYS = 30           # .ics에 넣는 기간(오늘부터 30일)
RECENT_WATERINGS = 5    # 평균 간격을 볼 때 쓰는 최근 물 준 횟수
TOO_OFTEN_RATE = 0.5    # 평균 간격이 권장 주기의 절반보다 짧으면 "과다"


# ----- 작은 도우미 -----

def parse_date(value):
    """'2026-12-20' → date. 이상한 값이면 None."""
    if not isinstance(value, str):
        return None
    try:
        return dt.date.fromisoformat(value[:10])
    except ValueError:
        return None


def _list(data, key):
    value = data.get(key) if isinstance(data, dict) else None
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def _today(data):
    return parse_date(data.get("today") if isinstance(data, dict) else None) or dt.date.today()


def _my_plants(data, plants):
    """id가 있는 내 식물만. 식물 정보(plants.js)도 같이 붙여요."""
    out = []
    for mp in _list(data, "myPlants"):
        if not isinstance(mp.get("id"), str):
            continue
        info = plants.get(mp.get("plantId")) if isinstance(mp.get("plantId"), str) else None
        out.append((mp, info))
    return out


def _water_dates(data, my_plant_id, today):
    """그 식물의 물 준 날짜들 (오늘 이후 날짜·깨진 날짜는 빼고, 오래된 순)."""
    dates = set()
    for log in _list(data, "careLogs"):
        if log.get("myPlantId") == my_plant_id and log.get("type") == "water":
            d = parse_date(log.get("date"))
            if d and d <= today:
                dates.add(d)
    return sorted(dates)


def _label(mp, info):
    nickname = mp.get("nickname") if isinstance(mp.get("nickname"), str) else ""
    name = info["name"] if info else "알 수 없는 식물"
    if nickname and nickname != name:
        return "%s(%s)" % (nickname, name)
    return name


# ----- 물 기록 비교 (에이전트 도구로도 써요, A2) -----

def compare_watering(water_days, water_dates, today):
    """마지막 물 준 날·평균 간격을 권장 주기와 비교해서 부족/적당/과다/기록 없음을 알려 줘요."""
    today = parse_date(today) if isinstance(today, str) else today
    dates = sorted({d for d in (parse_date(x) for x in water_dates) if d and d <= today})
    result = {"recommendedDays": water_days, "lastWatered": None, "daysSince": None,
              "overdueDays": None, "avgInterval": None, "status": "기록 없음", "summary": "기록 없음"}
    if not dates:
        return result

    last = dates[-1]
    days_since = (today - last).days
    overdue = max(0, days_since - water_days)
    recent = dates[-RECENT_WATERINGS:]
    avg = None
    if len(recent) >= 2:
        avg = round((recent[-1] - recent[0]).days / (len(recent) - 1), 1)
    result.update(lastWatered=last.isoformat(), daysSince=days_since, overdueDays=overdue, avgInterval=avg)

    if overdue > 0:
        result.update(status="부족", summary="%d일 지남, 부족" % overdue)
    elif avg is not None and avg < water_days * TOO_OFTEN_RATE:
        result.update(status="과다", summary="평균 %g일마다 물 줌(권장 %d일), 과다" % (avg, water_days))
    elif days_since == water_days:
        result.update(status="적당", summary="오늘 물 줄 날, 적당")
    else:
        result.update(status="적당", summary="%d일 뒤 물 줄 날, 적당" % (water_days - days_since))
    return result


# ----- 식물별 일정과 오늘 할 일 -----

def plant_schedule(data, plants):
    """내 식물마다 마지막 물 준 날, 다음 물 줄 날, 물 상태."""
    today = _today(data)
    rows = []
    for mp, info in _my_plants(data, plants):
        water_days = info["waterDays"] if info else None
        dates = _water_dates(data, mp["id"], today)
        last = dates[-1] if dates else None
        nxt = last + dt.timedelta(days=water_days) if (last and water_days) else None
        cmp = compare_watering(water_days, [d.isoformat() for d in dates], today) if water_days else None
        rows.append({
            "myPlantId": mp["id"],
            "plantId": mp.get("plantId"),
            "plantName": info["name"] if info else None,
            "label": _label(mp, info),
            "waterDays": water_days,
            "lastWaterDate": last.isoformat() if last else None,
            "nextWaterDate": nxt.isoformat() if nxt else None,
            "waterStatus": cmp["status"] if cmp else "식물 정보 없음",
            "waterSummary": cmp["summary"] if cmp else "식물 정보 없음",
        })
    return rows


def _open_checkups(data, known_ids):
    for c in _list(data, "checkups"):
        d = parse_date(c.get("date"))
        if d and not c.get("done") and c.get("myPlantId") in known_ids and isinstance(c.get("id"), str):
            yield c, d


def today_tasks(data, plants):
    """오늘이거나 이미 지난 물 주기 + 다시 확인 일정 + 물 준 기록이 없는 식물의 "기록해 주세요".
    날짜 → 물 → 확인 → 기록 부탁 → 이름 순."""
    today = _today(data)
    labels = {mp["id"]: _label(mp, info) for mp, info in _my_plants(data, plants)}
    tasks = []
    for row in plant_schedule(data, plants):
        nxt = parse_date(row["nextWaterDate"])
        if nxt and nxt <= today:
            tasks.append({"kind": "water", "myPlantId": row["myPlantId"], "dueDate": nxt.isoformat(),
                          "overdueDays": (today - nxt).days, "title": "%s 물 주기" % row["label"]})
        elif row["waterDays"] and not row["lastWaterDate"]:
            # 물 준 기록이 없으면 날짜를 지어내지 않고, 기록을 부탁해요
            tasks.append({"kind": "record", "myPlantId": row["myPlantId"], "dueDate": today.isoformat(),
                          "overdueDays": 0, "title": "%s: 마지막으로 물 준 날을 기록해 주세요" % row["label"]})
    for c, d in _open_checkups(data, labels):
        if d <= today:
            reason = c.get("reason") if isinstance(c.get("reason"), str) else ""
            title = "%s 다시 확인" % labels[c["myPlantId"]] + (": %s" % reason if reason else "")
            tasks.append({"kind": "check", "myPlantId": c["myPlantId"], "checkupId": c["id"], "reason": reason,
                          "dueDate": d.isoformat(), "overdueDays": (today - d).days, "title": title})
    order = {"water": 0, "check": 1, "record": 2}
    tasks.sort(key=lambda t: (t["dueDate"], order[t["kind"]], labels[t["myPlantId"]]))
    return tasks


# ----- 캘린더 파일(.ics, RFC 5545) -----

def _ics_text(value):
    """캘린더 글자 규칙: \\ ; , 줄바꿈 앞에 역슬래시."""
    return (value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n"))


def _fold(line):
    """한 줄이 75바이트를 넘으면 접어요(다음 줄은 공백으로 시작). 한글 글자 중간에서 자르지 않아요."""
    out, cur, limit = [], "", 75
    for ch in line:
        if len((cur + ch).encode("utf-8")) > limit:
            out.append(cur)
            cur, limit = " " + ch, 75
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)


def _safe_id(value):
    return re.sub(r"[^A-Za-z0-9_-]", "", str(value))[:60] or "x"


def build_ics(data, plants, now=None, days=ICS_DAYS):
    """오늘부터 days일 동안의 물 주기·다시 확인 일정을 하루짜리 일정으로 만들어요.
    이미 지난 일정은 오늘 날짜로 넣어요."""
    today = _today(data)
    end = today + dt.timedelta(days=days)  # 이 날짜는 포함하지 않음
    now = now or dt.datetime.now(dt.timezone.utc)
    stamp = now.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    events = []  # (날짜, 순서, 고유 이름, 제목, 설명)
    for row in plant_schedule(data, plants):
        nxt = parse_date(row["nextWaterDate"])
        if not nxt:
            continue
        d = max(nxt, today)
        while d < end:
            events.append((d, 0, "water-" + _safe_id(row["myPlantId"]), "💧 %s 물 주기" % row["label"],
                           "흙 상태를 먼저 확인하고 물을 주세요. 권장 주기: 약 %d일" % row["waterDays"]))
            d += dt.timedelta(days=row["waterDays"])

    labels = {mp["id"]: _label(mp, info) for mp, info in _my_plants(data, plants)}
    for c, d in _open_checkups(data, labels):
        d = max(d, today)
        if d < end:
            reason = c.get("reason") if isinstance(c.get("reason"), str) else ""
            events.append((d, 1, "check-" + _safe_id(c["id"]), "🔍 %s 다시 확인" % labels[c["myPlantId"]],
                           reason or "식물 상태를 다시 확인해 주세요."))

    events.sort(key=lambda e: (e[0], e[1], e[2]))
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//MyPlanterior//Care Schedule//KO",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:마이플랜테리어 돌봄 일정"]
    for d, _, xid, summary, desc in events:
        ymd = d.strftime("%Y%m%d")
        lines += ["BEGIN:VEVENT",
                  "UID:%s-%s@myplanterior.local" % (xid, ymd),
                  "DTSTAMP:" + stamp,
                  "DTSTART;VALUE=DATE:" + ymd,
                  "DTEND;VALUE=DATE:" + (d + dt.timedelta(days=1)).strftime("%Y%m%d"),
                  "SUMMARY:" + _ics_text(summary),
                  "DESCRIPTION:" + _ics_text(desc),
                  "X-MYP-ID:" + xid,
                  "TRANSP:TRANSPARENT",
                  "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "".join(_fold(line) + "\r\n" for line in lines)
