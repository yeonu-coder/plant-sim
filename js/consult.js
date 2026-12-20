// 프로젝트 2 3단계: 돌봄 상담 화면
// - 상담원(AI)은 서버(agent.py)에 있어요. 여기서는 대화를 보내고, 받은 답을 보여 주기만 해요.
// - 대화는 저장하지 않아요. 새로고침하거나 다른 식물을 고르면 처음부터 시작해요.
// - 상담원이 잡은 "다시 확인할 날"만 localStorage에 저장해서 오늘 할 일에 나오게 해요.

const consult = {
  myPlantId: null,  // 상담 중인 내 식물
  messages: [],     // 서버에 보낼 대화 [{ role: "user" | "assistant", text }]
  waiting: false,   // 답을 기다리는 중
};

const CONSULT_FAIL = "지금은 상담할 수 없어요. 서버(python3 server.py)가 켜져 있는지 확인하고 다시 시도해 주세요.";

const chatLog = document.getElementById("chat-log");
const chatInput = document.getElementById("chat-input");
const consultPlant = document.getElementById("consult-plant");

// 말풍선 한 개 넣기. who: "user" 또는 "bot"
function addBubble(who, html) {
  const row = document.createElement("div");
  row.className = "chat-row is-" + who;
  row.innerHTML = `
    ${who === "bot" ? '<span class="chat-face" aria-hidden="true">🌱</span>' : ""}
    <div class="chat-bubble">${html}</div>`;
  chatLog.appendChild(row);
  row.scrollIntoView({ block: "nearest" });
  return row;
}

// 글자를 안전하게 바꾸고, 줄바꿈과 근거 번호 [1]만 꾸며요
function chatText(text) {
  return esc(text)
    .replace(/\n/g, "<br>")
    .replace(/\[(\d+)\]/g, '<sup class="cite">$1</sup>');
}

// 상담원의 답: "- "로 시작하는 줄은 목록으로, "이렇게 해 보세요" 줄은 작은 제목으로
function answerHtml(text) {
  let html = "";
  let items = "";
  const closeList = () => {
    if (items) html += `<ul>${items}</ul>`;
    items = "";
  };
  text.split("\n").map((line) => line.trim()).filter(Boolean).forEach((line) => {
    if (/^[-•]\s/.test(line)) {
      items += `<li>${chatText(line.slice(1).trim())}</li>`;
      return;
    }
    closeList();
    html += /^이렇게 해 ?보세요[.:]?$/.test(line) ? "<h4>이렇게 해 보세요</h4>" : `<p>${chatText(line)}</p>`;
  });
  closeList();
  return html;
}

function stepsHtml(steps) {
  if (!steps.length) return "";
  const items = steps.map((s) => `<li class="${s.ok ? "" : "is-fail"}">${esc(s.label)}</li>`).join("");
  return `<div class="chat-steps"><p>🔎 이렇게 확인했어요</p><ul>${items}</ul></div>`;
}

// 출처 태그: 누르면 원문 링크가 펼쳐져요
function sourcesHtml(sources) {
  if (!sources.length) return "";
  const tags = sources.map((s) => {
    const links = s.links
      .filter((l) => /^https?:\/\//.test(l.url))
      .map((l) => `<li><a href="${esc(l.url).replace(/"/g, "&quot;")}" target="_blank" rel="noopener noreferrer">${esc(l.title)}</a></li>`)
      .join("");
    return `
      <details class="source-tag">
        <summary>📄 출처 ${Number(s.n)}: ${esc(s.title)}</summary>
        ${s.note ? `<p>${esc(s.note)}</p>` : ""}
        ${links ? `<ul>${links}</ul>` : ""}
      </details>`;
  });
  return `<div class="chat-sources">${tags.join("")}</div>`;
}

function checkupHtml(checkup, saved) {
  if (!checkup) return "";
  return `
    <div class="chat-checkup">
      📅 ${formatDate(checkup.date)}에 다시 확인하기 · ${saved ? "일정에 추가했어요" : "저장이 안 되는 브라우저라 추가하지 못했어요"}
      <small>${esc(checkup.reason)}</small>
    </div>`;
}

function setWaiting(on) {
  consult.waiting = on;
  chatInput.disabled = on;
  consultPlant.disabled = on;
  document.getElementById("chat-send").disabled = on;
  document.querySelectorAll("#chat-quick button").forEach((btn) => (btn.disabled = on));
}

// 고른 식물로 새 상담 시작
function startConsult(myPlantId) {
  consult.myPlantId = myPlantId;
  consult.messages = [];
  chatLog.innerHTML = "";
  const mp = getMyPlants().find((m) => m.id === myPlantId);
  addBubble("bot", `<p>안녕하세요! <strong>${esc(myPlantName(mp))}</strong>에게 무슨 일이 있나요?<br>잎 색, 흙 상태처럼 보이는 대로 적어 주세요.</p>`);
}

function openConsult() {
  showScreen("screen-consult");
  const myPlants = getMyPlants();
  const none = myPlants.length === 0;
  document.getElementById("chat-none").hidden = !none;
  document.getElementById("chat-quick").hidden = none;
  document.getElementById("chat-form").hidden = none;
  consultPlant.hidden = none;
  consultPlant.innerHTML = "";
  if (none) {
    consult.myPlantId = null;
    chatLog.innerHTML = "";
    addBubble("bot", "<p>상담하려면 먼저 내 식물을 등록해 주세요.<br>식물 종류와 물 준 기록을 보고 답해 드려요.</p>");
    return;
  }
  myPlants.forEach((mp) => consultPlant.add(new Option(`${plantById(mp.plantId).emoji} ${myPlantName(mp)}`, mp.id)));
  const still = myPlants.some((m) => m.id === consult.myPlantId);
  if (!still) startConsult(myPlants[0].id); // 하던 상담이 있으면 이어서
  consultPlant.value = consult.myPlantId;
}

async function sendConsult(text) {
  setWaiting(true);
  addBubble("user", `<p>${chatText(text)}</p>`);
  const waitRow = addBubble("bot", '<p class="chat-wait">자료를 찾아보고 있어요<span>.</span><span>.</span><span>.</span></p>');
  const messages = [...consult.messages, { role: "user", text }];
  let answer;
  try {
    const res = await fetch("./api/consult", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...careSnapshot(), myPlantId: consult.myPlantId, messages }),
    });
    if (!res.ok) throw new Error("consult " + res.status);
    answer = await res.json();
  } catch (error) {
    answer = { ok: false, text: CONSULT_FAIL };
  }
  waitRow.remove();
  setWaiting(false);

  if (!answer.ok) {
    addBubble("bot", `<p>😢 ${chatText(answer.text)}</p>`);
    chatInput.value = text; // 다시 보내기 쉽게 쓴 글을 돌려줘요
    return;
  }
  consult.messages = [...messages, { role: "assistant", text: answer.text }];
  const c = answer.checkup;
  const saved = c ? addCheckup(consult.myPlantId, c.date, c.reason) : false;
  const row = addBubble("bot",
    stepsHtml(answer.steps) + answerHtml(answer.text) + sourcesHtml(answer.sources) + checkupHtml(c, saved));
  row.scrollIntoView({ block: "start" });
}

document.getElementById("consult-btn").addEventListener("click", openConsult);
document.getElementById("chat-add").addEventListener("click", () => openAddPlant());

document.querySelectorAll("#chat-quick button").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (!consult.waiting) sendConsult(btn.textContent);
  });
});

consultPlant.addEventListener("change", () => startConsult(consultPlant.value));

document.getElementById("chat-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = chatInput.value.trim();
  if (!text || consult.waiting) return;
  chatInput.value = "";
  sendConsult(text);
});

// Enter로 보내기, Shift+Enter로 줄바꿈 (한글을 조합하는 중에는 보내지 않아요)
chatInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    document.getElementById("chat-form").requestSubmit();
  }
});
