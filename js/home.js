// 프로젝트 2: 홈(내 식물) 화면, 식물 등록, 돌봄 기록, 오늘 할 일, 캘린더 내보내기
// - 기록은 localStorage(storage.js)에 있어요.
// - 다음 물 줄 날·오늘 할 일·캘린더 파일 계산은 서버(care.py)가 해요. 여기서는 보내고 받아서 보여 주기만 해요.

const home = {
  myPlantId: null,   // 지금 보고 있는 내 식물
  logType: "water",  // 기록 남기기에서 고른 종류
  requestNo: 0,      // 서버 답이 늦게 와서 순서가 바뀌는 것 막기
};

const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

// 사용자가 쓴 글자를 화면에 안전하게 넣기 (<, > 같은 글자를 그대로 보여 줌)
function esc(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

function plantById(id) {
  return PLANTS.find((p) => p.id === id);
}

function myPlantName(mp) {
  const p = plantById(mp.plantId);
  return mp.nickname && mp.nickname !== p.name ? `${mp.nickname} (${p.name})` : p.name;
}

// "2026-12-20" → "12월 20일 (일)"
function formatDate(str) {
  const [y, m, d] = str.split("-").map(Number);
  const day = new Date(y, m - 1, d).getDay();
  return `${m}월 ${d}일 (${WEEKDAYS[day]})`;
}

// 오늘과 며칠 차이인지 (미래 +, 과거 -)
function daysFromToday(str) {
  const [y, m, d] = str.split("-").map(Number);
  const [ty, tm, td] = todayString().split("-").map(Number);
  return Math.round((Date.UTC(y, m - 1, d) - Date.UTC(ty, tm - 1, td)) / 86400000);
}

function relativeText(str) {
  const n = daysFromToday(str);
  if (n === 0) return "오늘";
  if (n === 1) return "내일";
  if (n > 0) return `${n}일 뒤`;
  return `${-n}일 지남`;
}

function showNote(id, text, isError) {
  const el = document.getElementById(id);
  el.textContent = text || "";
  el.hidden = !text;
  if (isError !== undefined) el.classList.toggle("is-error", isError);
}

// ===== 서버 계산 API =====
async function fetchSchedule() {
  const res = await fetch("./api/schedule", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(careSnapshot()),
  });
  if (!res.ok) throw new Error("schedule " + res.status);
  return res.json();
}

const SERVER_ERROR =
  "서버에 연결하지 못해서 물 줄 날을 계산할 수 없어요. 터미널에서 python3 server.py가 켜져 있는지 확인해 주세요.";

// ===== 홈 화면 =====
async function renderHome() {
  document.getElementById("home-date").textContent = formatDate(todayString());
  const myPlants = getMyPlants();
  const empty = myPlants.length === 0;
  document.getElementById("home-empty").hidden = !empty;
  document.getElementById("home-main").hidden = empty;
  showNote("home-error", "");
  if (empty) return;

  // 서버 답을 기다리는 동안에도 식물 목록은 먼저 보여 줘요
  if (!document.getElementById("my-plant-list").children.length) renderPlantList(myPlants, null);
  document.getElementById("stat-plants").textContent = myPlants.length;
  document.getElementById("stat-collection").textContent = getCollection().length;
  document.getElementById("stat-total").textContent = "/" + PLANTS.length;
  const no = ++home.requestNo;
  let schedule = null;
  try {
    schedule = await fetchSchedule();
  } catch (error) {
    showNote("home-error", SERVER_ERROR, true);
  }
  if (no !== home.requestNo) return; // 더 새로운 요청이 있으면 이 답은 버려요
  renderNews(schedule);
  renderTasks(schedule);
  renderPlantList(myPlants, schedule);
}

// 화면에 짧게 쓰는 이름: 별명이 있으면 별명
function shortName(mp) {
  return mp.nickname || plantById(mp.plantId).name;
}

// 받침에 맞게 "이/가" 붙이기. 한글로 끝나지 않으면 "이(가)"
function withSubject(name) {
  const code = name.charCodeAt(name.length - 1) - 0xac00;
  if (code < 0 || code > 11171) return name + "이(가)";
  return name + (code % 28 ? "이" : "가");
}

// 초록 카드: 오늘 상황을 한 줄로
function renderNews(schedule) {
  const tasks = schedule ? schedule.tasks : [];
  const first = (kind) => {
    const found = tasks.filter((t) => t.kind === kind);
    const mp = found.length ? getMyPlants().find((m) => m.id === found[0].myPlantId) : null;
    return mp ? { name: shortName(mp), more: found.length - 1 } : null;
  };
  const water = first("water");
  const check = first("check");
  const record = first("record");
  let text = "오늘은 할 일이 없어요. 식물들이 편안해요 🌿";
  if (!schedule) text = "지금은 오늘 할 일을 계산할 수 없어요";
  else if (water) text = water.more ? `${water.name} 외 ${water.more}개 식물이 물을 기다리고 있어요 💧` : `${withSubject(water.name)} 물을 기다리고 있어요 💧`;
  else if (check) text = `${check.name} 상태를 다시 확인할 날이에요 🔍`;
  else if (record) text = `${record.name}에게 마지막으로 물 준 날을 기록해 주세요 📝`;
  document.getElementById("news-title").textContent = text;
  document.getElementById("stat-tasks").textContent = schedule ? tasks.length : "-";
}

const CHECK_DONE = "다시 확인 완료"; // 확인을 끝냈을 때 남기는 메모의 첫 부분

// 오늘 끝낸 일: 오늘 날짜의 물 주기 기록과 "다시 확인 완료" 메모에서 찾아요
function doneToday() {
  const logs = getCareLogs().filter((l) => l.date === todayString());
  const done = [];
  getMyPlants().forEach((mp) => {
    const mine = logs.filter((l) => l.myPlantId === mp.id);
    if (mine.some((l) => l.type === "water")) done.push(`${shortName(mp)} 물 주기`);
    if (mine.some((l) => l.type === "memo" && l.note.startsWith(CHECK_DONE))) done.push(`${shortName(mp)} 다시 확인`);
  });
  return done;
}

// 할 일 한 줄에 쓸 말: 제목, 작은 글씨, 배지
function taskWords(task) {
  const mp = getMyPlants().find((m) => m.id === task.myPlantId);
  const plant = plantById(mp.plantId);
  const name = shortName(mp);
  const chip = task.overdueDays > 0 ? ["is-late", `${task.overdueDays}일 지남`] : ["is-water", "오늘"];
  if (task.kind === "record") return { title: `${name} 물 준 날 기록하기`, sub: "기록이 있어야 일정을 계산해요", chip: ["is-need", "기록 필요"] };
  if (task.kind === "check") return { title: `${name} 다시 확인`, sub: task.reason || "식물 상태를 살펴봐 주세요", chip };
  return { title: `${name} 물 주기`, sub: `${plant.name} · 권장 ${plant.waterDays}일마다`, chip };
}

function renderTasks(schedule) {
  const list = document.getElementById("task-list");
  list.innerHTML = "";
  const tasks = schedule ? schedule.tasks : [];
  const done = doneToday();
  const empty = document.getElementById("task-empty");
  empty.hidden = tasks.length + done.length > 0;
  empty.textContent = schedule ? "오늘은 할 일이 없어요 🌿" : "서버에 연결되면 할 일을 보여 드려요";

  tasks.forEach((task) => {
    const { title, sub, chip } = taskWords(task);
    const isRecord = task.kind === "record"; // 물 준 기록이 없는 식물: 기록 화면으로 안내
    const li = document.createElement("li");
    li.className = "todo-item";
    li.innerHTML = `
      <button class="todo-check"><span></span></button>
      <span class="todo-text">${esc(title)}<small>${esc(sub)}</small></span>
      <span class="state-chip ${chip[0]}">${chip[1]}</span>`;
    const check = li.querySelector(".todo-check");
    check.setAttribute("aria-label", title + (isRecord ? "" : " 완료하기"));
    check.addEventListener("click", () => (isRecord ? openWaterRecord(task.myPlantId) : completeTask(task)));
    list.appendChild(li);
  });

  done.forEach((title) => {
    const li = document.createElement("li");
    li.className = "todo-item is-done";
    li.innerHTML = `
      <span class="todo-check" aria-hidden="true"><span>✓</span></span>
      <span class="todo-text">${esc(title)}<small>오늘 완료</small></span>
      <span class="state-chip is-ok">완료</span>`;
    list.appendChild(li);
  });
}

// R13: 완료 → 돌봄 기록 추가 → 할 일에서 빠지고 "완료"로 표시
function completeTask(task) {
  if (task.kind === "water") {
    addCareLog(task.myPlantId, "water", todayString(), "");
  } else {
    completeCheckup(task.checkupId);
    addCareLog(task.myPlantId, "memo", todayString(), CHECK_DONE + (task.reason ? ": " + task.reason : ""));
  }
  renderHome();
}

// 기록 화면을 열고 "돌봄 기록 남기기"(물 주기)로 바로 내려가요
function openWaterRecord(myPlantId) {
  openMyPlant(myPlantId, "마지막으로 물 준 날을 고르고 '기록하기'를 눌러 주세요.");
  document.getElementById("log-form").scrollIntoView({ block: "start" });
}

// 물 주기 게이지: 마지막으로 물 준 날부터 다음 물 줄 날까지 얼마나 왔는지
function waterGauge(row, waterDays) {
  if (!row.lastWaterDate) {
    return { chip: ["is-need", "기록 필요"], percent: 0, left: "물 준 기록 없음", right: "" };
  }
  const since = -daysFromToday(row.lastWaterDate);
  const left = daysFromToday(row.nextWaterDate);
  return {
    chip: left <= 0 ? ["is-late", "물 주기"] : ["is-water", `${left}일 남음`],
    percent: Math.min(100, Math.max(4, (since / waterDays) * 100)), // 오늘 준 날도 조금은 보이게
    late: left <= 0,
    left: since === 0 ? "오늘 물 줌" : `마지막 물 ${since}일 전`,
    right: left < 0 ? `${-left}일 지났어요` : left === 0 ? "오늘 물 주세요" : `다음 물 ${formatDate(row.nextWaterDate)}`,
  };
}

function renderPlantList(myPlants, schedule) {
  const rows = {};
  if (schedule) schedule.plants.forEach((r) => (rows[r.myPlantId] = r));
  const list = document.getElementById("my-plant-list");
  list.innerHTML = "";
  myPlants.forEach((mp) => {
    const plant = plantById(mp.plantId);
    const gauge = rows[mp.id] ? waterGauge(rows[mp.id], plant.waterDays) : null;
    const together = DATE_RE.test(mp.adoptedDate) ? 1 - daysFromToday(mp.adoptedDate) : 0;
    const li = document.createElement("li");
    li.className = "plant-item";
    li.innerHTML = `
      <div class="plant-row"><button class="plant-open">
        <span class="plant-name"><strong>${esc(shortName(mp))}</strong><small>${esc(plant.name)}${together > 0 ? ` · 함께한 지 ${together}일` : ""}</small></span>
        ${gauge ? `<span class="state-chip ${gauge.chip[0]}">${gauge.chip[1]}</span>` : ""}
      </button></div>`;
    li.querySelector(".plant-row").prepend(createPhotoButton(plant, "plant-thumb thumb-small"));
    li.querySelector(".plant-open").addEventListener("click", () => openMyPlant(mp.id));
    if (gauge) {
      li.insertAdjacentHTML("beforeend", `
        <div class="gauge">
          <div class="gauge-bar" aria-hidden="true"><div class="gauge-fill ${gauge.late ? "is-late" : ""}" style="width:${gauge.percent}%"></div></div>
          <p class="gauge-text"><span>${gauge.left}</span><span>${gauge.right}</span></p>
        </div>`);
    }
    // 오늘 이미 줬으면 버튼을 숨겨서 두 번 기록되지 않게 해요
    const wateredToday = getCareLogs().some((l) => l.myPlantId === mp.id && l.type === "water" && l.date === todayString());
    if (!wateredToday) {
      const btn = document.createElement("button");
      btn.className = "btn-water";
      btn.textContent = "💧 물 줬어요";
      btn.setAttribute("aria-label", `${shortName(mp)} 물 줬어요`);
      btn.addEventListener("click", () => {
        btn.disabled = true;
        addCareLog(mp.id, "water", todayString(), "");
        renderHome();
      });
      li.appendChild(btn);
    }
    list.appendChild(li);
  });
}

document.getElementById("home-add").addEventListener("click", () => openAddPlant());
document.getElementById("home-add-empty").addEventListener("click", () => openAddPlant());

// R14: 캘린더 파일(.ics) 내려받기
document.getElementById("ics-btn").addEventListener("click", async () => {
  try {
    const res = await fetch("./api/calendar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(careSnapshot()),
    });
    if (!res.ok) throw new Error("calendar " + res.status);
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = "myplanterior-care.ics";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    showNote("ics-note", "캘린더 파일을 내려받았어요. 파일을 열면 구글 캘린더나 휴대폰 캘린더에 앞으로 30일 일정이 들어가요. (물 준 기록이 있는 식물만 들어가요)", false);
  } catch (error) {
    showNote("ics-note", "캘린더 파일을 만들지 못했어요. 서버(python3 server.py)가 켜져 있는지 확인해 주세요.", true);
  }
});

// ===== 내 식물 등록 화면 =====
// 등록하면서 도감에 새로 들어갔거나 배지를 받았으면 알려 줘요
function collectMessage(collect) {
  if (!collect || !collect.added) return "";
  let text = ` 📖 도감에도 등록됐어요 (${collect.count} / ${PLANTS.length})`;
  collect.newBadges.forEach((b) => (text += ` ${b.icon} '${b.name}' 배지를 받았어요!`));
  return text;
}

function openAddPlant(plantId) {
  const select = document.getElementById("add-plant-type");
  if (!select.options.length) {
    [...PLANTS].sort((a, b) => a.name.localeCompare(b.name, "ko")).forEach((p) => {
      select.add(new Option(`${p.emoji} ${p.name}`, p.id));
    });
  }
  select.value = plantId || select.options[0].value;
  document.getElementById("add-nickname").value = "";
  const date = document.getElementById("add-date");
  date.value = todayString();
  date.max = todayString();
  const lastWater = document.getElementById("add-last-water");
  lastWater.value = ""; // 모르면 비워 둬요 (날짜를 지어내지 않음)
  lastWater.max = todayString();
  showScreen("screen-add-plant");
}

document.getElementById("add-plant-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const { plant, saved, collect } = addMyPlant(
    document.getElementById("add-plant-type").value,
    document.getElementById("add-nickname").value,
    document.getElementById("add-date").value
  );
  // 마지막으로 물 준 날을 적었으면 물 주기 기록으로 남겨요 (오늘 이후 날짜는 무시)
  const lastWater = document.getElementById("add-last-water").value;
  const hasWater = DATE_RE.test(lastWater) && lastWater <= todayString();
  if (hasWater) addCareLog(plant.id, "water", lastWater, "");
  let message = (hasWater ? "등록했어요! 물 준 날도 기록했어요." : "등록했어요! 물을 주면 아래에 기록해 주세요.") + collectMessage(collect);
  if (!saved) message = "이 브라우저에서는 저장이 안 돼서, 새로고침하면 사라질 수 있어요.";
  openMyPlant(plant.id, message);
});

// R7: 도감(구매한 식물)에서 버튼 하나로 등록
function registerPlant(plant) {
  if (!plant) return;
  const { plant: mp, saved, collect } = addMyPlant(plant.id, "", todayString());
  document.getElementById("detail-dialog").close();
  openMyPlant(mp.id, saved ? "내 식물로 등록했어요! 별명 없이 등록돼요. 물을 주면 아래에 기록해 주세요." + collectMessage(collect) : "저장이 안 돼서, 새로고침하면 사라질 수 있어요.");
}

document.getElementById("register-btn").addEventListener("click", () => registerPlant(state.selectedPlant));
document.getElementById("done-register-btn").addEventListener("click", () => registerPlant(state.selectedPlant));

// ===== 내 식물 한 개 보기 =====
function openMyPlant(myPlantId, notice) {
  home.myPlantId = myPlantId;
  home.logType = "water";
  document.getElementById("log-note").value = "";
  showNote("my-plant-notice", notice || "", false);
  showScreen("screen-my-plant");
}

function renderLogTypes() {
  const box = document.getElementById("log-types");
  box.innerHTML = "";
  Object.entries(CARE_TYPES).forEach(([type, t]) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "type-btn";
    btn.setAttribute("role", "radio");
    btn.setAttribute("aria-checked", String(type === home.logType));
    btn.textContent = `${t.icon} ${t.name}`;
    btn.addEventListener("click", () => {
      home.logType = type;
      renderLogTypes();
    });
    box.appendChild(btn);
  });
}

async function renderMyPlant() {
  const mp = getMyPlants().find((m) => m.id === home.myPlantId);
  if (!mp) {
    showScreen("screen-home");
    return;
  }
  const plant = plantById(mp.plantId);

  // 머리: 그림 + 이름 + 데려온 날
  const head = document.getElementById("my-plant-head");
  const hasDate = DATE_RE.test(mp.adoptedDate); // 깨진 값이면 날짜 줄을 건너뛰어요
  const together = hasDate ? -daysFromToday(mp.adoptedDate) + 1 : 0;
  head.innerHTML = `
    <div class="detail-image"></div>
    <div>
      <h2 class="detail-name">${esc(mp.nickname || plant.name)}</h2>
      <p class="plant-summary">${esc(plant.name)}</p>
      ${hasDate ? `<p class="plant-summary">데려온 날 ${formatDate(mp.adoptedDate)}${together > 0 ? ` · 함께한 지 ${together}일째` : ""}</p>` : ""}
    </div>`;
  head.querySelector(".detail-image").appendChild(createPhotoButton(plant, "photo-full"));
  document.getElementById("my-plant-credit").replaceChildren(...[createPhotoCredit(plant)].filter(Boolean));

  // 기록 남기기 칸
  renderLogTypes();
  const date = document.getElementById("log-date");
  date.value = todayString();
  date.max = todayString();

  // 지난 기록 (최근 날짜가 위로)
  const logs = getCareLogs()
    .filter((l) => l.myPlantId === mp.id)
    .sort((a, b) => b.date.localeCompare(a.date) || b.id.localeCompare(a.id));
  const logList = document.getElementById("log-list");
  logList.innerHTML = logs.length ? "" : '<li class="log-empty">아직 기록이 없어요.</li>';
  logs.forEach((log) => {
    const t = CARE_TYPES[log.type];
    const li = document.createElement("li");
    li.className = "log-item";
    li.innerHTML = `
      <span class="log-icon" aria-hidden="true">${t.icon}</span>
      <span class="log-text"><strong>${t.name}</strong> <small>${formatDate(log.date)}</small>${log.note ? `<br>${esc(log.note)}` : ""}</span>
      <button class="log-delete" aria-label="이 기록 지우기">지우기</button>`;
    li.querySelector(".log-delete").addEventListener("click", () => {
      if (confirm(`${formatDate(log.date)} ${t.name} 기록을 지울까요?`)) {
        removeCareLog(log.id);
        renderMyPlant();
      }
    });
    logList.appendChild(li);
  });

  // 다시 확인할 날 (끝나지 않은 것만)
  const checkups = getCheckups().filter((c) => c.myPlantId === mp.id && !c.done).sort((a, b) => a.date.localeCompare(b.date));
  document.getElementById("checkup-card").hidden = checkups.length === 0;
  document.getElementById("checkup-list").innerHTML = checkups
    .map((c) => `<li class="log-item"><span class="log-icon">🔍</span><span class="log-text"><strong>${formatDate(c.date)}</strong> <small>${relativeText(c.date)}</small>${c.reason ? `<br>${esc(c.reason)}` : ""}</span></li>`)
    .join("");

  // 물 주기 상자 (서버 계산)
  const water = document.getElementById("my-plant-water");
  water.innerHTML = `<h3 class="water-title">💧 물 주기</h3><p class="muted">계산 중…</p>`;
  const no = ++home.requestNo;
  let row = null;
  try {
    row = (await fetchSchedule()).plants.find((r) => r.myPlantId === mp.id);
  } catch (error) {
    // 아래에서 안내
  }
  if (no !== home.requestNo) return;

  let html = `<h3 class="water-title">💧 물 주기 <small>권장: 약 ${plant.waterDays}일에 한 번</small></h3>`;
  if (!row) {
    html += `<p class="notice is-error">${SERVER_ERROR}</p>`;
  } else if (!row.nextWaterDate) {
    html += `<p class="water-main">물 준 기록 없음</p><p class="water-how">아래 "돌봄 기록 남기기"에서 💧 물 주기와 마지막으로 물 준 날을 골라 기록해 주세요. 그러면 다음 물 줄 날을 알려 드려요.</p>`;
  } else {
    const late = daysFromToday(row.nextWaterDate) < 0;
    html += `
      <p class="water-main">다음 물 줄 날: ${formatDate(row.nextWaterDate)} <b class="${late ? "late" : ""}">${relativeText(row.nextWaterDate)}</b></p>
      <p class="water-how">마지막으로 물 준 날: ${formatDate(row.lastWaterDate)} (${relativeText(row.lastWaterDate).replace("지남", "전")})</p>`;
  }
  html += `<p class="water-how">👉 날짜는 참고용이에요. 흙 상태를 먼저 손으로 확인해 주세요.</p>
    <button class="btn btn-sub btn-small" id="water-today-btn">💧 오늘 물 줬어요</button>`;
  water.innerHTML = html;
  document.getElementById("water-today-btn").addEventListener("click", () => {
    addCareLog(mp.id, "water", todayString(), "");
    showNote("my-plant-notice", "오늘 물 준 것을 기록했어요.", false);
    renderMyPlant();
  });
}

document.getElementById("log-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const saved = addCareLog(
    home.myPlantId,
    home.logType,
    document.getElementById("log-date").value,
    document.getElementById("log-note").value
  );
  document.getElementById("log-note").value = "";
  showNote("my-plant-notice", saved ? `${CARE_TYPES[home.logType].name} 기록을 남겼어요.` : "저장이 안 돼서, 새로고침하면 사라질 수 있어요.", !saved);
  renderMyPlant();
  window.scrollTo(0, 0);
});

// R10: 지우기 전에 한 번 확인
document.getElementById("delete-plant-btn").addEventListener("click", () => {
  const mp = getMyPlants().find((m) => m.id === home.myPlantId);
  if (mp && confirm(`'${myPlantName(mp)}'와(과) 이 식물의 기록을 모두 지울까요?`)) {
    removeMyPlant(mp.id);
    showScreen("screen-home");
  }
});

// app.js의 showScreen이 화면을 바꿀 때마다 불러요
function onScreenShown(id) {
  updateTabs(id);
  if (id === "screen-home") renderHome();
  if (id === "screen-my-plant") renderMyPlant();
}

// ===== 아래 탭 =====
// 게임·구매는 하던 일에 집중하게, 상담은 아래에 입력 칸이 있어서 탭을 숨겨요
const NO_TABS = ["screen-game", "screen-shop", "screen-consult"];
// 탭에 없는 화면은 어느 탭에 속하는지
const TAB_OF = { "screen-add-plant": "screen-home", "screen-my-plant": "screen-home", "screen-result": "screen-start", "screen-done": "screen-start" };

function updateTabs(id) {
  const hidden = NO_TABS.includes(id);
  document.getElementById("tabbar").hidden = hidden;
  document.body.classList.toggle("has-tabs", !hidden);
  document.body.classList.toggle("is-chat", id === "screen-consult");
  document.querySelectorAll("#tabbar button").forEach((btn) => {
    if (btn.dataset.tab === (TAB_OF[id] || id)) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });
}

document.querySelectorAll("#tabbar button").forEach((btn) => {
  btn.addEventListener("click", () => (btn.dataset.tab === "screen-consult" ? openConsult() : showScreen(btn.dataset.tab)));
});

updateTabs("screen-home");
syncCollectionWithMyPlants(); // 예전에 등록한 내 식물도 도감에
renderHome(); // 처음 열었을 때 홈 화면 그리기
