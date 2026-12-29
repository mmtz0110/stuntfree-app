const summaryBox = document.querySelector(".ai-summary");
const summaryStatus = summaryBox.querySelector(".summary-status");
const requestSummary = summaryBox.querySelector(".request-summary");

function textElement(tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  return element;
}

function showMenu(menu) {
  const checklist = summaryBox.querySelector(".menu-heading output");
  const foods = summaryBox.querySelector(".daily-foods");
  summaryBox.querySelector("[data-menu-title]").textContent = menu.length
    ? "Contoh menu sesuai usia" : "Panduan pemberian ASI";
  for (const item of menu) {
    const card = document.createElement("label");
    const box = document.createElement("input");
    box.type = "checkbox";
    card.append(box, textElement("small", item.waktu), textElement("strong", item.menu),
      textElement("span", item.tekstur));
    foods.append(card);
  }
  if (checklist && menu.length) {
    const update = () => {
      const done = foods.querySelectorAll("input:checked").length;
      checklist.textContent = done + " dari " + menu.length + " selesai";
    };
    foods.addEventListener("change", update);
    update();
  }
}

function displaySummary(data) {
  summaryBox.querySelector("[data-explanation]").textContent = data.ringkasan;
  summaryBox.querySelector("[data-actions]").replaceChildren(...data.saran.map(item => textElement("li", item)));
  summaryBox.querySelector("[data-note]").textContent = data.catatan;
  summaryBox.querySelector("[data-consult]").textContent = data.kapan_ke_tenaga_kesehatan;
  summaryBox.querySelector("[data-limit]").textContent = data.batasan;
  showMenu(data.menu);
  summaryBox.querySelector(".ai-advice").hidden = false;
  summaryStatus.hidden = true;
  summaryStatus.textContent = "";
}

async function loadSummary() {
  requestSummary.hidden = true;
  summaryBox.setAttribute("aria-busy", "true");
  summaryStatus.hidden = false;
  summaryStatus.textContent = "AI sedang menyusun penjelasan dan saran sesuai usia…";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 45000);
  try {
    const response = await fetch(summaryBox.dataset.url, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-CSRFToken": summaryBox.dataset.csrf},
      body: JSON.stringify({screening: summaryBox.dataset.token}),
      signal: controller.signal
    });
    if (response.redirected || response.status === 400) {
      summaryStatus.textContent = "Muat ulang halaman untuk memperbarui sesi.";
      return;
    }
    const data = await response.json();
    if (!response.ok) {
      summaryStatus.textContent = data.error || "Ringkasan AI belum tersedia.";
    } else {
      displaySummary(data);
      return;
    }
  } catch {
    summaryStatus.textContent = "Ringkasan belum dapat dimuat. Hasil skrining tetap tersedia.";
  } finally {
    summaryBox.removeAttribute("aria-busy");
    clearTimeout(timer);
  }
  requestSummary.textContent = "Coba lagi";
  requestSummary.hidden = false;
}

requestSummary?.addEventListener("click", loadSummary);
if (summaryBox.hasAttribute("data-auto")) loadSummary();
