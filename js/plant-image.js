// 식물 그림 만들기: 사진(plants.js의 image)이 있으면 사진, 없거나 못 불러오면 이모지
function createPlantEmoji(plant, className) {
  const span = document.createElement("span");
  span.className = className + " is-emoji";
  span.textContent = plant.emoji;
  span.setAttribute("role", "img");
  span.setAttribute("aria-label", plant.name);
  return span;
}

function createPlantImage(plant, className) {
  if (!plant.image) return createPlantEmoji(plant, className);
  const img = document.createElement("img");
  img.src = plant.image;
  img.alt = plant.name;
  img.className = className;
  img.draggable = false;
  if (plant.photoFocus) img.style.objectPosition = plant.photoFocus; // 잘릴 때 식물 가운데가 보이게
  img.addEventListener("error", () => img.replaceWith(createPlantEmoji(plant, className)));
  return img;
}

// 누르면 크게 보이는 사진 (photo-viewer.js). 사진이 없으면 그냥 이모지
function createPhotoButton(plant, className) {
  if (!plant.image) return createPlantEmoji(plant, className);
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "photo-btn";
  btn.setAttribute("aria-label", plant.name + " 사진 크게 보기");
  const img = createPlantImage(plant, className);
  img.addEventListener("error", () => btn.replaceWith(createPlantEmoji(plant, className)));
  btn.appendChild(img);
  btn.addEventListener("click", () => openPhoto(plant));
  return btn;
}

// 사진 출처 한 줄 (작가 · 라이선스 · 원본 링크). 사진이 없는 식물은 null
function createPhotoCredit(plant) {
  const credit = plant.image && PHOTO_CREDITS[plant.id];
  if (!credit) return null;
  const link = (text, url) => {
    const a = document.createElement("a");
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.textContent = text;
    return a;
  };
  const p = document.createElement("p");
  p.className = "photo-credit";
  p.append(`📷 사진: ${credit.author} · `, link(credit.license, credit.licenseUrl), " · ", link("위키미디어 공용 원본", credit.url), " (크기를 줄였어요)");
  return p;
}
