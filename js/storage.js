// 브라우저 localStorage에 도감과 배지를 저장하는 곳
// - 저장된 값이 없거나 깨져 있어도 오류로 멈추지 않고 빈 상태로 시작해요.
// - 읽을 때 값을 먼저 검사해서, 우리 식물 id·배지 목표만 남겨요.
// - 저장이 막힌 브라우저(시크릿 창 등)에서도 화면은 계속 동작해요.

const STORAGE_KEYS = {
  collection: "plantSim.collection", // 도감에 등록된 식물 id 배열
  badges: "plantSim.badges",         // 받은 배지(모은 개수 목표) 배열
  myPlants: "plantSim.myPlants",     // 내 식물 [{ id, plantId, nickname, adoptedDate }]
  careLogs: "plantSim.careLogs",     // 돌봄 기록 [{ id, myPlantId, type, date, note }]
  checkups: "plantSim.checkups",     // 다시 확인할 날 [{ id, myPlantId, date, reason, done }]
};

// 모은 개수 목표별 배지
const BADGES = [
  { goal: 5, icon: "🌼", name: "꽃 피운 식집사" },
  { goal: 10, icon: "🏆", name: "초록 정원사" },
];

function readList(key) {
  try {
    const value = JSON.parse(localStorage.getItem(key));
    return Array.isArray(value) ? value : [];
  } catch (error) {
    return []; // 값이 깨졌거나 저장소를 쓸 수 없음 → 빈 목록
  }
}

function writeList(key, list) {
  try {
    localStorage.setItem(key, JSON.stringify(list));
    return true;
  } catch (error) {
    return false;
  }
}

// 도감: 실제로 있는 식물 id만, 중복 없이
function getCollection() {
  const validIds = new Set(PLANTS.map((p) => p.id));
  const ids = readList(STORAGE_KEYS.collection).filter((id) => typeof id === "string" && validIds.has(id));
  return [...new Set(ids)];
}

// 배지: 정해진 목표 숫자이면서, 지금 도감 개수로 실제 받을 수 있는 것만
function getBadges() {
  const count = getCollection().length;
  const goals = BADGES.map((b) => b.goal).filter((goal) => count >= goal);
  return [...new Set(readList(STORAGE_KEYS.badges).filter((n) => goals.includes(n)))];
}

// 도감에 식물 등록. 결과: { added, count, newBadges, saved }
function addToCollection(plantId) {
  const collection = getCollection();
  if (collection.includes(plantId)) {
    return { added: false, count: collection.length, newBadges: [], saved: true };
  }

  collection.push(plantId);
  const badges = getBadges();
  const newBadges = BADGES.filter((b) => collection.length >= b.goal && !badges.includes(b.goal));
  const saved =
    writeList(STORAGE_KEYS.collection, collection) &&
    writeList(STORAGE_KEYS.badges, [...badges, ...newBadges.map((b) => b.goal)]);

  return { added: true, count: collection.length, newBadges, saved };
}

// 시연용: 도감과 배지 모두 지우기
function resetCollection() {
  try {
    localStorage.removeItem(STORAGE_KEYS.collection);
    localStorage.removeItem(STORAGE_KEYS.badges);
  } catch (error) {
    // 저장소를 쓸 수 없으면 지울 것도 없어요
  }
}

// ===== 프로젝트 2: 내 식물, 돌봄 기록, 다시 확인할 날 =====

const CARE_TYPES = {
  water: { icon: "💧", name: "물 주기" },
  repot: { icon: "🪴", name: "분갈이" },
  feed: { icon: "💊", name: "영양제" },
  memo: { icon: "📝", name: "메모" },
};

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

// 브라우저 기준 오늘 날짜 "2026-12-20"
function todayString() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function newId(prefix) {
  return prefix + "-" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
}

function isObj(x) {
  return x && typeof x === "object";
}

// 읽을 때 모양이 맞는 항목만 남겨요 (깨진 항목은 조용히 건너뜀)
function getMyPlants() {
  const validIds = new Set(PLANTS.map((p) => p.id));
  return readList(STORAGE_KEYS.myPlants).filter(
    (m) => isObj(m) && typeof m.id === "string" && validIds.has(m.plantId)
  );
}

function getCareLogs() {
  return readList(STORAGE_KEYS.careLogs).filter(
    (l) => isObj(l) && typeof l.id === "string" && typeof l.myPlantId === "string" &&
      CARE_TYPES[l.type] && DATE_RE.test(l.date)
  );
}

function getCheckups() {
  return readList(STORAGE_KEYS.checkups).filter(
    (c) => isObj(c) && typeof c.id === "string" && typeof c.myPlantId === "string" && DATE_RE.test(c.date)
  );
}

// 내 식물 등록. 결과: { plant, saved, collect }
// 등록한 식물은 도감에도 들어가요 (이미 있으면 중복 없이, 배지 기준은 도감과 같아요)
function addMyPlant(plantId, nickname, adoptedDate) {
  const plant = {
    id: newId("mp"),
    plantId,
    nickname: (nickname || "").trim().slice(0, 20),
    adoptedDate: DATE_RE.test(adoptedDate) ? adoptedDate : todayString(),
  };
  const saved = writeList(STORAGE_KEYS.myPlants, [...getMyPlants(), plant]);
  const collect = addToCollection(plantId);
  return { plant, saved: saved && collect.saved, collect };
}

// 도감 규칙이 생기기 전에 등록한 내 식물도 도감에 넣어요 (앱을 열 때 한 번)
function syncCollectionWithMyPlants() {
  getMyPlants().forEach((m) => addToCollection(m.plantId));
}

// 내 식물 지우기: 그 식물의 기록과 확인 일정도 같이 지워요
// 도감에서는 지우지 않아요 (한 번 키워 본 기록으로 남김)
function removeMyPlant(myPlantId) {
  writeList(STORAGE_KEYS.myPlants, getMyPlants().filter((m) => m.id !== myPlantId));
  writeList(STORAGE_KEYS.careLogs, getCareLogs().filter((l) => l.myPlantId !== myPlantId));
  writeList(STORAGE_KEYS.checkups, getCheckups().filter((c) => c.myPlantId !== myPlantId));
}

function addCareLog(myPlantId, type, date, note) {
  const log = {
    id: newId("log"),
    myPlantId,
    type: CARE_TYPES[type] ? type : "memo",
    date: DATE_RE.test(date) ? date : todayString(),
    note: (note || "").trim().slice(0, 100),
  };
  return writeList(STORAGE_KEYS.careLogs, [...getCareLogs(), log]);
}

function removeCareLog(logId) {
  writeList(STORAGE_KEYS.careLogs, getCareLogs().filter((l) => l.id !== logId));
}

// 다시 확인할 날 추가 (3단계 돌봄 에이전트가 사용)
function addCheckup(myPlantId, date, reason) {
  const checkup = { id: newId("chk"), myPlantId, date, reason: (reason || "").slice(0, 100), done: false };
  return writeList(STORAGE_KEYS.checkups, [...getCheckups(), checkup]);
}

function completeCheckup(checkupId) {
  writeList(STORAGE_KEYS.checkups, getCheckups().map((c) => (c.id === checkupId ? { ...c, done: true } : c)));
}

// 서버 계산 API에 보낼 내용 (localStorage 값 그대로 + 오늘 날짜)
function careSnapshot() {
  return { today: todayString(), myPlants: getMyPlants(), careLogs: getCareLogs(), checkups: getCheckups() };
}
