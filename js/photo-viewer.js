// 사진 크게 보기: 화면 전체에 사진을 띄우고 확대해요
// - 휴대폰: 두 손가락으로 벌리거나 두 번 톡톡, 확대한 뒤 손가락으로 끌기
// - 컴퓨터: 사진 클릭 또는 휠, 확대한 뒤 마우스로 끌기
// - 닫기: ✕, 사진 바깥 누르기, Esc
const viewer = {
  scale: 1,
  x: 0,
  y: 0,
  width: 0,          // 확대 전 사진 크기
  height: 0,
  pointers: new Map(), // 지금 화면에 닿아 있는 손가락(마우스)
  moved: false,      // 끌었거나 두 손가락을 썼으면 "누르기"로 치지 않아요
  touch: false,
  lastTap: 0,
  openNo: 0,
};
const MAX_ZOOM = 5;
const CLICK_ZOOM = 2.5;

const photoDialog = document.getElementById("photo-dialog");
const photoStage = document.getElementById("photo-stage");
const photoLarge = document.getElementById("photo-large");

function openPhoto(plant) {
  const no = ++viewer.openNo;
  viewer.pointers.clear();
  viewer.moved = false;
  viewer.width = 0;
  viewer.lastTap = 0;
  document.getElementById("photo-title").textContent = plant.name;
  document.getElementById("photo-credit-box").replaceChildren(...[createPhotoCredit(plant)].filter(Boolean));
  photoLarge.alt = plant.name + " 큰 사진";
  photoLarge.style.width = photoLarge.style.height = "0px"; // 앞에 본 사진이 잠깐 보이지 않게
  photoLarge.onload = () => no === viewer.openNo && fitPhoto();
  photoLarge.src = plant.image; // 작은 사진을 먼저 보여 주고, 큰 사진이 오면 바꿔요
  photoDialog.showModal();

  const large = new Image();
  large.onload = () => {
    if (no !== viewer.openNo) return;
    photoLarge.onload = null; // 보던 확대 위치를 그대로 둬요
    photoLarge.src = large.src;
    if (!viewer.width) fitPhoto(large);
  };
  large.src = plant.image.replace("/plants/", "/plants/large/");
}

// 사진 전체가 화면에 들어오게 크기를 맞춰요
function fitPhoto(from) {
  const img = from instanceof Image ? from : photoLarge;
  if (!img.naturalWidth) return;
  const rate = Math.min(photoStage.clientWidth / img.naturalWidth, photoStage.clientHeight / img.naturalHeight);
  viewer.width = img.naturalWidth * rate;
  viewer.height = img.naturalHeight * rate;
  photoLarge.style.width = viewer.width + "px";
  photoLarge.style.height = viewer.height + "px";
  viewer.scale = 1;
  viewer.x = viewer.y = 0;
  drawPhoto();
}

function drawPhoto() {
  // 사진이 화면 밖으로 사라지지 않게 막아요
  const maxX = Math.max(0, (viewer.width * viewer.scale - photoStage.clientWidth) / 2);
  const maxY = Math.max(0, (viewer.height * viewer.scale - photoStage.clientHeight) / 2);
  viewer.x = Math.min(maxX, Math.max(-maxX, viewer.x));
  viewer.y = Math.min(maxY, Math.max(-maxY, viewer.y));
  photoLarge.style.transform = `translate(${viewer.x}px, ${viewer.y}px) scale(${viewer.scale})`;
  photoStage.classList.toggle("is-zoomed", viewer.scale > 1);
}

// (clientX, clientY) 자리가 그대로 있게 확대·축소
function zoomPhoto(clientX, clientY, scale) {
  const box = photoStage.getBoundingClientRect();
  const px = clientX - box.left - box.width / 2;
  const py = clientY - box.top - box.height / 2;
  const next = Math.min(MAX_ZOOM, Math.max(1, scale));
  const rate = next / viewer.scale;
  viewer.x = px - (px - viewer.x) * rate;
  viewer.y = py - (py - viewer.y) * rate;
  viewer.scale = next;
  drawPhoto();
}

photoStage.addEventListener("wheel", (e) => {
  e.preventDefault();
  zoomPhoto(e.clientX, e.clientY, viewer.scale * Math.exp(-e.deltaY * 0.002));
}, { passive: false });

photoStage.addEventListener("pointerdown", (e) => {
  if (!viewer.pointers.size) viewer.moved = false;
  viewer.touch = e.pointerType !== "mouse";
  viewer.pointers.set(e.pointerId, { x: e.clientX, y: e.clientY, startX: e.clientX, startY: e.clientY });
  if (viewer.pointers.size > 1) viewer.moved = true;
});

// 손가락 두 개의 가운데 자리와 거리
function pinchState() {
  const [a, b] = [...viewer.pointers.values()];
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, distance: Math.hypot(a.x - b.x, a.y - b.y) || 1 };
}

photoStage.addEventListener("pointermove", (e) => {
  const p = viewer.pointers.get(e.pointerId);
  if (!p) return;
  const before = viewer.pointers.size === 2 ? pinchState() : null;
  const dx = e.clientX - p.x;
  const dy = e.clientY - p.y;
  p.x = e.clientX;
  p.y = e.clientY;
  if (Math.hypot(p.x - p.startX, p.y - p.startY) > 8) viewer.moved = true;
  if (before) {
    const now = pinchState();
    viewer.x += now.x - before.x;
    viewer.y += now.y - before.y;
    zoomPhoto(now.x, now.y, viewer.scale * (now.distance / before.distance));
  } else if (viewer.pointers.size === 1 && viewer.scale > 1) {
    viewer.x += dx;
    viewer.y += dy;
    drawPhoto();
  }
});

["pointerup", "pointercancel", "pointerleave"].forEach((type) =>
  photoStage.addEventListener(type, (e) => viewer.pointers.delete(e.pointerId)));

photoStage.addEventListener("click", (e) => {
  if (viewer.moved) return;
  const box = photoLarge.getBoundingClientRect();
  const onPhoto = e.clientX >= box.left && e.clientX <= box.right && e.clientY >= box.top && e.clientY <= box.bottom;
  if (!onPhoto) {
    photoDialog.close();
    return;
  }
  if (viewer.touch) { // 손가락은 두 번 톡톡일 때만
    const isDouble = e.timeStamp - viewer.lastTap < 350;
    viewer.lastTap = isDouble ? 0 : e.timeStamp;
    if (!isDouble) return;
  }
  zoomPhoto(e.clientX, e.clientY, viewer.scale > 1 ? 1 : CLICK_ZOOM);
});

document.getElementById("photo-close").addEventListener("click", () => photoDialog.close());
photoDialog.addEventListener("close", () => {
  if (!photoDialog.open) viewer.openNo++; // 늦게 도착한 큰 사진은 버려요 (바로 다시 연 경우는 빼고)
});
window.addEventListener("resize", () => photoDialog.open && fitPhoto());
